#include "sim.h"

#include <string.h>

#include "maps_data.h"

const float DIR_X[17] = {0, 1, 0.92387953f, 0.70710678f, 0.38268343f, 0, -0.38268343f, -0.70710678f, -0.92387953f,
                         -1, -0.92387953f, -0.70710678f, -0.38268343f, 0, 0.38268343f, 0.70710678f, 0.92387953f};
const float DIR_Y[17] = {0, 0, 0.38268343f, 0.70710678f, 0.92387953f, 1, 0.92387953f, 0.70710678f, 0.38268343f,
                         0, -0.38268343f, -0.70710678f, -0.92387953f, -1, -0.92387953f, -0.70710678f, -0.38268343f};

const StageDef STAGES[STAGE_COUNT] = {
    {.name = "roll", .map = MAP_BOARD, .players = 1, .seeds = 1, .target = 8, .flags = ST_TOUCH | ST_SINGLE, .seconds = 30},
    {.name = "edges", .map = MAP_COASTERS, .players = 1, .seeds = 3, .target = 10, .flags = ST_TOUCH, .seconds = 45},
    {.name = "stash", .map = MAP_BOOKS, .players = 1, .seeds = 12, .target = 0, .flags = 0, .seconds = 60},
    {.name = "cat", .map = MAP_SILL, .players = 1, .seeds = 12, .target = 0, .flags = ST_CAT, .seconds = 60},
    {.name = "rival", .map = MAP_TIN, .players = 2, .seeds = 10, .target = 0, .flags = ST_OVERTIME, .seconds = 60},
    {.name = "desk", .map = MAP_DESK, .players = 2, .seeds = 18, .target = 0, .flags = ST_CAT | ST_GOLD | ST_FRENZY | ST_OVERTIME, .seconds = 120},
};

// ------------------------------------------------------------------------------------------------------------ map tables
World WORLDS[MAP_COUNT];

static void solid_bounds(const Solid *s, v3 *lo, v3 *hi) {
  v3 e;
  v3 c = s->c;
  if (s->kind == SOLID_BOX) {
    e = V(hm_abs(s->ax.x) * s->h.x + hm_abs(s->ay.x) * s->h.y + hm_abs(s->az.x) * s->h.z,
          hm_abs(s->ax.y) * s->h.x + hm_abs(s->ay.y) * s->h.y + hm_abs(s->az.y) * s->h.z,
          hm_abs(s->ax.z) * s->h.x + hm_abs(s->ay.z) * s->h.y + hm_abs(s->az.z) * s->h.z);
  } else if (s->kind == SOLID_CAP) {
    c = add(s->c, mul(s->ax, 0.5f));
    e = V(hm_abs(s->ax.x) * 0.5f, hm_abs(s->ax.y) * 0.5f, hm_abs(s->ax.z) * 0.5f);
  } else {
    e = V(s->h.x, s->h.x, s->kind == SOLID_CYL ? s->h.z : 0.0f);
  }
  e = add(e, V(s->r, s->r, s->r));
  *lo = sub(c, e);
  *hi = add(c, e);
}

static uint8_t stand[GH_MAX][GW_MAX];  // a ball can rest here without touching anything but the floor

static bool stands_at(const World *w, float x, float y, float z) {
  v3 p = V(x, y, z + BALL_R + 0.03f), n;
  for (int k = 0; k < w->def->n_solids; k++)
    if (solid_hit(&w->def->solids[k], p, BALL_R * 0.96f, &n) > 0.0f) return false;
  return true;
}

// Cost (1/8 units) of getting a ball from grid point a straight to b, 0 if it can't: roll, drop, hop up or jump a gap.
static int link_cost(const World *w, int ax, int ay, int bx, int by) {
  if (ax < 0 || ay < 0 || ax >= w->gw || ay >= w->gh || !stand[ay][ax] || !stand[by][bx]) return 0;
  float za = w->top[ay][ax], zb = w->top[by][bx], dx = (float)(bx - ax) * G, dy = (float)(by - ay) * G;
  float d = len2d(dx, dy), rise = zb - za;
  int cost = (int)(d * 8.0f + 0.5f);
  if (d < 0.75f && hm_abs(rise) <= 0.55f * d) return cost;
  if (rise > 1.0f || d > 3.6f || (d < 0.75f && rise > 0.0f)) return 0;
  // In the air: nothing on the way may stick out above the flight path, which starts and ends near the ground.
  int n = (int)(d / G);
  float hi = hm_max(za, zb) + 0.15f;
  for (int i = 1; i < n; i++) {
    float t = (float)i / (float)n;
    if (top_at(w, w->gx + ((float)ax + (float)(bx - ax) * t) * G, w->gy + ((float)ay + (float)(by - ay) * t) * G) > hi) return 0;
  }
  return cost + 8;
}

// Shortest rolling distances from everywhere to grid point (tx, ty), or the other way round if `outward`. The two differ:
// a ball can drop off a mug but never get up there.
static void distance_field(const World *w, int tx, int ty, bool outward, uint16_t out[GH_MAX][GW_MAX]) {
  static uint16_t queue[GH_MAX * GW_MAX];
  static uint8_t queued[GH_MAX][GW_MAX];
  static const int8_t JX[16] = {1, 0, -1, 0, 1, -1, -1, 1, 2, 1, -1, -2, -2, -1, 1, 2};
  static const int8_t JY[16] = {0, 1, 0, -1, 1, 1, -1, -1, 1, 2, 2, 1, -1, -2, -2, -1};
  const int cap = GH_MAX * GW_MAX;
  for (int j = 0; j < GH_MAX; j++)
    for (int i = 0; i < GW_MAX; i++) out[j][i] = FAR, queued[j][i] = 0;
  int head = 0, count = 1;
  queue[0] = (uint16_t)(ty * GW_MAX + tx);
  out[ty][tx] = 0;
  while (count) {
    int c = queue[head];
    head = (head + 1) % cap;
    count--;
    int bx = c % GW_MAX, by = c / GW_MAX;
    queued[by][bx] = 0;
    for (int k = 0; k < 16; k++)
      for (int m = 1; m <= (k < 8 ? 7 : 3); m++) {
        int ax = bx - JX[k] * m, ay = by - JY[k] * m;
        int cost = outward ? (ax >= 0 && ay >= 0 && ax < w->gw && ay < w->gh ? link_cost(w, bx, by, ax, ay) : 0) : link_cost(w, ax, ay, bx, by);
        if (!cost || out[by][bx] + cost >= out[ay][ax]) continue;
        out[ay][ax] = (uint16_t)(out[by][bx] + cost);
        if (!queued[ay][ax]) {
          queued[ay][ax] = 1;
          queue[(head + count++) % cap] = (uint16_t)(ay * GW_MAX + ax);
        }
      }
  }
}

static void nearest_stand(const World *w, v3 p, int *x, int *y) {
  float best = 1e9f;
  for (int j = 0; j < w->gh; j++)
    for (int i = 0; i < w->gw; i++) {
      float dx = w->gx + (float)i * G - p.x, dy = w->gy + (float)j * G - p.y, d = dx * dx + dy * dy;
      if (stand[j][i] && d < best) best = d, *x = i, *y = j;
    }
}

static void world_init(World *w, const MapDef *m) {
  memset(w, 0, sizeof *w);
  w->def = m;
  w->gx = m->x0 - 2.0f;
  w->gy = m->y0 - 2.0f;
  w->gw = (int)((m->x1 - m->x0 + 4.0f) / G + 0.5f) + 1;
  w->gh = (int)((m->y1 - m->y0 + 4.0f) / G + 0.5f) + 1;
  if (w->gw > GW_MAX || w->gh > GH_MAX) __builtin_trap();

  for (int k = 0; k < m->n_solids; k++) {
    v3 lo, hi;
    solid_bounds(&m->solids[k], &lo, &hi);
    float e = BALL_R + 0.15f;
    for (int j = 0; j < GH_MAX / 2; j++)
      for (int i = 0; i < GW_MAX / 2; i++) {
        float x = w->gx + (float)i, y = w->gy + (float)j;
        if (lo.x - e > x + 1.0f || hi.x + e < x || lo.y - e > y + 1.0f || hi.y + e < y) continue;
        if (w->cell_n[j][i] == CELL_MAX) __builtin_trap();  // too many props in one place: raise CELL_MAX
        w->cell[j][i][w->cell_n[j][i]++] = (uint8_t)k;
      }
  }
  for (int j = 0; j < w->gh; j++)
    for (int i = 0; i < w->gw; i++) {
      float x = w->gx + (float)i * G, y = w->gy + (float)j * G, t = NO_TOP;
      for (int k = 0; k < m->n_solids; k++) t = hm_max(t, solid_top(&m->solids[k], x, y));
      w->top[j][i] = t;
      stand[j][i] = t > NO_TOP && x >= m->x0 && x <= m->x1 && y >= m->y0 && y <= m->y1 && stands_at(w, x, y, t);
    }
  static uint16_t reach[GH_MAX][GW_MAX];
  for (int s = 0; s < 2; s++) {
    int x = 0, y = 0;
    nearest_stand(w, m->nest_r > 0 ? m->nest[s] : m->start[s], &x, &y);
    distance_field(w, x, y, false, w->home[s]);
    if (!s) distance_field(w, x, y, true, reach);
  }
  for (int j = 1; j + 1 < w->gh; j++)
    for (int i = 1; i + 1 < w->gw; i++) {
      float t = w->top[j][i], x = w->gx + (float)i * G, y = w->gy + (float)j * G;
      if (!stand[j][i] || w->home[0][j][i] == FAR || w->home[1][j][i] == FAR || reach[j][i] == FAR) continue;
      bool ok = true;
      for (int b = -1; b <= 1; b++)
        for (int a = -1; a <= 1; a++)
          if (hm_abs(w->top[j + b][i + a] - t) > 0.12f) ok = false;
      for (int s = 0; s < 2 && m->nest_r > 0; s++)
        if (len2d(x - m->nest[s].x, y - m->nest[s].y) < m->nest_r + 0.8f) ok = false;
      if (!ok) continue;
      w->can[j][i] = 1;
      for (int z = 0; z < m->n_zones; z++)
        if (x >= m->zones[z][0] && x <= m->zones[z][2] && y >= m->zones[z][1] && y <= m->zones[z][3]) {
          w->spots[w->n_spots++] = (uint16_t)(j * GW_MAX + i);
          break;
        }
    }
  if (!w->n_spots) __builtin_trap();
  for (int j = 0; j < w->gh; j++)
    for (int i = 0; i < w->gw; i++) {
      int best = 1 << 30;
      for (int b = 0; b < w->gh; b++)
        for (int a = 0; a < w->gw; a++) {
          int d = (a - i) * (a - i) + (b - j) * (b - j);
          if (w->can[b][a] && d < best) best = d, w->near_can[j][i] = (uint16_t)(b * GW_MAX + a);
        }
    }
}

void worlds_init(void) {
  for (int i = 0; i < MAP_COUNT; i++)
    if (MAPS[i].n_solids && !WORLDS[i].def) world_init(&WORLDS[i], &MAPS[i]);
}

// --------------------------------------------------------------------------------------------------------------- helpers
static void event(Game *g, int type, int who, int n, v3 p) {
  if (g->n_ev < MAX_EVENTS) g->ev[g->n_ev++] = (Event){(int16_t)type, (int16_t)who, (int16_t)n, p};
}

static v3 grid_point(const World *w, int c) {
  int i = c % GW_MAX, j = c / GW_MAX;
  return V(w->gx + (float)i * G, w->gy + (float)j * G, w->top[j][i]);
}

static Seed *add_seed(Game *g, int kind, v3 at, v3 from, int wake) {
  for (int i = 0; i < MAX_SEEDS; i++)
    if (!g->seed[i].kind) {
      g->seed[i] = (Seed){.p = at, .from = from, .kind = (int16_t)kind, .wake = (int16_t)wake};
      return &g->seed[i];
    }
  return 0;  // no room: the spawner tops the field up again later
}

static v3 jitter(Game *g, v3 p) {
  p.x += rng_range(&g->rng, -0.18f, 0.18f);
  p.y += rng_range(&g->rng, -0.18f, 0.18f);
  return p;
}

// A fresh spot away from other seeds and from both hamsters: the best of a few random tries.
static v3 fresh_spot(Game *g) {
  v3 best = {0};
  float best_score = -1.0f;
  for (int t = 0; t < 5; t++) {
    v3 p = grid_point(g->w, g->w->spots[rng_int(&g->rng, g->w->n_spots)]);
    float score = 36.0f;
    for (int i = 0; i < MAX_SEEDS; i++)
      if (g->seed[i].kind) {
        v3 d = sub(g->seed[i].p, p);
        score = hm_min(score, dot(d, d));
      }
    for (int i = 0; i < g->n_players; i++) {
      v3 d = sub(g->b[i].p, p);
      score = hm_min(score, dot(d, d) * 0.6f);
    }
    if (score > best_score) best_score = score, best = p;
  }
  return jitter(g, best);
}

// Knocks n seeds (by weight) out of hamster i's cheeks, thrown roughly along (dx, dy).
static int spill(Game *g, int i, int n, float dx, float dy) {
  Ball *b = &g->b[i];
  if (n > b->carry) n = b->carry;
  if (n <= 0) return 0;
  int out = 0;
  float base = 0.0f, l = len2d(dx, dy);
  if (l > 1e-3f) {  // angle in turns, to the nearest of the 16 directions
    int k = 1;
    for (int d = 2; d <= 16; d++)
      if (DIR_X[d] * dx + DIR_Y[d] * dy > DIR_X[k] * dx + DIR_Y[k] * dy) k = d;
    base = (float)(k - 1) / 16.0f;
  }
  while (out < n) {
    int kind = b->gold ? 2 : 1;  // the peanut is the first thing to pop out
    float s, c, r = rng_range(&g->rng, SPILL_NEAR, SPILL_FAR);
    hm_sincos(base + rng_range(&g->rng, -0.22f, 0.22f), &s, &c);
    int gx = grid_x(g->w, b->p.x + c * r), gy = grid_y(g->w, b->p.y + s * r);
    v3 at = jitter(g, grid_point(g->w, g->w->near_can[gy][gx]));
    add_seed(g, kind, at, b->p, SPILL_FLIGHT);
    int weight = kind == 2 ? GOLD_WORTH : 1;
    if (kind == 2) b->gold = 0;
    b->carry -= (int16_t)weight;
    out += weight;
  }
  if (b->carry < 0) b->carry = 0;
  g->tot[i].spilled += out;
  b->mercy = MERCY;
  event(g, EV_SPILL, i, out, b->p);
  return out;
}

static bool at_home(const Game *g, int i) {
  const MapDef *m = g->w->def;
  const Ball *b = &g->b[i];
  return m->nest_r > 0 && hm_abs(b->p.z - m->nest[i].z) < 1.5f && len2d(b->p.x - m->nest[i].x, b->p.y - m->nest[i].y) < m->nest_r;
}

static void place(Game *g, int i) {
  Ball *b = &g->b[i];
  b->p = g->w->def->start[i];
  b->p.z += BALL_R + 0.02f;
  b->v = V(0, 0, 0);
  b->ground = V(0, 0, 1);
  b->on_ground = COYOTE;
  b->stun = b->dash_t = b->respawn = 0;
  b->mercy = MERCY;
  b->last_hit = 9999;
}

// --------------------------------------------------------------------------------------------------------------- the ball
static void fall(Game *g, int i) {
  Ball *b = &g->b[i];
  g->tot[i].falls++;
  if (g->n_players == 2 && b->last_hit < 3 * TICK_HZ) g->tot[!i].knockoffs++;
  event(g, EV_FALL, i, b->carry, b->p);
  // What it carried turns up around the desk again.
  if (b->gold) add_seed(g, 2, g->w->def->gold, b->p, SPILL_FLIGHT * 2), b->carry -= GOLD_WORTH, b->gold = 0;
  for (; b->carry > 0; b->carry--) {
    g->tot[i].spilled++;
    add_seed(g, 1, fresh_spot(g), b->p, SPILL_FLIGHT * 2);
  }
  b->respawn = RESPAWN;
}

static void collide(Game *g, int i) {
  Ball *b = &g->b[i];
  const World *w = g->w;
  int cx = hm_floor(b->p.x - w->gx), cy = hm_floor(b->p.y - w->gy);
  bool touching = false;
  float impact = 0.0f, wall = 0.0f;
  if (cx >= 0 && cy >= 0 && cx < GW_MAX / 2 && cy < GH_MAX / 2) {
    const uint8_t *list = w->cell[cy][cx];
    int n = w->cell_n[cy][cx];
    // Always resolve the deepest contact first. Two flush surfaces then act as one, without a bump at the seam.
    for (int it = 0; it < 4; it++) {
      float deepest = 0.0f;
      v3 bn = {0};
      for (int k = 0; k < n; k++) {
        v3 nrm;
        float d = solid_hit(&w->def->solids[list[k]], b->p, BALL_R, &nrm);
        if (d > deepest) deepest = d, bn = nrm;
      }
      if (deepest <= 1e-5f) break;
      b->p = add(b->p, mul(bn, deepest));
      float vn = dot(b->v, bn);
      bool floor = bn.z > 0.55f;
      if (vn < 0.0f) {
        float e = floor ? (vn < -6.0f ? 0.25f : 0.0f) : WALL_BOUNCE;
        b->v = sub(b->v, mul(bn, vn * (1.0f + e)));
        if (floor) impact = hm_max(impact, -vn);
        else wall = hm_max(wall, -vn);
      }
      if (floor) touching = true, b->ground = bn;
    }
  }
  if (touching) {
    if (b->on_ground == 0 && impact > 2.0f) event(g, EV_LAND, i, (int)(impact * 10.0f), b->p);
    b->on_ground = COYOTE;
  } else if (b->on_ground > 0) {
    b->on_ground--;
  }
  if (wall > 2.0f) event(g, EV_WALL, i, (int)(wall * 10.0f), b->p);
}

static void ball_tick(Game *g, int i, uint32_t in) {
  Ball *b = &g->b[i];
  if (b->respawn > 0) {
    if (--b->respawn == 0) {
      place(g, i);
      event(g, EV_RESPAWN, i, 0, b->p);
    }
    return;
  }
  if (b->jump_lock > 0) b->jump_lock--;
  if (b->dash_t > 0) b->dash_t--;
  if (b->dash_cd > 0) b->dash_cd--;
  if (b->mercy > 0) b->mercy--;
  if (b->last_hit < 9999) b->last_hit++;
  if (b->stun > 0) b->stun--, in = 0;
  int d = (int)(in & IN_DIR);
  if (d > 16) d = 0;

  float accel = ROLL_ACCEL * (1.0f - SLOW_PER_SEED * (float)b->carry);
  v3 dir = V(DIR_X[d], DIR_Y[d], 0);
  if (b->on_ground == COYOTE) {
    dir = sub(dir, mul(b->ground, dot(dir, b->ground)));
    float drag = b->dash_t > 0 ? ROLL_DRAG * 0.25f : ROLL_DRAG;
    if (b->dash_t > 0) accel *= 0.5f;
    b->v = add(b->v, mul(dir, accel * DT));
    b->v = sub(b->v, mul(b->v, drag * DT));
  } else {
    b->v.x += dir.x * accel * AIR_CONTROL * DT - b->v.x * AIR_DRAG * DT;
    b->v.y += dir.y * accel * AIR_CONTROL * DT - b->v.y * AIR_DRAG * DT;
  }
  b->v.z -= GRAVITY * DT;

  if ((in & IN_JUMP) && b->on_ground > 0 && !b->jump_lock) {
    b->v.z = hm_max(b->v.z, 0.0f) + JUMP_V;
    b->on_ground = 0;
    b->jump_lock = JUMP_LOCK;
    g->tot[i].jumps++;
    event(g, EV_JUMP, i, 0, b->p);
  }
  if ((in & IN_DASH) && !b->dash_cd) {
    float speed = len2d(b->v.x, b->v.y);
    float dx = DIR_X[d], dy = DIR_Y[d];
    if (!d && speed > 0.5f) dx = b->v.x / speed, dy = b->v.y / speed;
    if (dx != 0.0f || dy != 0.0f) {
      float along = hm_max(b->v.x * dx + b->v.y * dy, 0.0f);
      float s = hm_min(along + DASH_V, DASH_MAX);
      b->v.x = dx * s;
      b->v.y = dy * s;
      if (b->v.z < 0.0f) b->v.z *= 0.3f;
      b->dash_t = DASH_TICKS;
      b->dash_cd = DASH_COOLDOWN;
      g->tot[i].dashes++;
      event(g, EV_DASH, i, 0, b->p);
    }
  }
  b->p = add(b->p, mul(b->v, DT));
  collide(g, i);
  if (b->p.z < g->w->def->kill_z) fall(g, i);
}

// Hamster `by` hit hamster `i` at `speed` along (dx, dy).
static void rammed(Game *g, int i, float speed, float dx, float dy) {
  Ball *b = &g->b[i], *a = &g->b[!i];
  bool dashed = a->dash_t > 0;
  b->last_hit = 0;
  if (dashed) {
    b->v.x += dx * DASH_RAM_KICK;
    b->v.y += dy * DASH_RAM_KICK;
    b->v.z += DASH_RAM_LIFT;
    b->stun = DASH_STUN;
    a->dash_t = 0;
  }
  g->tot[!i].rams++;
  g->tot[i].rammed++;
  event(g, EV_RAM, !i, (int)(speed * 10.0f), b->p);
  if (b->mercy > 0 || at_home(g, i) || !b->carry) return;
  float share = hm_clamp((speed - RAM_MIN) / (RAM_FULL - RAM_MIN), 0.15f, 1.0f);
  if (dashed) share = hm_max(share, 0.5f);
  int n = (int)((float)b->carry * share + 0.999f);
  g->tot[!i].stolen += spill(g, i, n, dx, dy);
}

static void ball_vs_ball(Game *g) {
  Ball *a = &g->b[0], *b = &g->b[1];
  if (a->respawn > 0 || b->respawn > 0) return;
  v3 d = sub(b->p, a->p);
  float d2 = dot(d, d);
  if (d2 >= 4.0f * BALL_R * BALL_R || d2 < 1e-8f) return;
  float l = hm_sqrt(d2);
  v3 n = mul(d, 1.0f / l);
  float ma = 1.0f + MASS_PER_SEED * (float)a->carry, mb = 1.0f + MASS_PER_SEED * (float)b->carry, inv = 1.0f / (ma + mb);
  float pen = 2.0f * BALL_R - l;
  a->p = sub(a->p, mul(n, pen * mb * inv));
  b->p = add(b->p, mul(n, pen * ma * inv));
  float va = dot(a->v, n), vb = dot(b->v, n), closing = va - vb;
  if (closing <= 0.0f) return;
  float j = (1.0f + BALL_BOUNCE) * closing * ma * mb * inv;
  a->v = sub(a->v, mul(n, j / ma));
  b->v = add(b->v, mul(n, j / mb));
  if (closing < 1.0f) return;
  event(g, EV_BUMP, -1, (int)(closing * 10.0f), mul(add(a->p, b->p), 0.5f));
  // Who hit whom: each side's own speed towards the other, less half of what came back.
  float hit_b = hm_max(va, 0.0f) - 0.5f * hm_max(-vb, 0.0f), hit_a = hm_max(-vb, 0.0f) - 0.5f * hm_max(va, 0.0f);
  if (hit_b > RAM_MIN) rammed(g, 1, hit_b, n.x, n.y);
  if (hit_a > RAM_MIN) rammed(g, 0, hit_a, -n.x, -n.y);
}

// ----------------------------------------------------------------------------------------------------- seeds, nests, cat
static void score(Game *g, int i, int n) {
  g->b[i].banked += (int16_t)n;
  g->tot[i].banked += n;
}

static void seeds_tick(Game *g) {
  bool touch = g->st->flags & ST_TOUCH;
  int live = 0;
  for (int k = 0; k < MAX_SEEDS; k++) {
    Seed *s = &g->seed[k];
    if (!s->kind) continue;
    if (s->kind == 1) live++;
    if (s->wake > 0) {
      s->wake--;
      continue;
    }
    // The closer hamster gets it; on a tie nobody has an edge from being player 0.
    int who = -1;
    float best = GRAB_R * GRAB_R;
    for (int q = 0; q < g->n_players; q++) {
      int i = (g->tick & 1) ? !q && g->n_players == 2 : q;
      const Ball *b = &g->b[i];
      if (b->respawn > 0 || b->stun > 0) continue;
      float dx = b->p.x - s->p.x, dy = b->p.y - s->p.y, dz = b->p.z - BALL_R - s->p.z;
      float d2 = dx * dx + dy * dy;
      if (d2 < best && hm_abs(dz) < 0.6f && (touch || b->carry + (s->kind == 2 ? GOLD_WORTH : 1) <= CHEEKS)) best = d2, who = i;
    }
    if (who < 0) continue;
    g->tot[who].grabbed++;
    if (touch) {
      score(g, who, 1);
      event(g, EV_GRAB, who, g->b[who].banked, s->p);
    } else if (s->kind == 2) {
      g->b[who].gold = 1;
      g->b[who].carry += GOLD_WORTH;
      event(g, EV_GRAB_GOLD, who, g->b[who].carry, s->p);
    } else {
      g->b[who].carry++;
      event(g, EV_GRAB, who, g->b[who].carry, s->p);
    }
    if (s->kind == 1) live--;
    s->kind = 0;
  }
  if (g->spawn_t > 0) g->spawn_t--;
  bool frenzy = in_frenzy(g);
  int want = frenzy ? g->st->seeds * 8 / 5 : g->st->seeds;
  for (int i = 0; i < g->n_players; i++) live += (g->b[i].carry - (g->b[i].gold ? GOLD_WORTH : 0)) / 2;
  if (live < want && g->spawn_t == 0) {
    v3 p = fresh_spot(g);
    add_seed(g, 1, p, add(p, V(0, 0, 6)), touch ? 0 : 20);
    g->spawn_t = (int16_t)((g->st->flags & ST_SINGLE) ? 0 : frenzy ? SPAWN_EVERY_FRENZY : SPAWN_EVERY);
  }
}

static void nests_tick(Game *g) {
  for (int i = 0; i < g->n_players; i++) {
    Ball *b = &g->b[i];
    b->in_nest = b->respawn == 0 && at_home(g, i);
    if (!b->in_nest || !b->carry) {
      if (!b->in_nest) g->haul[i] = 0;
      b->bank_t = 0;
      continue;
    }
    if (++b->bank_t < BANK_TICKS) continue;
    b->bank_t = 0;
    int n = b->gold ? GOLD_WORTH : 1;
    event(g, b->gold ? EV_BANK_GOLD : EV_BANK, i, b->banked + n, b->p);
    if (b->gold) g->tot[i].golds++;
    b->gold = 0;
    b->carry -= (int16_t)n;
    score(g, i, n);
    g->haul[i] += (int16_t)n;
    if (g->haul[i] > g->tot[i].best_haul) g->tot[i].best_haul = g->haul[i];
  }
}

static void cat_tick(Game *g) {
  if (g->cat_t > 0) g->cat_t--;
  switch (g->cat_phase) {
    case CAT_REST:
      if (g->cat_t) return;
      // Goes for whoever carries the most.
      g->cat_target = (int16_t)(g->n_players == 2 && (g->b[1].carry > g->b[0].carry || (g->b[1].carry == g->b[0].carry && (rng_u32(&g->rng) & 1))));
      if (g->b[g->cat_target].respawn > 0) {
        g->cat_t = 30;
        return;
      }
      g->cat_phase = CAT_AIMING;
      g->cat_t = CAT_AIM;
      g->cat_p = g->b[g->cat_target].p;
      g->cat_p.x += rng_range(&g->rng, -4.0f, 4.0f);
      g->cat_p.y += rng_range(&g->rng, -4.0f, 4.0f);
      event(g, EV_CAT_AIM, g->cat_target, 0, g->cat_p);
      return;
    case CAT_AIMING: {
      const Ball *b = &g->b[g->cat_target];
      if (b->respawn == 0) {
        float dx = b->p.x - g->cat_p.x, dy = b->p.y - g->cat_p.y, l = len2d(dx, dy), step = CAT_AIM_SPEED * DT;
        float k = l > step ? step / l : 1.0f;
        g->cat_p.x += dx * k;
        g->cat_p.y += dy * k;
      }
      float t = top_at(g->w, g->cat_p.x, g->cat_p.y);
      g->cat_p.z = t > NO_TOP ? t : 0.0f;
      if (g->cat_t) return;
      g->cat_phase = CAT_LOCKED;
      g->cat_t = CAT_LOCK;
      event(g, EV_CAT_LOCK, g->cat_target, 0, g->cat_p);
      return;
    }
    default:
      if (g->cat_t) return;
      event(g, EV_CAT_SLAM, -1, 0, g->cat_p);
      for (int i = 0; i < g->n_players; i++) {
        Ball *b = &g->b[i];
        float dx = b->p.x - g->cat_p.x, dy = b->p.y - g->cat_p.y, l = len2d(dx, dy);
        if (b->respawn > 0 || l > CAT_R || at_home(g, i)) continue;
        if (l < 0.05f) dx = 1.0f, dy = 0.0f, l = 1.0f;
        g->tot[i].cat_hits++;
        event(g, EV_CAT_HIT, i, b->carry, b->p);
        spill(g, i, b->carry, dx, dy);
        b->v = V(dx / l * 7.0f, dy / l * 7.0f, 7.0f);
        b->on_ground = 0;
        b->stun = CAT_STUN;
      }
      g->cat_phase = CAT_REST;
      g->cat_t = (int16_t)(CAT_REST_MIN + rng_int(&g->rng, CAT_REST_MAX - CAT_REST_MIN));
  }
}

static void gold_tick(Game *g) {
  static const int16_t AT[3] = {30 * TICK_HZ, 60 * TICK_HZ, 90 * TICK_HZ};
  if (g->gold_state >= 3) return;
  int t = g->tick - AT[g->gold_state];
  if (t == -3 * TICK_HZ) event(g, EV_GOLD_SOON, -1, 0, g->w->def->gold);
  if (t < 0) return;
  g->gold_state++;
  for (int i = 0; i < MAX_SEEDS; i++)
    if (g->seed[i].kind == 2) return;  // the last one is still around
  if (g->b[0].gold || g->b[1].gold) return;
  v3 p = g->w->def->gold;
  add_seed(g, 2, p, add(p, V(0, 0, 8)), 30);
  event(g, EV_GOLD, -1, 0, p);
}

// ----------------------------------------------------------------------------------------------------------- whole matches
void game_init(Game *g, int stage, uint64_t seed) {
  memset(g, 0, sizeof *g);
  g->st = &STAGES[stage];
  g->w = &WORLDS[g->st->map];
  g->rng = rng_make(seed, 54);
  g->n_players = g->st->players;
  g->end_tick = g->st->seconds * TICK_HZ;
  g->winner = -1;
  for (int i = 0; i < 2; i++) place(g, i);
  if (g->n_players == 1) g->b[1].respawn = 32767, g->b[1].p = V(0, 0, -100);
  int n = g->st->seeds;
  for (int i = 0; i < n; i++) {
    v3 p = fresh_spot(g);
    add_seed(g, 1, p, p, 0);
  }
  g->cat_t = (int16_t)(CAT_REST_MIN + rng_int(&g->rng, CAT_REST_MAX - CAT_REST_MIN));
}

void game_tick(Game *g, uint32_t in0, uint32_t in1) {
  g->n_ev = 0;
  if (g->phase == G_DONE) return;
  g->tick++;
  ball_tick(g, 0, in0);
  if (g->n_players == 2) {
    ball_tick(g, 1, in1);
    ball_vs_ball(g);
  }
  if (g->st->flags & ST_CAT) cat_tick(g);
  if (g->st->flags & ST_GOLD) gold_tick(g);
  int before = g->b[0].banked + g->b[1].banked;
  nests_tick(g);
  seeds_tick(g);
  if ((g->st->flags & ST_FRENZY) && g->phase == G_PLAY && g->end_tick - g->tick == FRENZY_SECONDS * TICK_HZ) event(g, EV_FRENZY, -1, 0, V(0, 0, 0));

  bool scored = g->b[0].banked + g->b[1].banked > before, tied = g->b[0].banked == g->b[1].banked;
  bool target = g->st->target && (g->b[0].banked >= g->st->target || g->b[1].banked >= g->st->target);
  if (g->phase == G_PLAY && g->tick >= g->end_tick && g->n_players == 2 && tied && (g->st->flags & ST_OVERTIME)) {
    g->phase = G_OVERTIME;
    g->end_tick += OVERTIME_SECONDS * TICK_HZ;
    event(g, EV_OVERTIME, -1, 0, V(0, 0, 0));
  } else if (g->tick >= g->end_tick || target || (g->phase == G_OVERTIME && scored && !tied)) {
    g->phase = G_DONE;
    if (g->n_players == 2) g->winner = tied ? -1 : g->b[1].banked > g->b[0].banked;
    event(g, EV_END, g->winner, 0, V(0, 0, 0));
  }
}

static inline uint64_t mix(uint64_t h, uint32_t x) { return (h ^ x) * 0x100000001B3ull; }
static uint64_t mix_v(uint64_t h, v3 v) {
  uint32_t u[3];
  memcpy(u, &v, sizeof u);
  return mix(mix(mix(h, u[0]), u[1]), u[2]);
}
uint64_t game_hash(const Game *g) {
  uint64_t h = 0xCBF29CE484222325ull;
  h = mix(h, (uint32_t)g->tick);
  h = mix(mix(h, (uint32_t)g->rng.s), (uint32_t)(g->rng.s >> 32));
  for (int i = 0; i < g->n_players; i++) {
    const Ball *b = &g->b[i];
    h = mix_v(mix_v(h, b->p), b->v);
    h = mix(h, (uint32_t)(b->carry * 1000 + b->banked));
    h = mix(h, (uint32_t)(b->dash_cd * 1000 + b->stun));
  }
  for (int i = 0; i < MAX_SEEDS; i++)
    if (g->seed[i].kind) h = mix(mix_v(h, g->seed[i].p), (uint32_t)(i * 100000 + g->seed[i].wake * 4 + g->seed[i].kind));
  return mix_v(h, g->cat_p);
}
