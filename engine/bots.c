#include "bots.h"

const BotStyle BOT_STYLES[BOT_COUNT] = {
    [BOT_IDLE] = {.greed = 99, .hunt = 99, .wander = 1.0f, .caution = 0.0f},
    [BOT_ROOKIE] = {.greed = 5, .hunt = 99, .wander = 0.30f, .caution = 0.3f},
    [BOT_FORAGER] = {.greed = 7, .hunt = 99, .wander = 0.03f, .caution = 1.0f},
    [BOT_BULLY] = {.greed = 6, .hunt = 3, .wander = 0.03f, .caution = 0.8f},
    [BOT_MISER] = {.greed = 3, .hunt = 9, .wander = 0.03f, .caution = 1.0f},
};

void bot_init(Bot *b, int kind, uint64_t seed) {
  *b = (Bot){.kind = kind, .rng = rng_make(seed, 77), .target = -1};
}

// Picks the direction that best leads to `goal` without rolling off something or into something.
static int steer(const Game *g, const Ball *b, v3 goal, float care, bool *jump, float *clear) {
  const World *w = g->w;
  float px = b->p.x + b->v.x * 0.12f, py = b->p.y + b->v.y * 0.12f;
  float wx = goal.x - b->p.x - b->v.x * 0.30f, wy = goal.y - b->p.y - b->v.y * 0.30f, wl = len2d(wx, wy) + 1e-3f;
  float best = -1e9f, reach = 1.2f + 0.35f * len2d(b->v.x, b->v.y);
  int pick = 0;
  *jump = false;
  for (int d = 1; d <= 16; d++) {
    float score = (wx * DIR_X[d] + wy * DIR_Y[d]) / wl, h = b->p.z - BALL_R, free = reach;
    bool hop = false;
    for (float s = 0.5f; s <= reach; s += 0.5f) {
      float t = top_at(w, px + DIR_X[d] * s, py + DIR_Y[d] * s);
      if (t < h - 2.5f) {  // a drop: is there something to land on beyond it?
        bool land = false;
        for (float q = s + 0.5f; q <= s + 3.0f && !land; q += 0.5f) land = hm_abs(top_at(w, px + DIR_X[d] * q, py + DIR_Y[d] * q) - h) < 0.7f;
        if (land && s <= wl) {
          score -= 0.35f;
          if (s < 1.1f) hop = true;
        } else {
          score -= care * 2.2f / s + 0.2f;
        }
        free = s;
        break;
      }
      if (t > h + 0.33f) {
        free = s;
        if (t > h + 1.05f) {
          score -= 1.6f / s;
          break;
        }
        score -= 0.15f;
        if (s < 1.3f) hop = true;
      }
      h = t;
    }
    if (score > best) best = score, pick = d, *jump = hop, *clear = free;
  }
  return pick;
}

uint32_t bot_act(Bot *bot, const Game *g, int me) {
  const BotStyle *st = &BOT_STYLES[bot->kind];
  const Ball *b = &g->b[me], *r = &g->b[!me];
  if (b->respawn > 0 || b->stun > 0) return 0;
  if (rng_f(&bot->rng) < st->wander) return bot->kind == BOT_IDLE ? (uint32_t)rng_int(&bot->rng, 3) == 0 : (uint32_t)rng_int(&bot->rng, 17);

  bool has_nest = g->w->def->nest_r > 0, rival = g->n_players == 2 && r->respawn == 0;
  float speed = len2d(b->v.x, b->v.y);
  v3 goal = b->p;
  bool attack = false;

  // Get out from under the paw first.
  if (g->cat_phase != CAT_REST && rng_f(&bot->rng) < 0.4f + 0.6f * st->caution) {
    float dx = b->p.x + b->v.x * 0.3f - g->cat_p.x, dy = b->p.y + b->v.y * 0.3f - g->cat_p.y, l = len2d(dx, dy);
    if (g->cat_phase == CAT_LOCKED && l < CAT_R + 1.0f) {
      if (l < 0.1f) dx = 1, dy = 0, l = 1;
      goal = V(b->p.x + dx / l * 4.0f, b->p.y + dy / l * 4.0f, b->p.z);
      bool jump;
      float clear;
      return (uint32_t)steer(g, b, goal, 1.0f, &jump, &clear) | (jump ? IN_JUMP : 0);
    }
  }

  int left = game_seconds_left(g);
  float home = has_nest ? len2d(g->w->def->nest[me].x - b->p.x, g->w->def->nest[me].y - b->p.y) : 0.0f;
  bool go_home = has_nest && b->carry && (b->carry >= st->greed || (float)left < home / 5.0f + 2.0f || b->in_nest || (home < 5.0f && b->carry >= 2));
  if (go_home) {
    goal = g->w->def->nest[me];
  } else if (rival && r->carry >= st->hunt && r->carry > b->carry && !r->in_nest) {
    float t = len2d(r->p.x - b->p.x, r->p.y - b->p.y) / 11.0f;
    goal = add(r->p, mul(r->v, hm_min(t, 0.8f)));
    attack = true;
  } else {
    float best = 1e9f;
    int pick = -1;
    for (int i = 0; i < MAX_SEEDS; i++) {
      const Seed *s = &g->seed[i];
      if (!s->kind || (has_nest && b->carry + (s->kind == 2 ? GOLD_WORTH : 1) > CHEEKS)) continue;
      v3 d = sub(s->p, add(b->p, mul(b->v, 0.3f)));
      float c = len2d(d.x, d.y) + 2.5f * hm_abs(s->p.z - b->p.z + BALL_R);
      if (s->kind == 2) c *= 0.4f;
      if (rival) {  // leave seeds the rival will certainly reach first
        v3 e = sub(s->p, r->p);
        if (len2d(e.x, e.y) < 0.5f * len2d(d.x, d.y)) c += 5.0f;
      }
      if (i == bot->target) c -= 1.0f;
      if (c < best) best = c, pick = i;
    }
    bot->target = pick;
    if (pick >= 0) goal = g->seed[pick].p;
    else if (has_nest && b->carry) goal = g->w->def->nest[me];
  }

  bool jump;
  float clear = 0;
  int d = steer(g, b, goal, 0.3f + 0.7f * st->caution, &jump, &clear);
  // Wedged against something: go around for a moment.
  bot->stuck = speed < 0.8f && !b->in_nest ? bot->stuck + 1 : 0;
  if (bot->stuck > 8) bot->stuck = 0, bot->detour = 6 + rng_int(&bot->rng, 8), bot->detour_dir = 1 + rng_int(&bot->rng, 16);
  if (bot->detour > 0) bot->detour--, d = bot->detour_dir, jump = true;

  uint32_t in = (uint32_t)d | (jump ? IN_JUMP : 0);
  float gx = goal.x - b->p.x, gy = goal.y - b->p.y, gl = len2d(gx, gy) + 1e-3f, aim = (gx * DIR_X[d] + gy * DIR_Y[d]) / gl;
  if (!b->dash_cd && aim > 0.95f) {
    if (attack && gl < 4.5f) in |= IN_DASH;
    if (!attack && gl > 7.0f && clear > 3.0f && st->caution > 0.5f) in |= IN_DASH;
  }
  return in;
}
