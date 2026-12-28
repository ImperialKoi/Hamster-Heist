#include "bots.h"

const BotStyle BOT_STYLES[BOT_COUNT] = {
    [BOT_IDLE] = {.greed = 99, .hunt = 99, .raid = 0.0f, .wander = 1.0f, .caution = 0.0f},
    [BOT_ROOKIE] = {.greed = 4, .hunt = 99, .raid = 0.0f, .wander = 0.30f, .caution = 0.3f},
    [BOT_FORAGER] = {.greed = 6, .hunt = 99, .raid = 0.0f, .wander = 0.03f, .caution = 1.0f},
    [BOT_BULLY] = {.greed = 5, .hunt = 3, .raid = 0.2f, .wander = 0.03f, .caution = 0.8f},
    [BOT_RAIDER] = {.greed = 5, .hunt = 6, .raid = 1.0f, .wander = 0.03f, .caution = 0.9f},
};

void bot_init(Bot *b, int kind, uint64_t seed) {
  *b = (Bot){.kind = kind, .style = BOT_STYLES[kind], .rng = rng_make(seed, 77), .goal = GOAL_NONE};
}

void bot_vary(Bot *b) {
  Rng *r = &b->rng;
  float slips = rng_f(r);
  b->style.greed = 2 + rng_int(r, 7);
  b->style.hunt = rng_f(r) < 0.45f ? 99 : 1 + rng_int(r, 8);
  b->style.raid = rng_f(r) < 0.35f ? 0.0f : rng_f(r);
  b->style.wander = 0.02f + 0.28f * slips * slips;
  b->style.caution = 0.2f + 0.8f * rng_f(r);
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

// Next waypoint along a distance field towards its zero. Follows hops and gumdrops, so bots can climb.
static v3 follow(const World *w, const uint16_t f[GH_MAX][GW_MAX], v3 p, bool *hop) {
  static const int8_t DX[16] = {1, 0, -1, 0, 1, -1, -1, 1, 2, 1, -1, -2, -2, -1, 1, 2};
  static const int8_t DY[16] = {0, 1, 0, -1, 1, 1, -1, -1, 1, 2, 2, 1, -1, -2, -2, -1};
  int x = grid_x(w, p.x), y = grid_y(w, p.y);
  *hop = false;
  if (f[y][x] == FAR) {  // hugging a wall or in the air: aim for the best grid point nearby
    int best = FAR, bx = x, by = y;
    for (int b = -2; b <= 2; b++)
      for (int a = -2; a <= 2; a++) {
        int i = x + a, j = y + b;
        if (i >= 0 && j >= 0 && i < w->gw && j < w->gh && f[j][i] < best) best = f[j][i], bx = i, by = j;
      }
    return V(w->gx + (float)bx * G, w->gy + (float)by * G, w->top[by][bx]);
  }
  // Walk a few links ahead for a smooth line, but stop at the first one that leaves the ground.
  for (int step = 0; step < 4 && f[y][x]; step++) {
    int best = f[y][x], bx = x, by = y, reach = w->boing[y][x] ? 10 : 7;
    bool air = false;
    for (int k = 0; k < 16; k++)
      for (int m = 1; m <= (k < 8 ? reach : 3); m++) {
        int i = x + DX[k] * m, j = y + DY[k] * m;
        if (i < 0 || j < 0 || i >= w->gw || j >= w->gh || f[j][i] == FAR) break;
        float d = len2d((float)(DX[k] * m) * G, (float)(DY[k] * m) * G);
        int cost = (int)(d * 8.0f + 0.5f);
        bool jump = m > 1 || hm_abs(w->top[j][i] - w->top[y][x]) > 0.55f * d;
        if (f[j][i] + cost + (jump ? 8 : 0) <= f[y][x] && f[j][i] < best) best = f[j][i], bx = i, by = j, air = jump;
      }
    if (bx == x && by == y) break;
    if (air) {
      if (step == 0) *hop = !w->boing[y][x], x = bx, y = by;
      break;
    }
    x = bx, y = by;
  }
  return V(w->gx + (float)x * G, w->gy + (float)y * G, w->top[y][x]);
}

static float dist2(v3 a, v3 b) { return len2d(a.x - b.x, a.y - b.y); }

uint32_t bot_act(Bot *bot, const Game *g, int me) {
  const BotStyle *st = &bot->style;
  const Ball *b = &g->b[me], *r = &g->b[!me];
  const World *w = g->w;
  if (b->respawn > 0 || b->stun > 0) return 0;
  if (bot->kind == BOT_IDLE) return 0;
  if (rng_f(&bot->rng) < st->wander) return in_dir(rng_int(&bot->rng, 17));
  bool has_nest = w->def->nest_r > 0, rival = g->n_players == 2 && r->respawn == 0, hop = false, jump = false, attack = false;
  float clear = 0.0f, care = 0.3f + 0.7f * st->caution;

  // Get out from under the paw first.
  if (g->cat_phase == CAT_LOCKED && rng_f(&bot->rng) < 0.4f + 0.6f * st->caution) {
    float dx = b->p.x + b->v.x * 0.3f - g->cat_p.x, dy = b->p.y + b->v.y * 0.3f - g->cat_p.y, l = len2d(dx, dy);
    if (l < CAT_R + 1.0f) {
      if (l < 0.1f) dx = 1, dy = 0, l = 1;
      int d = steer(g, b, V(b->p.x + dx / l * 4.0f, b->p.y + dy / l * 4.0f, b->p.z), 1.0f, &jump, &clear);
      return in_dir(d) | (jump ? IN_JUMP : 0);
    }
  }
  // Someone is about to ram us: hop over it.
  if (rival && b->on_ground > 0 && (revving(r) ? r->dash_t < DASH_GO + DASH_SKID + 6 : dashing(r)) && dist2(r->p, b->p) < 4.0f) {
    float dx = b->p.x - r->p.x, dy = b->p.y - r->p.y;
    if (dx * r->face_x + dy * r->face_y > 0.8f * len2d(dx, dy) && rng_f(&bot->rng) < 0.5f * st->caution) return in_dir(1 + rng_int(&bot->rng, 16)) | IN_JUMP;
  }

  int load = weight(b), left = game_seconds_left(g);
  v3 nest = w->def->nest[me];
  float home = has_nest ? dist2(nest, b->p) : 0.0f;
  int goal = GOAL_NONE;
  float best = 1e9f;
  if (has_nest && load && (load >= st->greed || (float)left < home / 5.0f + 2.0f || b->in_nest == 1 || (home < 5.0f && load >= 2))) {
    goal = GOAL_HOME;
  } else {
    for (int i = 0; i < MAX_ITEMS; i++) {
      const Item *s = &g->item[i];
      if (!s->kind || !needs(g, me, s->kind - 1) || (has_nest && load + (s->kind - 1 == BERRY ? BERRY_WEIGHT : 1) > CHEEKS)) continue;
      float d = dist2(s->p, add(b->p, mul(b->v, 0.3f)));
      float c = d + 2.0f * hm_abs(s->p.z - b->p.z + BALL_R);
      if (s->perch) c = (float)w->climb[s->perch - 1][grid_y(w, b->p.y)][grid_x(w, b->p.x)] / 8.0f, c = hm_min(c, 60.0f) * 0.45f;
      if (rival && dist2(s->p, r->p) < 0.5f * d) c += 5.0f;  // the rival will get there first
      if (i == bot->goal) c -= 1.5f;
      if (c < best) best = c, goal = i;
    }
    if (g->nut.live && needs(g, me, NUT) && load < 3) {
      float c = dist2(g->nut.p, b->p) * 0.5f + dist2(g->nut.p, nest) * 0.35f - (bot->goal == GOAL_NUT ? 4.0f : 0.0f);
      if (c < best) best = c, goal = GOAL_NUT;
    }
    if (rival && r->in_nest != 1 && weight(r) >= st->hunt && weight(r) > load && dist2(r->p, b->p) < 9.0f) goal = GOAL_HUNT;
    if (rival && st->raid > 0.0f && r->open && load <= CHEEKS / 2 &&
        ((r->stored[SEED] >= 3 && needs(g, me, SEED)) || (r->stored[BERRY] && needs(g, me, BERRY)))) {
      float c = dist2(w->def->nest[!me], b->p) * (1.4f - 0.9f * st->raid);
      if (bot->goal == GOAL_RAID || c < best) goal = GOAL_RAID;  // and stay until the cheeks are half full or the lid shuts
    }
    if (goal == GOAL_NONE && load) goal = GOAL_HOME;
  }
  bot->goal = goal;

  v3 to = b->p;
  if (goal == GOAL_HOME) {
    to = home < 4.0f ? nest : follow(w, w->home[me], b->p, &hop);
  } else if (goal == GOAL_RAID) {
    v3 n = w->def->nest[!me];
    to = dist2(n, b->p) < 4.0f ? n : follow(w, w->home[!me], b->p, &hop);
  } else if (goal == GOAL_HUNT) {
    to = add(r->p, mul(r->v, hm_min(dist2(r->p, b->p) / 11.0f, 0.8f)));
    attack = true;
  } else if (goal == GOAL_NUT) {
    // Get behind the walnut as seen from home, then push through it.
    v3 n = add(g->nut.p, mul(g->nut.v, 0.15f));
    float dx = nest.x - n.x, dy = nest.y - n.y, l = len2d(dx, dy) + 1e-3f;
    dx /= l, dy /= l;
    float bx = b->p.x - n.x, by = b->p.y - n.y, along = bx * dx + by * dy, side = bx * dy - by * dx;
    if (along < -0.4f && hm_abs(side) < 0.55f - along * 0.25f) {
      to = V(n.x + dx * 2.0f - dy * side * -1.6f, n.y + dy * 2.0f + dx * side * -1.6f, b->p.z);  // push, correcting sideways drift
      if (l > 5.0f && hm_abs(side) < 0.12f && along < -1.0f) attack = true;
    } else {
      float s = side >= 0 ? 1.0f : -1.0f;
      to = along > -0.4f && hm_abs(side) < 1.7f ? V(n.x + dy * s * 2.2f - dx * 1.2f, n.y - dx * s * 2.2f - dy * 1.2f, b->p.z)
                                                : V(n.x - dx * 1.8f, n.y - dy * 1.8f, b->p.z);
    }
  } else if (goal >= 0) {
    const Item *s = &g->item[goal];
    to = s->perch && dist2(s->p, b->p) > 1.0f ? follow(w, w->climb[s->perch - 1], b->p, &hop) : s->p;
  } else {
    to = V(rng_range(&bot->rng, w->def->x0, w->def->x1), rng_range(&bot->rng, w->def->y0, w->def->y1), 0);
  }

  int d;
  float gx = to.x - b->p.x, gy = to.y - b->p.y, gl = len2d(gx, gy) + 1e-3f;
  bool climbing = goal >= 0 && goal < MAX_ITEMS && g->item[goal].perch;
  if (climbing || hop) {  // trust the path: it already avoids edges and knows where to hop
    float ax = gx / gl * 7.0f - b->v.x * 0.8f, ay = gy / gl * 7.0f - b->v.y * 0.8f;
    d = 1;
    for (int k = 2; k <= 16; k++)
      if (ax * DIR_X[k] + ay * DIR_Y[k] > ax * DIR_X[d] + ay * DIR_Y[d]) d = k;
    jump = hop && b->on_ground > 0 && (b->v.x * gx + b->v.y * gy) / gl > 1.5f;
  } else {
    d = steer(g, b, to, care, &jump, &clear);
  }

  // Wedged against something: go around for a moment.
  bot->stuck = len2d(b->v.x, b->v.y) < 0.8f && !b->in_nest ? bot->stuck + 1 : 0;
  if (bot->stuck > 8) bot->stuck = 0, bot->detour = 5 + rng_int(&bot->rng, 7), bot->detour_dir = 1 + rng_int(&bot->rng, 16);
  if (bot->detour > 0) bot->detour--, d = bot->detour_dir, jump = true;

  uint32_t in = in_dir(d) | (jump ? IN_JUMP : 0);
  float aim = (gx * DIR_X[d] + gy * DIR_Y[d]) / gl;
  if (!b->dash_cd && aim > 0.95f && !climbing) {
    if (attack && gl < 5.0f) in |= IN_DASH;
  }
  return in;
}
