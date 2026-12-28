#include "arena.h"

#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "match.h"
#include "pool.h"
#include "replay.h"

typedef struct { const float *pi; float heat; int bot; bool vary; } Side;  // pi = 0: the scripted bot
typedef struct { Fwd fwd; float ob[OBS_MAX], logits[LOGITS_MAX]; Match m; } Table;

static const char *BOTS[BOT_COUNT] = {"idle", "rookie", "forager", "bully", "raider"};

// Plays one match exactly like training does: a choice takes effect one step after it was made.
static const Result *play(Table *t, int stage, uint64_t seed, uint64_t luck, const Side side[2]) {
  static const RewardCfg none = {.gamma = 1.0f};
  Match *m = &t->m;
  Bot bot[2];
  memset(m, 0, sizeof *m);
  m->rng = rng_make(luck, 17);
  m->r.stage = stage, m->r.seed = seed;
  game_init(&m->g, stage, seed);
  m->r.foe = m->g.n_players == 2 ? FOE_SELF : FOE_NOBODY;
  for (int s = 0; s < 2; s++) {
    eyes_reset(&m->eyes[s], &m->g, s);
    if (!side[s].pi) bot_init(&bot[s], side[s].bot, luck + (uint64_t)s);
    if (side[s].vary) bot_vary(&bot[s]);
  }
  for (;;) {
    uint8_t act[2][ACT_HEADS];
    uint32_t in[2] = {0};
    float reward[2];
    for (int s = 0; s < m->g.n_players; s++) {
      if (!side[s].pi) {
        in[s] = bot_act(&bot[s], &m->g, s);
        continue;
      }
      observe(&m->g, s, &m->eyes[s], t->ob);
      fwd_run(&t->fwd, &PI, side[s].pi, t->ob, 0, 1, t->logits, ACT_LOGITS);
      for (int k = 0; k < ACT_LOGITS; k++) t->logits[k] /= side[s].heat;
      act_sample(&m->rng, t->logits, act_mask(&m->g, s), act[s]);
    }
    if (match_step(m, &none, reward)) return &m->r;
    for (int s = 0; s < m->g.n_players; s++) {
      if (side[s].pi) match_choose(m, s, act[s]);
      else m->in[s] = in[s];
    }
  }
}

static bool get_player(const char *name, Side *s, BrainHead *h) {
  *s = (Side){.heat = 1.0f};
  memset(h, 0, sizeof *h);
  if (!strcmp(name, "bot:mix")) return s->bot = BOT_RAIDER, s->vary = true;  // another character in every match
  if (!strncmp(name, "bot:", 4)) {
    for (int k = 0; k < BOT_COUNT; k++)
      if (!strcmp(name + 4, BOTS[k])) return s->bot = k, true;
    return false;
  }
  char path[512];                                           // FILE@HEAT: more or less careful than in training
  snprintf(path, sizeof path, "%s", name);
  char *at = strrchr(path, '@');
  if (at) *at = 0, s->heat = (float)atof(at + 1);
  float *pi = big_alloc(sizeof(float) * PI.n_params);
  s->pi = pi;
  return s->heat > 0 && brain_load(path, pi, h);
}

// ------------------------------------------------------------------------------------------------------------------ rate
#define PLAYERS_MAX 64
static struct {
  Side side[PLAYERS_MAX];
  int n, stage, matches, jobs;
  int16_t pair[PLAYERS_MAX * PLAYERS_MAX][2];
  atomic_int next;
  _Atomic int points[PLAYERS_MAX][PLAYERS_MAX];  // half points: 2 for a win, 1 for a draw
  Table *table;
} R;

static void rate_job(int tid, void *arg) {
  (void)arg;
  for (int j; (j = atomic_fetch_add(&R.next, 1)) < R.jobs * R.matches;) {
    int a = R.pair[j / R.matches][0], b = R.pair[j / R.matches][1], swap = j & 1;
    Side s[2] = {R.side[swap ? b : a], R.side[swap ? a : b]};
    const Result *r = play(&R.table[tid], R.stage, 7000 + (uint64_t)(j % R.matches) / 2, (uint64_t)j * 7919 + 5, s);  // the same nights for every pair, both ways round
    int won = r->winner < 0 ? 1 : (r->winner == 0) != swap ? 2 : 0;
    atomic_fetch_add(&R.points[a][b], won);
    atomic_fetch_add(&R.points[b][a], 2 - won);
  }
}

int arena_rate(int argc, char **argv) {
  const char *out = 0, *names[PLAYERS_MAX];
  int threads = 4;
  R.stage = STAGE_COUNT - 1, R.matches = 40;
  for (int i = 0; i < argc; i++) {
    if (!strcmp(argv[i], "--out") && i + 1 < argc) out = argv[++i];
    else if (!strcmp(argv[i], "--matches") && i + 1 < argc) R.matches = atoi(argv[++i]);
    else if (!strcmp(argv[i], "--threads") && i + 1 < argc) threads = atoi(argv[++i]);
    else if (!strcmp(argv[i], "--stage") && i + 1 < argc) R.stage = atoi(argv[++i]) - 1;
    else if (R.n < PLAYERS_MAX) names[R.n++] = argv[i];
  }
  if (!out || R.n < 2 || R.matches < 2 || threads < 1 || R.stage < 0 || R.stage >= STAGE_COUNT || STAGES[R.stage].players != 2)
    return fprintf(stderr, "hamster rate --out FILE.json [--stage 8] [--matches 40] [--threads 4] PLAYER PLAYER ...   (a .brain file, FILE@1.8 for a clumsier one, or bot:NAME)\n"), 2;
  static BrainHead head[PLAYERS_MAX];
  for (int i = 0; i < R.n; i++)
    if (!get_player(names[i], &R.side[i], &head[i])) return fprintf(stderr, "cannot use %s\n", names[i]), 1;
  for (int i = 0; i < R.n; i++)
    for (int j = i + 1; j < R.n; j++) R.pair[R.jobs][0] = (int16_t)i, R.pair[R.jobs++][1] = (int16_t)j;
  pool_start(threads);
  R.table = big_alloc(sizeof(Table) * (size_t)threads);
  for (int k = 0; k < threads; k++) fwd_new(&R.table[k].fwd);
  pool_run(rate_job, 0);
  FILE *f = fopen(out, "wb");
  if (!f) return fprintf(stderr, "cannot write %s\n", out), 1;
  fprintf(f, "{\"stage\":%d,\"matches\":%d,\"players\":[", R.stage + 1, R.matches);
  for (int i = 0; i < R.n; i++) {
    fprintf(f, "%s{\"name\":\"", i ? "," : "");
    for (const char *c = names[i]; *c; c++) fputc(*c == '\\' || *c == '"' ? '/' : *c, f);  // Windows paths
    fprintf(f, "\",\"round\":%lld,\"stage\":%d}", (long long)head[i].round, head[i].stage + 1);
  }
  fprintf(f, "],\"score\":[");  // score[i][j]: share of points i won against j
  for (int i = 0; i < R.n; i++) {
    fprintf(f, "%s[", i ? "," : "");
    for (int j = 0; j < R.n; j++) fprintf(f, "%s%.4f", j ? "," : "", i == j ? 0.5 : (double)R.points[i][j] / (2.0 * R.matches));
    fprintf(f, "]");
  }
  fprintf(f, "]}\n");
  return fclose(f) != 0;
}

// ------------------------------------------------------------------------------------------------------------------ solo
int arena_solo(int argc, char **argv) {
  const char *brain = 0, *out = 0, *why = "recorded";
  int stage = 0, tries = 40;
  uint64_t seed = 1;
  float pick = 0.5f, heat = 1.0f;
  for (int i = 0; i + 1 < argc; i += 2) {
    const char *k = argv[i], *v = argv[i + 1];
    if (!strcmp(k, "--brain")) brain = v;
    else if (!strcmp(k, "--stage")) stage = atoi(v) - 1;
    else if (!strcmp(k, "--seed")) seed = strtoull(v, 0, 10);
    else if (!strcmp(k, "--tries")) tries = atoi(v);
    else if (!strcmp(k, "--pick")) pick = (float)atof(v);
    else if (!strcmp(k, "--heat")) heat = (float)atof(v);
    else if (!strcmp(k, "--why")) why = v;
    else if (!strcmp(k, "--out")) out = v;
  }
  if (!brain || stage < 0 || stage >= STAGE_COUNT || tries < 1 || heat <= 0)
    return fprintf(stderr, "hamster solo --brain FILE --stage 1-8 [--seed 1] [--tries 40] [--pick 0.5: which of the finished ones, 0 = fastest] [--heat 1] [--why TEXT] [--out REPLAY.json]\n"), 2;
  Side side[2];
  BrainHead h;
  if (!get_player(brain, &side[0], &h)) return fprintf(stderr, "cannot use %s\n", brain), 1;
  side[0].heat = heat;
  side[1] = side[0];
  Table *t = big_alloc(sizeof *t);
  fwd_new(&t->fwd);
  int full = 0, done = 0;
  for (int k = 0; k < KINDS; k++) full += STAGES[stage].need[k] ? 1000 : 0;
  int (*time_of)[2] = malloc(sizeof(int[2]) * (size_t)tries);
  if (!time_of) return 1;
  for (int k = 0; k < tries; k++) {
    const Result *r = play(t, stage, seed, (uint64_t)k * 104729 + 3, side);
    if (r->points[r->winner > 0] < full) continue;
    int at = done++;  // sorted by time
    while (at > 0 && time_of[at - 1][0] > r->ticks) time_of[at][0] = time_of[at - 1][0], time_of[at][1] = time_of[at - 1][1], at--;
    time_of[at][0] = r->ticks, time_of[at][1] = k;
  }
  int q = done ? (int)(pick * (float)(done - 1) + 0.5f) : 0;
  printf("{\"finished\":%.3f,\"seconds\":%.2f,\"fastest\":%.2f,\"median\":%.2f,\"round\":%lld}\n", (double)done / tries, done ? (double)time_of[q][0] / TICK_HZ : 0, done ? (double)time_of[0][0] / TICK_HZ : 0,
         done ? (double)time_of[done / 2][0] / TICK_HZ : 0, (long long)h.round);
  if (!out) return 0;
  if (!done) return 3;
  const Result *r = play(t, stage, seed, (uint64_t)time_of[q][1] * 104729 + 3, side);
  return replay_save(out, r, h.round, why) ? 0 : 1;
}
