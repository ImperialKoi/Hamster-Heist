// The training loop: play many matches at once, learn from them (PPO), move up the eight stages, repeat.
#include "train.h"

#include <math.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <time.h>
#ifdef _WIN32
#include <direct.h>
#define make_dir(p) _mkdir(p)
__declspec(dllimport) int __stdcall MoveFileExA(const char *from, const char *to, unsigned long flags);  // windows.h clashes with our names
#else
#include <unistd.h>
#define make_dir(p) mkdir(p, 0755)
#endif

#include "match.h"
#include "pool.h"
#include "replay.h"

double now_seconds(void) {
  struct timespec t;
  clock_gettime(CLOCK_MONOTONIC, &t);
  return (double)t.tv_sec + 1e-9 * (double)t.tv_nsec;
}

void train_defaults(TrainCfg *c) {
  *c = (TrainCfg){.threads = 4, .matches = 512, .horizon = 64, .epochs = 3, .minibatch = 8192, .save_every = 1000, .patience = 150000000,
                  .last_stage = STAGE_COUNT - 1, .lr = 3e-4f, .gamma = 0.997f, .lambda = 0.95f, .kl = 0.012f, .lr_max = 0, .entropy = 1.0f, .scatter = 0.35f, .scatter_duel = 0.17f, .variety = 0.7f, .seed = 1};
  strcpy(c->dir, "runs/main");
}

// ---------------------------------------------------------------------------------------------------------------- state
#define SLOTS 48              // memory for older versions; at most LEAGUE of them are in use
#define LEAGUE 32
#define WINDOW 400            // recent matches per stage that decide about moving on

typedef struct { int32_t used; int64_t round; float elo, wins; int32_t games; } Slot;   // wins: how often the learner beats it lately
typedef struct {
  int64_t matches;
  float good[WINDOW], secs[WINDOW];   // solo: list finished. Duels: beat a scripted bot
  int32_t n, at;
  int32_t fastest, comeback, swings;  // records
} School;

// Everything that is saved in a checkpoint, next to the parameters.
typedef struct {
  char magic[8];
  int32_t obs, hidden1, hidden2, stage;
  int64_t round, decisions, updates, stage_start;
  double seconds;
  float lr, elo;
  uint64_t rules;
  int64_t next_brain, next_league;
  School school[STAGE_COUNT];
  float alone;               // how often it lately finished the desk's whole list with nobody in the way
  Slot slot[SLOTS];
} Save;

typedef struct {              // per thread
  Fwd fwd;
  Rng rng;
  LearnScratch *learn;
  float *gpi, *gvf, *logits, *values;
  uint32_t *ids;
  uint8_t (*acts)[2][ACT_HEADS];
  uint32_t *bot_in;
  Result *res;
  int n_res, cap_res;
  PpoStats st;
  double norm2;
} Worker;

static struct {
  TrainCfg c;
  RewardCfg reward;
  Save s;
  float *pi, *vf, *m_pi, *v_pi, *m_vf, *v_vf;  // parameters, Adam moments
  float *slot_pi[SLOTS];
  Plan plan;
  Match *match;
  int E, S, H;                // matches, streams (two per match), steps per rollout
  float *obs, *logp, *rew, *val, *adv, *ret;
  uint8_t *act, *over, *live;
  uint32_t *mask;
  uint32_t *ids;              // samples of this rollout in random order
  int n_ids;
  Worker *w;
  // for the current gradient step
  const uint32_t *mb;
  int mb_n;
  PpoCfg ppo;
  float clip_scale, lr;
} T;

static volatile sig_atomic_t stop_now;
static void on_signal(int s) { (void)s, stop_now = 1; }

// ------------------------------------------------------------------------------------------------------------- rollouts
static void rollout_job(int tid, void *arg) {
  (void)arg;
  Worker *w = &T.w[tid];
  int a = (int)((int64_t)T.E * tid / pool_size()), b = (int)((int64_t)T.E * (tid + 1) / pool_size());
  w->n_res = 0;
  for (int t = 0; t < T.H; t++) {
    float *ob = T.obs + (size_t)t * T.S * OBS_N;
    size_t base = (size_t)t * T.S;
    // The learner's choices
    int n = 0, slot_n[SLOTS] = {0}, any_slot = 0;
    for (int e = a; e < b; e++) {
      Match *m = &T.match[e];
      for (int s = 0; s < 2; s++) {
        bool on = s < m->g.n_players && match_learns(m, s);
        T.live[base + 2 * e + s] = on;
        if (on) w->ids[n++] = (uint32_t)(2 * e + s);
      }
      if (m->r.foe >= 0) slot_n[m->r.foe]++, any_slot = 1;
      if (m->r.foe == FOE_BOT) w->bot_in[e - a] = bot_act(&m->bot, &m->g, !m->r.side);
    }
    fwd_run(&w->fwd, &PI, T.pi, ob, w->ids, n, w->logits, ACT_LOGITS);
    for (int i = 0; i < n; i++) {
      uint32_t s = w->ids[i];
      size_t id = base + s;
      T.mask[id] = act_mask(&T.match[s / 2].g, (int)(s & 1));
      T.logp[id] = act_sample(&w->rng, w->logits + (size_t)i * ACT_LOGITS, T.mask[id], T.act + id * ACT_HEADS);
      memcpy(w->acts[s / 2 - a][s & 1], T.act + id * ACT_HEADS, ACT_HEADS);
    }
    // Older versions
    for (int q = 0; any_slot && q < SLOTS; q++) {
      if (!slot_n[q]) continue;
      n = 0;
      for (int e = a; e < b; e++)
        if (T.match[e].r.foe == q) w->ids[n++] = (uint32_t)(2 * e + !T.match[e].r.side);
      fwd_run(&w->fwd, &PI, T.slot_pi[q], ob, w->ids, n, w->logits, ACT_LOGITS);
      for (int i = 0; i < n; i++) {
        uint32_t s = w->ids[i];
        float *logits = w->logits + (size_t)i * ACT_LOGITS, heat = T.match[s / 2].foe_heat;
        for (int k = 0; heat != 1.0f && k < ACT_LOGITS; k++) logits[k] /= heat;
        act_sample(&w->rng, logits, act_mask(&T.match[s / 2].g, (int)(s & 1)), w->acts[s / 2 - a][s & 1]);
      }
    }
    // Play one step with the previous choices, then make the new ones the next to take effect
    for (int e = a; e < b; e++) {
      Match *m = &T.match[e];
      size_t id = base + 2 * (size_t)e;
      bool over = match_step(m, &T.reward, &T.rew[id]);
      T.over[id] = T.over[id + 1] = over;
      if (over) {
        if (w->n_res == w->cap_res) {
          w->cap_res = w->cap_res ? w->cap_res * 2 : 64;
          w->res = realloc(w->res, sizeof(Result) * (size_t)w->cap_res);
          if (!w->res) abort();
        }
        w->res[w->n_res++] = m->r;
        match_begin(m, &T.plan);
      } else {
        for (int s = 0; s < m->g.n_players; s++) {
          if (m->r.foe == FOE_BOT && s != m->r.side) m->in[s] = w->bot_in[e - a];
          else match_choose(m, s, w->acts[e - a][s]);
        }
      }
      for (int s = 0; s < m->g.n_players; s++) observe(&m->g, s, &m->eyes[s], T.obs + ((size_t)(t + 1) * T.S + 2 * (size_t)e + s) * OBS_N);
    }
  }
  // How good was each situation, and how much better than expected did it turn out? (GAE)
  int n = 0;
  size_t last = (size_t)T.H * T.S;
  for (int e = a; e < b; e++)
    for (int s = 0; s < 2; s++) T.live[last + 2 * e + s] = s < T.match[e].g.n_players && match_learns(&T.match[e], s);
  for (int t = 0; t <= T.H; t++)
    for (int s = 2 * a; s < 2 * b; s++)
      if (T.live[(size_t)t * T.S + s]) w->ids[n++] = (uint32_t)((size_t)t * T.S + s);
  fwd_run(&w->fwd, &VF, T.vf, T.obs, w->ids, n, w->values, 1);
  for (int i = 0; i < n; i++) T.val[w->ids[i]] = w->values[i];
  float g = T.c.gamma, l = T.c.lambda;
  for (int s = 2 * a; s < 2 * b; s++) {
    float acc = 0.0f;
    for (int t = T.H - 1; t >= 0; t--) {
      size_t id = (size_t)t * T.S + s, next = id + T.S;
      if (!T.live[id]) {
        acc = 0.0f;
        continue;
      }
      float cont = T.over[id] ? 0.0f : 1.0f;
      float delta = T.rew[id] + g * cont * T.val[next] - T.val[id];
      acc = delta + g * l * cont * acc;
      T.adv[id] = acc;
      T.ret[id] = acc + T.val[id];
    }
  }
}

// ------------------------------------------------------------------------------------------------------------- learning
static void grad_job(int tid, void *arg) {
  (void)arg;
  Worker *w = &T.w[tid];
  int a = (int)((int64_t)T.mb_n * tid / pool_size()), b = (int)((int64_t)T.mb_n * (tid + 1) / pool_size());
  memset(w->gpi, 0, sizeof(float) * PI.n_params);
  memset(w->gvf, 0, sizeof(float) * VF.n_params);
  PpoBatch batch = {T.obs, T.act, T.mask, T.logp, T.adv, T.ret};
  ppo_grad(w->learn, &PI, T.pi, &VF, T.vf, &ACT, &T.ppo, &batch, T.mb + a, b - a, 1.0f / (float)T.mb_n, w->gpi, w->gvf, &w->st);
}

static void range(size_t n, int tid, size_t *a, size_t *b) {  // whole cache lines per thread
  size_t lines = (n + 15) / 16;
  *a = lines * (size_t)tid / (size_t)pool_size() * 16;
  *b = lines * (size_t)(tid + 1) / (size_t)pool_size() * 16;
  if (*b > n) *b = n;
}

static void sum_job(int tid, void *arg) {
  (void)arg;
  double norm = 0;
  for (int net = 0; net < 2; net++) {
    size_t a, b;
    range(net ? VF.n_params : PI.n_params, tid, &a, &b);
    float *g = net ? T.w[0].gvf : T.w[0].gpi;
    for (int k = 1; k < pool_size(); k++) {
      const float *o = net ? T.w[k].gvf : T.w[k].gpi;
      for (size_t i = a; i < b; i++) g[i] += o[i];
    }
    float n2 = 0.0f;
    for (size_t i = a; i < b; i++) n2 += g[i] * g[i];
    norm += n2;
  }
  T.w[tid].norm2 = norm;
}

static void adam_job(int tid, void *arg) {
  (void)arg;
  AdamCfg c = {T.lr, 0.9f, 0.999f, 1e-5f};
  size_t a, b;
  range(PI.n_params, tid, &a, &b);
  adam_step(T.pi, T.w[0].gpi, T.m_pi, T.v_pi, a, b, &c, T.s.updates, T.clip_scale);
  range(VF.n_params, tid, &a, &b);
  adam_step(T.vf, T.w[0].gvf, T.m_vf, T.v_vf, a, b, &c, T.s.updates, T.clip_scale);
}

static const float ENTROPY[ACT_HEADS] = {0.006f, 0.003f, 0.003f};  // the least bonus for being unpredictable: direction, jump, dash

// Big steps at first, smaller and smaller ones later: a run that goes on for weeks should settle instead of wobbling.
static float calmer(float from, float least) { return fminf(1.0f, fmaxf(least, sqrtf(from / (float)(T.s.decisions + 1)))); }
static float lr_max(void) {
  if (T.c.lr_max > 0) return T.c.lr_max;
  return 1e-3f * calmer(1.5e8f, 0.05f);
}

static PpoStats learn(Rng *rng) {
  T.n_ids = 0;
  double sum = 0, sum2 = 0;
  for (int id = 0; id < T.H * T.S; id++)
    if (T.live[id]) T.ids[T.n_ids++] = (uint32_t)id, sum += T.adv[id], sum2 += (double)T.adv[id] * T.adv[id];
  double mean = sum / T.n_ids, sd = sqrt(sum2 / T.n_ids - mean * mean) + 1e-6;
  for (int i = 0; i < T.n_ids; i++) T.adv[T.ids[i]] = (float)((T.adv[T.ids[i]] - mean) / sd);

  PpoStats total = {0};
  int batches = T.n_ids / T.c.minibatch;
  if (batches < 1) batches = 1;
  for (int ep = 0; ep < T.c.epochs; ep++) {
    for (int i = T.n_ids - 1; i > 0; i--) {
      int j = rng_int(rng, i + 1);
      uint32_t x = T.ids[i];
      T.ids[i] = T.ids[j], T.ids[j] = x;
    }
    PpoStats e = {0};
    for (int k = 0; k < batches; k++) {
      int a = (int)((int64_t)T.n_ids * k / batches), b = (int)((int64_t)T.n_ids * (k + 1) / batches);
      T.mb = T.ids + a;
      T.mb_n = b - a;
      for (int i = 0; i < pool_size(); i++) T.w[i].st = (PpoStats){0};
      pool_run(grad_job, 0);
      pool_run(sum_job, 0);
      double norm = 0;
      for (int i = 0; i < pool_size(); i++) {
        norm += T.w[i].norm2;
        const double *from = (const double *)&T.w[i].st;
        for (size_t q = 0; q < sizeof(PpoStats) / sizeof(double); q++) ((double *)&e)[q] += from[q];
      }
      norm = sqrt(norm);
      if (!(norm < 1e6)) {
        fprintf(stderr, "learning blew up (gradient %g); skipping this step\n", norm);
        continue;
      }
      T.clip_scale = norm > 0.5 ? (float)(0.5 / norm) : 1.0f;
      T.s.updates++;
      pool_run(adam_job, 0);
    }
    for (size_t q = 0; q < sizeof(PpoStats) / sizeof(double); q++) ((double *)&total)[q] += ((double *)&e)[q];
    // Keep the policy from moving too far or too little per rollout.
    double kl = e.approx_kl / e.n;
    if (kl > 1.5 * T.c.kl) {
      T.lr = fmaxf(T.lr * 0.85f, 3e-5f);
      break;
    }
    if (ep == T.c.epochs - 1 && kl < T.c.kl / 1.5) T.lr = fminf(T.lr * 1.05f, lr_max());
  }
  // Keep trying things. The first stages hardly need the jump and dash buttons; without this the AI forgets that they exist and gets
  // stuck for hours where it does need them. The bonus for being unpredictable grows while a button is used less than the floor allows.
  bool early = T.s.stage < 6;
  const float floor_[ACT_HEADS] = {early ? 1.2f : 0.9f, early ? 0.12f : 0.05f, early ? 0.10f : 0.04f};
  for (int h = 0; h < ACT_HEADS; h++) {
    float e = (float)(total.entropy[h] / (total.n > 0 ? total.n : 1));
    T.ppo.ent_coef[h] = fminf(fmaxf(T.ppo.ent_coef[h] * expf(0.2f * (1.0f - e / floor_[h])), ENTROPY[h] * T.c.entropy * calmer(3e8f, 0.3f)), 0.06f);
  }
  return total;
}

// ------------------------------------------------------------------------------------------------- lesson plan and league
static float average(const float *x, int n) {
  float s = 0;
  for (int i = 0; i < n; i++) s += x[i];
  return n ? s / (float)n : 0.0f;
}

static const float MASTERED[STAGE_COUNT] = {0.97f, 0.85f, 0.95f, 0.85f, 0.90f, 0.85f, 0.80f, 2.0f};
static const float BOT_ELO[BOT_COUNT] = {200, 700, 1000, 1190, 1240};  // from tests/bot_stats.py; the forager is the anchor

static void make_plan(Rng *rng) {
  Plan *p = &T.plan;
  int s = T.s.stage;
  for (int k = 0; k < STAGE_COUNT; k++) p->stage_p[k] = 0.0f;
  float rest = s == 7 ? 0.25f : s ? 0.30f : 0.0f, sum = 0.0f, weak[STAGE_COUNT] = {0};
  for (int k = T.c.first_stage; k < s; k++) sum += weak[k] = 1.05f - average(T.s.school[k].good, T.s.school[k].n) + (k == 6 ? 0.5f : 0.0f);
  p->stage_p[s] = sum > 0.0f ? 1.0f - rest : 1.0f;
  for (int k = T.c.first_stage; k < s && sum > 0.0f; k++) p->stage_p[k] = rest * weak[k] / sum;  // old lessons, mostly the ones it is forgetting
  float wins = average(T.s.school[s].good, T.s.school[s].n);
  p->self_p = 0.55f;
  p->variety = T.c.variety;
  p->scatter = T.c.scatter;
  p->scatter_duel = T.c.scatter_duel;
  p->bot_p = s >= 6 && T.s.school[s].n > 100 ? fmaxf(0.08f + 0.2f * p->variety, 0.3f - 0.25f * wins) : 0.3f;   // people play differently from its own kind, so never without bots
  float kinds[BOT_COUNT] = {0.02f, 0.16f, 0.22f, 0.3f, 0.3f};
  if (s == 7) {  // The whole list is a lot at once: practise it with a rival that just sits there, until that works.
    float idle = 0.03f + 0.30f * (1.0f - T.s.alone);
    p->self_p -= idle * 0.7f;
    kinds[BOT_IDLE] = idle / p->bot_p * 0.98f;
    p->bot_p += idle;
  }
  memcpy(p->bot_kind_p, kinds, sizeof kinds);
  // Play mostly against the older versions that still win sometimes.
  float weight[SLOTS];
  p->n_active = 0;
  int newest = -1;
  for (int k = 0; k < SLOTS; k++) {
    const Slot *o = &T.s.slot[k];
    p->league_pi[k] = T.slot_pi[k];
    p->league_round[k] = o->round;
    weight[k] = o->used ? (1.0f - o->wins) * (1.0f - o->wins) + 0.03f : 0.0f;
    if (o->used && (newest < 0 || o->round > T.s.slot[newest].round)) newest = k;
  }
  if (newest >= 0) p->active[p->n_active++] = newest, weight[newest] = 0;
  while (p->n_active < ACTIVE) {
    float sum = 0;
    for (int k = 0; k < SLOTS; k++) sum += weight[k];
    if (sum <= 0) break;
    float u = rng_f(rng) * sum;
    for (int k = 0; k < SLOTS; k++)
      if (weight[k] > 0 && (u -= weight[k]) < 0) {
        p->active[p->n_active++] = k;
        weight[k] = 0;
        break;
      }
  }
}

static void join_league(void) {
  int used = 0, slot = -1;
  bool busy[SLOTS] = {0};
  for (int e = 0; e < T.E; e++)
    if (T.match[e].r.foe >= 0) busy[T.match[e].r.foe] = true;
  for (int k = 0; k < SLOTS; k++) used += T.s.slot[k].used;
  if (used >= LEAGUE) {  // retire the one we beat most
    int out = -1;
    for (int k = 0; k < SLOTS; k++)
      if (T.s.slot[k].used && (out < 0 || T.s.slot[k].wins > T.s.slot[out].wins)) out = k;
    T.s.slot[out].used = 0;
  }
  for (int k = 0; k < SLOTS && slot < 0; k++)
    if (!T.s.slot[k].used && !busy[k]) slot = k;
  if (slot < 0) return;  // all free slots are still finishing matches: next time
  T.s.slot[slot] = (Slot){.used = 1, .round = T.s.round, .elo = T.s.elo, .wins = 0.5f};
  memcpy(T.slot_pi[slot], T.pi, sizeof(float) * PI.n_params);
}

// --------------------------------------------------------------------------------------------------------------- saving
static const char *path_to(const char *name) {
  static char p[4][600];
  static int k;
  k = (k + 1) & 3;
  snprintf(p[k], sizeof p[k], "%s/%s", T.c.dir, name);
  return p[k];
}

static void replace_file(const char *tmp, const char *path) {
#ifdef _WIN32
  MoveFileExA(tmp, path, 1 | 8 /* replace, write through */);
#else
  rename(tmp, path);
#endif
}

static bool save_checkpoint(void) {
  const char *tmp = path_to("checkpoint.tmp"), *path = path_to("checkpoint.bin");
  FILE *f = fopen(tmp, "wb");
  if (!f) return false;
  T.s.lr = T.lr;
  bool ok = fwrite(&T.s, sizeof T.s, 1, f) == 1;
  float *pi[] = {T.pi, T.m_pi, T.v_pi}, *vf[] = {T.vf, T.m_vf, T.v_vf};
  for (int k = 0; k < 3; k++) ok = ok && fwrite(pi[k], sizeof(float), PI.n_params, f) == PI.n_params && fwrite(vf[k], sizeof(float), VF.n_params, f) == VF.n_params;
  for (int k = 0; k < SLOTS; k++)
    if (T.s.slot[k].used) ok = ok && fwrite(T.slot_pi[k], sizeof(float), PI.n_params, f) == PI.n_params;
  ok = fwrite("END!", 4, 1, f) == 1 && !fflush(f) && ok;
#ifndef _WIN32
  fsync(fileno(f));  // a power cut must not leave a half-written checkpoint behind
#endif
  ok = !fclose(f) && ok;
  if (ok) {
    replace_file(tmp, path);
    // and what it knows right now as a brain that can be played against (publish.py)
    if (brain_save(path_to("brains/latest.tmp"), T.pi, T.s.round, T.s.decisions, T.s.stage, T.s.elo, T.s.rules)) replace_file(path_to("brains/latest.tmp"), path_to("brains/latest.brain"));
  } else fprintf(stderr, "could not write %s (disk full?)\n", path);
  return ok;
}

static int load_checkpoint(void) {  // 1 loaded, 0 none there, -1 unusable
  FILE *f = fopen(path_to("checkpoint.bin"), "rb");
  if (!f) return 0;
  Save s;
  bool ok = fread(&s, sizeof s, 1, f) == 1 && !memcmp(s.magic, "HHSAVE2", 8) && s.obs == OBS_N && s.hidden1 == HIDDEN1 && s.hidden2 == HIDDEN2;
  if (ok) {
    T.s = s;
    float *pi[] = {T.pi, T.m_pi, T.v_pi}, *vf[] = {T.vf, T.m_vf, T.v_vf};
    for (int k = 0; k < 3; k++) ok = ok && fread(pi[k], sizeof(float), PI.n_params, f) == PI.n_params && fread(vf[k], sizeof(float), VF.n_params, f) == VF.n_params;
    for (int k = 0; k < SLOTS; k++)
      if (s.slot[k].used) ok = ok && fread(T.slot_pi[k], sizeof(float), PI.n_params, f) == PI.n_params;
    char end[4];
    ok = ok && fread(end, 4, 1, f) == 1 && !memcmp(end, "END!", 4);
  }
  fclose(f);
  return ok ? 1 : -1;
}

static void save_brain(void) {
  char name[64];
  snprintf(name, sizeof name, "brains/round-%09lld.brain", (long long)T.s.round);
  brain_save(path_to(name), T.pi, T.s.round, T.s.decisions, T.s.stage, T.s.elo, T.s.rules);
}

static void save_replay(const Result *r, int64_t round, const char *kind, const char *why) {
  char dir[80], file[160];
  snprintf(dir, sizeof dir, "replays/%d-%s", r->stage + 1, STAGES[r->stage].name);
  make_dir(path_to(dir));
  snprintf(file, sizeof file, "%s/%s-%09lld.json", dir, kind, (long long)round);
  if (!replay_save(path_to(file), r, round, why)) {
    fprintf(stderr, "replay of round %lld did not reproduce or could not be written\n", (long long)round);
    return;
  }
  FILE *f = fopen(path_to("replays/index.jsonl"), "ab");
  if (!f) return;
  fprintf(f, "{\"file\":\"%s\",\"round\":%lld,\"stage\":%d,\"why\":\"%s\",\"winner\":%d,\"seconds\":%.2f,\"points\":[%d,%d],\"foe\":\"%s\",\"side\":%d,\"lead_changes\":%d,\"comeback\":%d,\"time\":%lld}\n", file + 8, (long long)round,
          r->stage + 1, why, r->winner, (double)r->ticks / TICK_HZ, r->points[0], r->points[1], r->foe == FOE_NOBODY ? "none" : r->foe == FOE_SELF ? "itself" : r->foe == FOE_BOT ? "bot" : "older version", r->side,
          r->lead_changes, r->deficit, (long long)time(0));
  fclose(f);
}

// Books one finished match: round number, progress, records, strength.
static void book(const Result *r) {
  School *s = &T.s.school[r->stage];
  int64_t round = ++T.s.round;
  s->matches++;
  bool duel = STAGES[r->stage].players == 2, won = r->winner == r->side;
  int full = 0;
  for (int k = 0; k < KINDS; k++) full += STAGES[r->stage].need[k] ? 1000 : 0;
  bool finished = duel ? r->winner >= 0 && r->points[r->winner] >= full : r->points[0] >= full;
  bool idle = duel && r->foe == FOE_BOT && r->bot == BOT_IDLE, practice = idle || r->varied || r->moved;
  if (idle && !r->moved && r->stage == STAGE_COUNT - 1) T.s.alone += 0.01f * ((float)(finished && won) - T.s.alone);
  if (!practice && (!duel || r->foe == FOE_BOT)) {
    s->good[s->at] = duel ? (won ? 1.0f : r->winner < 0 ? 0.5f : 0.0f) : finished;
    s->secs[s->at] = (float)r->ticks / TICK_HZ;
    s->at = (s->at + 1) % WINDOW;
    if (s->n < WINDOW) s->n++;
  }
  if (duel && r->foe != FOE_SELF && !practice && (r->stage == T.s.stage || r->stage == STAGE_COUNT - 1)) {
    Slot *o = r->foe >= 0 ? &T.s.slot[r->foe] : 0;
    float foe = o ? o->elo : BOT_ELO[r->bot], got = won ? 1.0f : r->winner < 0 ? 0.5f : 0.0f;
    T.s.elo += 2.0f * (got - 1.0f / (1.0f + powf(10.0f, (foe - T.s.elo) / 400.0f)));
    if (o && o->round == r->foe_round) o->wins += (got - o->wins) * 0.04f, o->games++;
  }
  static bool due;  // the thousandth match is saved, or the first one after it that can be played back
  if (round % T.c.save_every == 0) due = true;
  if (due && !r->moved) save_replay(r, round, "round", "every so many rounds"), due = false;
  // Records. A new one must be clearly better, so that a day of training does not leave thousands of files.
  if (finished && !practice && (!s->fastest || r->ticks < s->fastest - TICK_HZ / 4)) {
    s->fastest = r->ticks;
    save_replay(r, round, "fastest", "fastest finish so far");
  }
  if (duel && !r->moved && r->foe != FOE_BOT && r->winner >= 0 && r->deficit > s->comeback && s->matches > 200) {
    s->comeback = r->deficit;
    save_replay(r, round, "comeback", "biggest comeback so far");
  }
  if (duel && !r->moved && r->foe != FOE_BOT && r->lead_changes > s->swings && s->matches > 200) {
    s->swings = r->lead_changes;
    save_replay(r, round, "thriller", "most lead changes so far");
  }
}

static float temperature(void) {
  FILE *f = fopen("/sys/class/thermal/thermal_zone0/temp", "r");
  if (!f) return 0.0f;
  int milli = 0;
  if (fscanf(f, "%d", &milli) != 1) milli = 0;
  fclose(f);
  return (float)milli * 1e-3f;
}

typedef struct { double t, seconds; int64_t decisions, round; PpoStats p; double score; int n; double play, learn; } Tally;

static void report(const Tally *a, bool quiet) {
  const School *s = &T.s.school[T.s.stage];
  double dt = now_seconds() - a->t, n = a->p.n > 0 ? a->p.n : 1;
  double speed = (double)(T.s.decisions - a->decisions) / dt, good = average(s->good, s->n), secs = average(s->secs, s->n);
  bool head = fopen(path_to("log.csv"), "rb") == 0;
  FILE *f = fopen(path_to("log.csv"), "ab");
  if (f) {
    if (head) fprintf(f, "hours,round,stage,decisions,per_second,score,mastery,match_seconds,policy_loss,value_loss,kl,clipped,entropy_dir,entropy_jump,entropy_dash,lr,elo,temperature\n");
    fprintf(f, "%.4f,%lld,%d,%lld,%.0f,%.3f,%.3f,%.2f,%.5f,%.5f,%.5f,%.4f,%.4f,%.4f,%.4f,%.2e,%.0f,%.1f\n", T.s.seconds / 3600, (long long)T.s.round, T.s.stage + 1, (long long)T.s.decisions, speed,
            a->n ? a->score / a->n : 0, good, secs, a->p.pg_loss / n, a->p.v_loss / n, a->p.approx_kl / n, a->p.clip_frac / n, a->p.entropy[0] / n, a->p.entropy[1] / n, a->p.entropy[2] / n, T.lr, T.s.elo, temperature());
    fclose(f);
  }
  if ((f = fopen(path_to("status.tmp"), "wb"))) {
    fprintf(f, "{\"time\":%lld,\"hours\":%.4f,\"round\":%lld,\"decisions\":%lld,\"per_second\":%.0f,\"stage\":%d,\"mastery\":%.3f,\"alone\":%.3f,\"needed\":%.2f,\"elo\":%.0f,\"temperature\":%.1f,\"threads\":%d,\"rules\":\"%012llx\",\"stages\":[",
            (long long)time(0), T.s.seconds / 3600, (long long)T.s.round, (long long)T.s.decisions, speed, T.s.stage + 1, good, T.s.alone, MASTERED[T.s.stage], T.s.elo, temperature(), pool_size(), (unsigned long long)T.s.rules);
    for (int k = 0; k < STAGE_COUNT; k++) {
      const School *q = &T.s.school[k];
      fprintf(f, "%s{\"name\":\"%s\",\"rounds\":%lld,\"mastery\":%.3f,\"seconds\":%.1f,\"fastest\":%.2f}", k ? "," : "", STAGES[k].name, (long long)q->matches, average(q->good, q->n), average(q->secs, q->n), (double)q->fastest / TICK_HZ);
    }
    fprintf(f, "]}\n");
    fclose(f);
    replace_file(path_to("status.tmp"), path_to("status.json"));
  }
  if (!quiet) {
    printf("%7.2f h  round %8lld  stage %d %-8s %3.0f %% %5.1f s, alone %3.0f %% | %6.2f M decisions, %4.0fk/s (%2.0f %% playing) | score %6.2f  value err %.3f  kl %.4f  entropy %.2f %.2f %.2f  lr %.1e  elo %4.0f\n", T.s.seconds / 3600, (long long)T.s.round,
           T.s.stage + 1, STAGES[T.s.stage].name, good * 100, secs, T.s.alone * 100, (double)T.s.decisions / 1e6, speed / 1e3, 100 * a->play / (a->play + a->learn + 1e-9), a->n ? a->score / a->n : 0, a->p.v_loss / n, a->p.approx_kl / n, a->p.entropy[0] / n,
           a->p.entropy[1] / n, a->p.entropy[2] / n, T.lr, T.s.elo);
    fflush(stdout);
  }
}

// ---------------------------------------------------------------------------------------------------------------- main
int train(const TrainCfg *c) {
  T.c = *c;
  T.reward = (RewardCfg){.gamma = c->gamma, .list = 5.0f, .win = 2.5f, .fall = 0.15f};
  T.ppo = (PpoCfg){.clip = 0.2f, .vf_coef = 0.5f, .ent_coef = {ENTROPY[0], ENTROPY[1], ENTROPY[2]}};
  for (char *q = T.c.dir + 1; *q; q++)
    if (*q == '/' || *q == '\\') {
      char keep = *q;
      *q = 0, make_dir(T.c.dir), *q = keep;
    }
  make_dir(T.c.dir), make_dir(path_to("replays")), make_dir(path_to("brains"));
  signal(SIGINT, on_signal), signal(SIGTERM, on_signal);
  pool_start(c->threads);

  int E = T.E = c->matches, S = T.S = 2 * E, H = T.H = c->horizon;
  size_t N = (size_t)(H + 1) * S;
  T.obs = big_alloc(N * OBS_N * sizeof(float));
  T.logp = big_alloc(N * 4), T.rew = big_alloc(N * 4), T.val = big_alloc(N * 4), T.adv = big_alloc(N * 4), T.ret = big_alloc(N * 4);
  T.act = big_alloc(N * ACT_HEADS), T.over = big_alloc(N), T.live = big_alloc(N), T.mask = big_alloc(N * 4), T.ids = big_alloc(N * 4);
  T.pi = big_alloc(PI.n_params * 4), T.m_pi = big_alloc(PI.n_params * 4), T.v_pi = big_alloc(PI.n_params * 4);
  T.vf = big_alloc(VF.n_params * 4), T.m_vf = big_alloc(VF.n_params * 4), T.v_vf = big_alloc(VF.n_params * 4);
  for (int k = 0; k < SLOTS; k++) T.slot_pi[k] = big_alloc(PI.n_params * 4);
  T.w = big_alloc(sizeof(Worker) * (size_t)c->threads);
  int per = E / c->threads + 1;
  for (int k = 0; k < c->threads; k++) {
    Worker *w = &T.w[k];
    fwd_new(&w->fwd);
    w->rng = rng_make(c->seed * 1000 + (uint64_t)k + (uint64_t)time(0) * 100000, 3);
    w->learn = learn_scratch_new(&PI, &VF);
    w->gpi = big_alloc(PI.n_params * 4), w->gvf = big_alloc(VF.n_params * 4);
    w->logits = big_alloc((size_t)per * 2 * ACT_LOGITS * 4);
    w->values = big_alloc((size_t)per * 2 * (H + 1) * 4), w->ids = big_alloc((size_t)per * 2 * (H + 1) * 4);
    w->acts = big_alloc((size_t)per * sizeof *w->acts), w->bot_in = big_alloc((size_t)per * 4);
  }

  int loaded = load_checkpoint();
  if (loaded < 0) {
    fprintf(stderr, "%s cannot be used: it is damaged or from another version. Move it away to start over.\n", path_to("checkpoint.bin"));
    return 1;
  }
  if (!loaded) {
    T.s = (Save){.magic = "HHSAVE2", .obs = OBS_N, .hidden1 = HIDDEN1, .hidden2 = HIDDEN2, .stage = c->first_stage, .lr = c->lr, .elo = 700.0f, .next_brain = 1000, .next_league = 0, .rules = rules_id()};
    nn_init_orthogonal(&PI, T.pi, 0.01f, c->seed);
    nn_init_orthogonal(&VF, T.vf, 1.0f, c->seed + 1);
    T.pi[PI.l[PI.n - 1].b + ACT.off[1] + 1] = -2.0f;  // start out jumping and dashing now and then, not all the time
    T.pi[PI.l[PI.n - 1].b + ACT.off[2] + 1] = -2.5f;
    save_brain();
  }
  T.lr = T.s.lr;
  if (loaded && T.s.rules != rules_id()) printf("Note: the rules or maps have changed since this run was saved. It goes on learning; older replays show only the paths.\n");
  T.s.rules = rules_id();
  printf("%s %s: stage %d, round %lld. Rules %012llx, %d threads, %d matches at a time, networks with %zu + %zu parameters.\n", loaded ? "Continuing" : "Starting", c->dir, T.s.stage + 1, (long long)T.s.round,
         (unsigned long long)T.s.rules, c->threads, E, PI.n_params, VF.n_params);
  fflush(stdout);

  Rng rng = rng_make(c->seed + (uint64_t)time(0), 11);
  make_plan(&rng);
  T.match = big_alloc(sizeof(Match) * (size_t)E);
  for (int e = 0; e < E; e++) {
    Match *m = &T.match[e];
    m->rng = rng_make(((uint64_t)rng_u32(&rng) << 32) | rng_u32(&rng), 100 + (uint64_t)e);
    match_begin(m, &T.plan);
    for (int s = 0; s < m->g.n_players; s++) observe(&m->g, s, &m->eyes[s], T.obs + (size_t)(2 * e + s) * OBS_N);
  }

  float best = loaded ? T.s.elo : 0;                    // strength of the last saved brain
  int64_t best_round = T.s.round;
  double t0 = now_seconds(), base = T.s.seconds, saved = t0;
  Tally tally = {.t = t0, .decisions = T.s.decisions};
  while (!stop_now && (c->hours <= 0 || now_seconds() - t0 < c->hours * 3600)) {
    double t = now_seconds();
    pool_run(rollout_job, 0);
    double t2 = now_seconds();
    for (int k = 0; k < c->threads; k++)
      for (int i = 0; i < T.w[k].n_res; i++) {
        const Result *r = &T.w[k].res[i];
        book(r);
        if (r->stage == T.s.stage) tally.score += r->score, tally.n++;
      }
    double t3 = now_seconds();
    PpoStats st = learn(&rng);
    T.s.decisions += T.n_ids;
    memcpy(T.obs, T.obs + (size_t)H * S * OBS_N, sizeof(float) * (size_t)S * OBS_N);  // the next rollout starts where this one ended
    for (size_t q = 0; q < sizeof(PpoStats) / sizeof(double); q++) ((double *)&tally.p)[q] += ((double *)&st)[q];
    double t4 = now_seconds();
    tally.play += t2 - t, tally.learn += t4 - t3;
    T.s.seconds = base + t4 - t0;

    School *s = &T.s.school[T.s.stage];
    bool mastered = s->n >= WINDOW && average(s->good, s->n) >= MASTERED[T.s.stage];
    if (T.s.stage < c->last_stage && (mastered || T.s.decisions - T.s.stage_start > c->patience)) {
      printf("Stage %d (%s) %s after %lld rounds.\n", T.s.stage + 1, STAGES[T.s.stage].name, mastered ? "mastered" : "left unfinished", (long long)s->matches);
      save_brain();
      T.s.stage++;
      T.s.stage_start = T.s.decisions;
      T.s.next_league = T.s.round;
    }
    if (T.s.stage >= 6 && T.s.round >= T.s.next_league) {
      join_league();
      T.s.next_league = T.s.round + 1000 + (T.s.round - 0) / 100;
    }
    // A brain is also saved whenever it has become clearly stronger: rivals for people who are still learning.
    bool better = T.s.stage == STAGE_COUNT - 1 && fabsf(T.s.elo - best) >= 35.0f && T.s.round - best_round >= 400;
    if (T.s.round >= T.s.next_brain || better) {
      save_brain();
      if (T.s.round >= T.s.next_brain) T.s.next_brain = T.s.round + 1000 + T.s.round / 8;
      best = T.s.elo, best_round = T.s.round;
    }
    make_plan(&rng);
    if (t4 - tally.t > (T.s.seconds < 3600 ? 15.0 : 60.0)) {
      report(&tally, false);
      tally = (Tally){.t = now_seconds(), .decisions = T.s.decisions};
    }
    if (t4 - saved > (T.s.seconds < 3600 ? 180.0 : 600.0)) save_checkpoint(), saved = now_seconds();  // not more often: it wears out memory cards
  }
  if (tally.p.n > 0) report(&tally, false);
  bool ok = save_checkpoint();
  printf("%s after %.2f hours of training, round %lld. Start again with the same command to go on.\n", ok ? "Saved" : "NOT SAVED", T.s.seconds / 3600, (long long)T.s.round);
  return !ok;
}
