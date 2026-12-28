#include "match.h"

#include <stddef.h>
#include <string.h>

#include "replay.h"

static int pick(Rng *r, const float *p, int n) {
  float sum = 0.0f;
  for (int i = 0; i < n; i++) sum += p[i];
  float u = rng_f(r) * sum;
  for (int i = 0; i < n; i++)
    if ((u -= p[i]) < 0.0f && p[i] > 0.0f) return i;
  return 0;
}

// Shaping: how promising hamster i's situation is, in rewards. Only differences of this are ever paid out (potential-based
// shaping), so it speeds learning up without changing what the best way to play is.
static float promise(const Game *g, int i, const RewardCfg *c) {
  const Ball *b = &g->b[i];
  const StageDef *st = g->st;
  const World *w = g->w;
  int parts = 0;
  float worth[KINDS], sum = 0.0f;
  for (int k = 0; k < KINDS; k++) parts += st->need[k] > 0;
  for (int k = 0; k < KINDS; k++) worth[k] = st->need[k] ? c->list / (float)(parts * st->need[k]) : 0.0f;
  bool nests = w->def->nest_r > 0, alive = b->respawn == 0;
  int x = grid_x(w, b->p.x), y = grid_y(w, b->p.y), room = CHEEKS - weight(b);

  float load = worth[SEED] * (float)b->cheeks[SEED] + worth[BERRY] * (float)b->cheeks[BERRY];
  if (load > 0.0f) {
    int d = w->home[i][y][x];
    float far = d == FAR ? 0.7f : hm_min((float)d * (1.0f / 8.0f / 28.0f), 1.0f);
    sum += load * (0.45f - 0.2f * far);
  }
  if (alive && worth[SEED] > 0.0f && needs(g, i, SEED) && (room > 0 || !nests)) {
    float best = 1e9f;
    for (int k = 0; k < MAX_ITEMS; k++)
      if (g->item[k].kind == SEED + 1) {
        float dx = g->item[k].p.x - b->p.x, dy = g->item[k].p.y - b->p.y, dz = g->item[k].p.z - b->p.z;
        best = hm_min(best, dx * dx + dy * dy + 4.0f * dz * dz);
      }
    sum += worth[SEED] * (nests ? 0.2f : 0.4f) / (1.0f + 0.3f * hm_sqrt(best));
  }
  if (alive && worth[BERRY] > 0.0f && needs(g, i, BERRY) && room >= BERRY_WEIGHT) {
    float best = 1.0f;
    for (int k = 0; k < MAX_ITEMS; k++)
      if (g->item[k].kind == BERRY + 1) {
        const Item *it = &g->item[k];
        int d = it->perch ? w->climb[it->perch - 1][y][x] : FAR;
        float f = it->perch ? (d == FAR ? 1.0f : (float)d * (1.0f / 8.0f / 32.0f)) : len2d(it->p.x - b->p.x, it->p.y - b->p.y) * (1.0f / 32.0f);
        best = hm_min(best, f);
      }
    sum += worth[BERRY] * 0.35f * (1.0f - best);
  }
  if (worth[NUT] > 0.0f && g->nut.live && b->stored[NUT] < st->need[NUT]) {
    float far = len2d(g->nut.p.x - w->def->nest[i].x, g->nut.p.y - w->def->nest[i].y);
    sum += worth[NUT] * 0.5f * (1.0f - hm_min(far * (1.0f / 30.0f), 1.0f));
    if (alive) sum += worth[NUT] * 0.1f / (1.0f + 0.3f * len2d(g->nut.p.x - b->p.x, g->nut.p.y - b->p.y));
  }
  return sum;
}

static float list_done(const Game *g, int i, const RewardCfg *c) {
  int parts = 0;
  for (int k = 0; k < KINDS; k++) parts += g->st->need[k] > 0;
  return c->list * (float)fullness(g, i) / (float)(1000 * parts);
}

// Practice start: the hamster wakes up somewhere on the map, often close to a berry. Otherwise it can take ages, or for ever, until it tries
// something for the first time that looks dangerous (one run never went for the berry at the end of the ruler).
static void scatter(Match *m, int i) {
  Game *g = &m->g;
  const World *w = g->w;
  int perch = w->def->n_perches && rng_f(&m->rng) < 0.6f ? rng_int(&m->rng, w->def->n_perches) : -1;
  for (int tries = 0; tries < 400; tries++) {
    int x = rng_int(&m->rng, w->gw), y = rng_int(&m->rng, w->gh);
    if (!w->stand[y][x] || w->boing[y][x] || (w->def->nest_r > 0 && w->home[i][y][x] == FAR)) continue;
    if (perch >= 0 && w->climb[perch][y][x] > 7 * 8) continue;  // a way of at most 7 units
    g->b[i].p = V(w->gx + (float)x * G, w->gy + (float)y * G, w->top[y][x] + BALL_R + 0.03f);
    m->r.moved = true;
    return;
  }
}

void match_begin(Match *m, const Plan *p) {
  Rng rng = m->rng;
  memset(m, 0, offsetof(Match, r) + offsetof(Result, log));  // all but the long button log
  m->rng = rng;
  Result *r = &m->r;
  r->stage = pick(&m->rng, p->stage_p, STAGE_COUNT);
  r->seed = (uint64_t)rng_u32(&m->rng) << 16 | rng_u32(&m->rng) >> 16;  // 48 bits: JavaScript numbers hold that exactly
  game_init(&m->g, r->stage, r->seed);
  r->foe = FOE_NOBODY;
  if (m->g.n_players == 2) {
    float u = rng_f(&m->rng);
    r->foe = u < p->self_p || (u >= p->self_p + p->bot_p && !p->n_active) ? FOE_SELF : u < p->self_p + p->bot_p ? FOE_BOT : p->active[rng_int(&m->rng, p->n_active)];
    if (r->foe != FOE_SELF) r->side = (int)(rng_u32(&m->rng) & 1);
    m->foe_heat = 1.0f;
    if (r->foe == FOE_BOT) {
      bot_init(&m->bot, r->bot = pick(&m->rng, p->bot_kind_p, BOT_COUNT), r->seed);
      if (r->bot != BOT_IDLE && rng_f(&m->rng) < p->variety) bot_vary(&m->bot), r->varied = true;
    } else if (r->foe >= 0) {
      r->foe_round = p->league_round[r->foe];
      if (rng_f(&m->rng) < 0.6f * p->variety) m->foe_heat = 1.0f + 2.0f * rng_f(&m->rng), r->varied = true;
    }
  }
  if (rng_f(&m->rng) < (m->g.n_players == 2 ? p->scatter_duel : p->scatter))
    for (int i = 0; i < m->g.n_players; i++)
      if (match_learns(m, i)) scatter(m, i);
  for (int i = 0; i < 2; i++) eyes_reset(&m->eyes[i], &m->g, i);
}

bool match_step(Match *m, const RewardCfg *c, float reward[2]) {
  Game *g = &m->g;
  Result *r = &m->r;
  bool two = g->n_players == 2;
  float done0 = list_done(g, 0, c), done1 = two ? list_done(g, 1, c) : 0.0f;
  int falls[2] = {g->tot[0].falls, g->tot[1].falls};
  if (g->tick == 0) {
    m->phi[0] = promise(g, 0, c);
    m->phi[1] = two ? promise(g, 1, c) : 0.0f;
  }
  for (int i = 0; i < g->n_players; i++) r->log[i][r->n] = replay_letter(m->in[i]);
  r->n++;
  for (int t = 0; t < STEP_TICKS; t++) game_tick(g, m->in[0], m->in[1]);

  bool over = g->phase == G_DONE;
  float phi[2] = {0};
  if (!over) {
    phi[0] = promise(g, 0, c);
    if (two) phi[1] = promise(g, 1, c);
  }
  float r0 = list_done(g, 0, c) - done0 + c->gamma * phi[0] - m->phi[0] - c->fall * (float)(g->tot[0].falls - falls[0]);
  float r1 = two ? list_done(g, 1, c) - done1 + c->gamma * phi[1] - m->phi[1] - c->fall * (float)(g->tot[1].falls - falls[1]) : 0.0f;
  m->phi[0] = phi[0];
  m->phi[1] = phi[1];
  if (two) {  // a duel is zero-sum: what helps the rival hurts me
    float d = r0 - r1;
    if (over && g->winner >= 0) {  // a finished list counts more than just being ahead at sunrise, the more the earlier
      float worth = c->win * (1.0f + hm_max(0.0f, (float)(g->end_tick - g->tick) / (float)(g->st->seconds * TICK_HZ)));
      d += g->winner == 0 ? worth : -worth;
    }
    reward[0] = d;
    reward[1] = -d;
  } else {    // alone: finish the list, the sooner the better
    if (over && fullness(g, 0) > 0 && g->tick < g->end_tick) r0 += c->win * (float)(g->end_tick - g->tick) / (float)(g->st->seconds * TICK_HZ);
    reward[0] = r0;
    reward[1] = 0.0f;
  }
  m->got[0] += reward[0];
  m->got[1] += reward[1];
  if (two) {
    int lead = fullness(g, 0) - fullness(g, 1), sign = (lead > 0) - (lead < 0);
    if (sign && sign != m->lead) {
      if (m->lead) r->lead_changes++;
      m->lead = sign;
    }
    if (-lead > m->worst[0]) m->worst[0] = -lead;
    if (lead > m->worst[1]) m->worst[1] = lead;
  }
  if (over) {
    r->ticks = g->tick;
    r->winner = g->winner;
    r->deficit = g->winner >= 0 ? m->worst[g->winner] : 0;
    r->hash = game_hash(g);
    r->score = m->got[r->side];
    for (int i = 0; i < 2; i++) {
      r->points[i] = i < g->n_players ? fullness(g, i) : 0;
      r->tot[i] = g->tot[i];
      for (int k = 0; k < KINDS; k++) r->stored[i][k] = g->b[i].stored[k];
    }
  } else {
    for (int i = 0; i < g->n_players; i++) eyes_look(&m->eyes[i], g, i);
  }
  return over;
}
