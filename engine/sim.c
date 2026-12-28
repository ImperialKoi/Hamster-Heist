#include "sim.h"

#include <string.h>

#include "maps_data.h"

const float DIR_X[17] = {0, 1, 0.92387953f, 0.70710678f, 0.38268343f, 0, -0.38268343f, -0.70710678f, -0.92387953f,
                         -1, -0.92387953f, -0.70710678f, -0.38268343f, 0, 0.38268343f, 0.70710678f, 0.92387953f};
const float DIR_Y[17] = {0, 0, 0.38268343f, 0.70710678f, 0.92387953f, 1, 0.92387953f, 0.70710678f, 0.38268343f,
                         0, -0.38268343f, -0.70710678f, -0.92387953f, -1, -0.92387953f, -0.70710678f, -0.38268343f};

//                                                                                  need: seeds, berries, walnuts
const StageDef STAGES[STAGE_COUNT] = {
    {.name = "roll", .map = MAP_BOARD, .players = 1, .flags = ST_TOUCH | ST_SINGLE, .need = {8}, .lying = {1}, .clump = 1, .seconds = 30},
    {.name = "edges", .map = MAP_COASTERS, .players = 1, .flags = ST_TOUCH, .need = {10}, .lying = {3}, .clump = 1, .seconds = 45},
    {.name = "stash", .map = MAP_TRAY, .players = 1, .flags = 0, .need = {16}, .lying = {12}, .clump = 3, .seconds = 60},
    {.name = "climb", .map = MAP_SHELF, .players = 1, .flags = 0, .need = {0, 3}, .lying = {0, 2}, .clump = 1, .seconds = 60},
    {.name = "nutball", .map = MAP_NUTBALL, .players = 1, .flags = 0, .need = {0, 0, 3}, .lying = {0, 0, 1}, .clump = 1, .seconds = 60},
    {.name = "cat", .map = MAP_SILL, .players = 1, .flags = ST_CAT, .need = {10, 2}, .lying = {10, 2}, .clump = 2, .seconds = 75},
    {.name = "rival", .map = MAP_TIN, .players = 2, .flags = ST_RAID | ST_OVERTIME, .need = {20}, .lying = {8}, .clump = 4, .seconds = 90},
    {.name = "desk", .map = MAP_DESK, .players = 2, .flags = ST_CAT | ST_RAID | ST_OVERTIME, .need = {20, 5, 2}, .lying = {16, 3, 1}, .clump = 4, .seconds = 180},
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

static bool stands_at(const World *w, float x, float y, float z) {
  v3 p = V(x, y, z + BALL_R + 0.03f), n;
  for (int k = 0; k < w->def->n_solids; k++)
    if (solid_hit(&w->def->solids[k], p, BALL_R * 0.96f, &n) > 0.0f) return false;
  return true;
}

// Cost (1/8 units) of getting a ball from grid point a straight to b, 0 if it can't: roll, drop, hop up or jump a gap.
static int link_cost(const World *w, int ax, int ay, int bx, int by) {
  if (ax < 0 || ay < 0 || bx < 0 || by < 0 || ax >= w->gw || ay >= w->gh || bx >= w->gw || by >= w->gh) return 0;
  if (!w->stand[ay][ax] || !w->stand[by][bx]) return 0;
  float za = w->top[ay][ax], zb = w->top[by][bx], dx = (float)(bx - ax) * G, dy = (float)(by - ay) * G;
  float d = len2d(dx, dy), rise = zb - za;
  int cost = (int)(d * 8.0f + 0.5f);
  if (d < 0.75f && hm_abs(rise) <= 0.55f * d) return cost;
  bool boing = w->boing[ay][ax];
  if (rise > (boing ? 2.7f : 1.0f) || d > (boing ? 5.0f : 3.6f) || (d < 0.75f && rise > 0.0f)) return 0;
  // In the air: nothing on the way may stick out above the flight path, which starts and ends near the ground.
  int n = (int)(d / G);
  float hi = hm_max(za, zb) + (boing ? 0.5f : 0.15f);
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
      for (int m = 1; m <= (k < 8 ? 10 : 4); m++) {
        int ax = bx - JX[k] * m, ay = by - JY[k] * m;
        int cost = outward ? link_cost(w, bx, by, ax, ay) : link_cost(w, ax, ay, bx, by);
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
      if (w->stand[j][i] && d < best) best = d, *x = i, *y = j;
    }
}

static float SIN64[65];  // sine of 0..64 / 256 turns
static uint8_t EVERY[256];  // 0, 1, 2, ...

static void world_init(World *w, const MapDef *m) {
  memset(w, 0, sizeof *w);
  w->def = m;
  // Centred on the map, so that mirrored maps get mirrored tables.
  int hx = (int)((m->x1 - m->x0) * 0.5f / G + 0.99f) + 4, hy = (int)((m->y1 - m->y0) * 0.5f / G + 0.99f) + 4;
  w->gx = (m->x0 + m->x1) * 0.5f - (float)hx * G;
  w->gy = (m->y0 + m->y1) * 0.5f - (float)hy * G;
  w->gw = 2 * hx + 1;
  w->gh = 2 * hy + 1;
  if (w->gw > GW_MAX || w->gh > GH_MAX || m->n_solids > 256) __builtin_trap();
  for (int k = 0; k < m->n_solids; k++)
    if (m->solids[k].bounce > 0.0f) w->gum[w->n_gums++] = m->solids[k].c;

  for (int k = 0; k < m->n_solids; k++) {
    v3 lo, hi;
    solid_bounds(&m->solids[k], &lo, &hi);
    float e = NUT_R + 0.15f;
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
      for (int k = 0; k < m->n_solids; k++) {
        float u = solid_top(&m->solids[k], x, y);
        if (u > t) t = u, w->boing[j][i] = m->solids[k].bounce > 0.0f;
      }
      w->top[j][i] = t;
      w->stand[j][i] = t > NO_TOP && x >= m->x0 && x <= m->x1 && y >= m->y0 && y <= m->y1 && stands_at(w, x, y, t);
    }
  static uint16_t reach[GH_MAX][GW_MAX];
  for (int s = 0; s < 2; s++) {
    int x = 0, y = 0;
    nearest_stand(w, m->nest_r > 0 ? m->nest[s] : m->start[s], &x, &y);
    distance_field(w, x, y, false, w->home[s]);
    if (!s) distance_field(w, x, y, true, reach);
  }
  for (int k = 0; k < m->n_perches; k++) {
    int x = 0, y = 0;
    v3 p = V(m->perches[k][0], m->perches[k][1], 0);
    p.z = top_at(w, p.x, p.y);
    w->perch[k] = p;
    nearest_stand(w, p, &x, &y);
    distance_field(w, x, y, false, w->climb[k]);
  }
  for (int j = 1; j + 1 < w->gh; j++)
    for (int i = 1; i + 1 < w->gw; i++) {
      float t = w->top[j][i], x = w->gx + (float)i * G, y = w->gy + (float)j * G;
      if (!w->stand[j][i] || w->boing[j][i] || w->home[0][j][i] == FAR || w->home[1][j][i] == FAR || reach[j][i] == FAR) continue;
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
  if (!w->n_spots) w->spots[w->n_spots++] = (uint16_t)(grid_y(w, m->start[0].y) * GW_MAX + grid_x(w, m->start[0].x));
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
  for (int i = 0; i < 256; i++) EVERY[i] = (uint8_t)i;
  for (int i = 0; i <= 64; i++) {
    float c;
    hm_sincos((float)i * (1.0f / 256.0f), &SIN64[i], &c);
  }
  for (int i = 0; i < MAP_COUNT; i++)
    if (MAPS[i].n_solids && !WORLDS[i].def) world_init(&WORLDS[i], &MAPS[i]);
}

// --------------------------------------------------------------------------------------------------------------- helpers
static void event(Game *g, int type, int who, int n, v3 p) {
  if (g->n_ev < MAX_EVENTS) g->ev[g->n_ev++] = (Event){(int16_t)type, (int16_t)who, (int16_t)n, p};
}

int fullness(const Game *g, int i) {
  int sum = 0;
  for (int k = 0; k < KINDS; k++)
    if (g->st->need[k]) sum += 1000 * g->b[i].stored[k] / g->st->need[k];
  return sum;
}

bool needs(const Game *g, int i, int kind) {
  const Ball *b = &g->b[i];
  return b->stored[kind] + (kind == NUT ? 0 : b->cheeks[kind]) < g->st->need[kind];
}

static v3 grid_point(const World *w, int c) {
  int i = c % GW_MAX, j = c / GW_MAX;
  return V(w->gx + (float)i * G, w->gy + (float)j * G, w->top[j][i]);
}

static Item *add_item(Game *g, int kind, v3 at, v3 from, int wake) {
  for (int i = 0; i < MAX_ITEMS; i++)
    if (!g->item[i].kind) {
      g->item[i] = (Item){.p = at, .from = from, .kind = (int16_t)(kind + 1), .wake = (int16_t)wake};
      return &g->item[i];
    }
  return 0;  // no room: seeds are topped up again later, berries grow back
}

static v3 jitter(Game *g, v3 p) {
  p.x += rng_range(&g->rng, -0.18f, 0.18f);
  p.y += rng_range(&g->rng, -0.18f, 0.18f);
  return p;
}

// Where the next heap lands: a random spot well away from the last few heaps.
static v3 next_spot(Game *g) {
  v3 best = {0};
  float best_score = -1.0f;
  for (int t = 0; t < 4; t++) {
    v3 p = grid_point(g->w, g->w->spots[rng_int(&g->drops, g->w->n_spots)]);
    float score = 1e6f;
    for (int i = 0; i < 3 && i < g->n_drops; i++) {
      v3 d = sub(g->recent[i], p);
      score = hm_min(score, dot(d, d));
    }
    if (score > best_score) best_score = score, best = p;
  }
  g->recent[2] = g->recent[1];
  g->recent[1] = g->recent[0];
  g->recent[0] = best;
  return best;
}

static void drop_seeds(Game *g, int wake) {
  const World *w = g->w;
  int n = g->st->clump;
  if (g->n_players == 2 && (g->n_drops & 1)) {
    for (int k = 0; k < n; k++) g->heap[k].x = -g->heap[k].x;  // the same heap again on the other side
  } else {
    v3 at = next_spot(g);
    for (int k = 0; k < n; k++) {
      v3 p = at;
      if (k) {
        float s, c;
        hm_sincos(((float)k + rng_f(&g->drops) * 0.6f) / (float)(n - 1), &s, &c);
        p = grid_point(w, w->near_can[grid_y(w, at.y + s * 0.9f)][grid_x(w, at.x + c * 0.9f)]);
      }
      p.x += rng_range(&g->drops, -0.18f, 0.18f);
      p.y += rng_range(&g->drops, -0.18f, 0.18f);
      g->heap[k] = p;
    }
  }
  g->n_drops++;
  for (int k = 0; k < n; k++) add_item(g, SEED, g->heap[k], add(g->heap[k], V(0, 0, 9)), wake + (wake ? 5 * k : 0));
}

static void grow_berry(Game *g, int wake) {
  const World *w = g->w;
  int open[MAX_PERCHES], n = 0;
  for (int k = 0; k < w->def->n_perches; k++) {
    bool taken = k + 1 == g->last_perch;
    for (int i = 0; i < MAX_ITEMS; i++) taken |= g->item[i].kind && g->item[i].perch == k + 1;
    if (!taken) open[n++] = k;
  }
  if (!n) return;
  int k = open[rng_int(&g->drops, n)];
  Item *it = add_item(g, BERRY, w->perch[k], add(w->perch[k], V(0, 0, 9)), wake);
  if (it) it->perch = (int16_t)(k + 1);
}

// Direction (dx, dy) in turns, to the nearest of the 16 steering directions.
static float turns(float dx, float dy) {
  int k = 1;
  for (int d = 2; d <= 16; d++)
    if (DIR_X[d] * dx + DIR_Y[d] * dy > DIR_X[k] * dx + DIR_Y[k] * dy) k = d;
  return (float)(k - 1) / 16.0f;
}

// Knocks things of total weight >= n out of hamster i's cheeks, thrown roughly along (dx, dy).
static int spill(Game *g, int i, int n, float dx, float dy) {
  Ball *b = &g->b[i];
  int out = 0;
  if (n > weight(b)) n = weight(b);
  if (n <= 0) return 0;
  float base = turns(dx, dy);
  while (out < n) {
    int kind = b->cheeks[BERRY] && (!b->cheeks[SEED] || rng_int(&g->rng, 3) == 0) ? BERRY : SEED;
    float s, c, r = rng_range(&g->rng, SPILL_NEAR, SPILL_FAR);
    hm_sincos(base + rng_range(&g->rng, -0.22f, 0.22f), &s, &c);
    int gx = grid_x(g->w, b->p.x + c * r), gy = grid_y(g->w, b->p.y + s * r);
    add_item(g, kind, jitter(g, grid_point(g->w, g->w->near_can[gy][gx])), b->p, SPILL_FLIGHT);
    b->cheeks[kind]--;
    out += kind == BERRY ? BERRY_WEIGHT : 1;
  }
  g->tot[i].spilled += out;
  event(g, EV_SPILL, i, out, b->p);
  return out;
}

static bool in_zone(const Game *g, v3 p, int nest) {
  const MapDef *m = g->w->def;
  return m->nest_r > 0 && hm_abs(p.z - m->nest[nest].z) < 1.6f && len2d(p.x - m->nest[nest].x, p.y - m->nest[nest].y) < m->nest_r;
}

static void place(Game *g, int i) {
  Ball *b = &g->b[i];
  b->p = g->w->def->start[i];
  b->p.z += BALL_R + 0.02f;
  b->v = V(0, 0, 0);
  b->ground = V(0, 0, 1);
  b->on_ground = COYOTE;
  b->stun = b->dash_t = b->respawn = 0;
  b->face_x = i ? -1.0f : 1.0f;
  b->face_y = 0.0f;
  b->last_hit = 9999;
}

// ------------------------------------------------------------------------------------------------------------- collisions
typedef struct { bool floor; v3 normal; float floor_hit, wall_hit; bool boing; } Contact;

// Pushes a sphere out of the scenery and takes the speed into the surface away.
static Contact collide(const World *w, v3 *p, v3 *v, float radius, float bounce) {
  Contact c = {0};
  int cx = hm_floor(p->x - w->gx), cy = hm_floor(p->y - w->gy);
  const uint8_t *list = EVERY;  // off the grid, falling past the edge: only the outer walls are near, so just try them all
  int n = w->def->n_solids;
  if (cx >= 0 && cy >= 0 && cx < GW_MAX / 2 && cy < GH_MAX / 2) list = w->cell[cy][cx], n = w->cell_n[cy][cx];
  // Always resolve the deepest contact first. Two flush surfaces then act as one, without a bump at the seam.
  for (int it = 0; it < 4; it++) {
    float deepest = 0.0f, launch = 0.0f;
    v3 bn = {0};
    for (int k = 0; k < n; k++) {
      v3 nrm;
      const Solid *s = &w->def->solids[list[k]];
      float d = solid_hit(s, *p, radius, &nrm);
      if (d > deepest) deepest = d, bn = nrm, launch = s->bounce;
    }
    if (deepest <= 1e-5f) break;
    *p = add(*p, mul(bn, deepest));
    if (launch > 0.0f && bn.z > 0.1f) {  // a gumdrop: up you go, keeping your sideways speed
      v->x *= BOING_KEEP;
      v->y *= BOING_KEEP;
      v->z = launch;
      c.boing = true;
      return c;
    }
    float vn = dot(*v, bn);
    bool floor = bn.z > 0.55f;
    if (vn < 0.0f) {
      float e = floor ? (vn < -6.0f ? 0.25f : 0.0f) : bounce;
      *v = sub(*v, mul(bn, vn * (1.0f + e)));
      if (floor) c.floor_hit = hm_max(c.floor_hit, -vn);
      else c.wall_hit = hm_max(c.wall_hit, -vn);
    }
    if (floor) c.floor = true, c.normal = bn;
  }
  return c;
}

// Bounces two spheres off each other. Returns the closing speed (0 = no contact) and the direction from a to b.
static float sphere_hit(v3 *pa, v3 *va, float ra, float ma, v3 *pb, v3 *vb, float rb, float mb, float bounce, v3 *n) {
  v3 d = sub(*pb, *pa);
  float d2 = dot(d, d), r = ra + rb;
  if (d2 >= r * r || d2 < 1e-8f) return 0.0f;
  float l = hm_sqrt(d2), inv = 1.0f / (ma + mb), pen = r - l;
  *n = mul(d, 1.0f / l);
  *pa = sub(*pa, mul(*n, pen * mb * inv));
  *pb = add(*pb, mul(*n, pen * ma * inv));
  float closing = dot(sub(*va, *vb), *n);
  if (closing <= 0.0f) return 1e-6f;
  float j = (1.0f + (closing > 1.5f ? bounce : 0.0f)) * closing * ma * mb * inv;
  *va = sub(*va, mul(*n, j / ma));
  *vb = add(*vb, mul(*n, j / mb));
  return closing;
}

// --------------------------------------------------------------------------------------------------------------- hamsters
static void fall(Game *g, int i) {
  Ball *b = &g->b[i];
  g->tot[i].falls++;
  if (g->n_players == 2 && b->last_hit < 3 * TICK_HZ) g->tot[!i].knockoffs++;
  event(g, EV_FALL, i, weight(b), b->p);
  g->tot[i].spilled += weight(b);
  for (; b->cheeks[SEED] > 0; b->cheeks[SEED]--)  // back on the desk
    add_item(g, SEED, jitter(g, grid_point(g->w, g->w->spots[rng_int(&g->rng, g->w->n_spots)])), b->p, SPILL_FLIGHT * 2);
  if (b->cheeks[BERRY]) b->cheeks[BERRY] = 0, g->berry_t = 60;                                               // these regrow
  b->respawn = RESPAWN;
}

// Unit vector of an angle in 1/256 turns. Mirrored angles give exactly mirrored vectors.
static v3 heading(uint32_t a) {
  uint32_t r = a & 63;
  float s = SIN64[r], c = SIN64[64 - r];
  switch (a >> 6 & 3) {
    case 0: return V(c, s, 0);
    case 1: return V(-s, c, 0);
    case 2: return V(-c, -s, 0);
    default: return V(s, -c, 0);
  }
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
  if (b->dash_cd > 0) b->dash_cd--;
  if (b->last_hit < 9999) b->last_hit++;
  if (b->stun > 0) b->stun--, in = 0;

  float accel = ROLL_ACCEL * (1.0f - SLOW_PER_WEIGHT * (float)weight(b)), top = accel / ROLL_DRAG;
  v3 dir = {0};
  if (in & IN_MOVE) {
    dir = heading(in & IN_ANGLE);
    if (!dashing(b)) b->face_x = dir.x, b->face_y = dir.y;
  }
  if ((in & IN_DASH) && !b->dash_cd) {
    b->dash_t = DASH_REV + DASH_GO + DASH_SKID + 1;
    b->dash_cd = DASH_COOLDOWN;
    event(g, EV_REV, i, 0, b->p);
  }
  if (b->dash_t > 0 && --b->dash_t == DASH_GO + DASH_SKID) {
    float speed = DASH_SPEED * (1.0f - 0.5f * SLOW_PER_WEIGHT * (float)weight(b));
    b->v.x = b->face_x * speed;
    b->v.y = b->face_y * speed;
    b->v.z = hm_max(b->v.z, 0.0f);
    g->tot[i].dashes++;
    event(g, EV_DASH, i, 0, b->p);
  }
  if (b->dash_t > DASH_SKID) dir = V(0, 0, 0);  // no steering while revving up or shooting off

  if (dashing(b)) {
    // straight on
  } else if (b->on_ground == COYOTE) {
    dir = sub(dir, mul(b->ground, dot(dir, b->ground)));
    b->v = add(b->v, mul(dir, accel * DT));
    b->v = sub(b->v, mul(b->v, ROLL_DRAG * DT));
  } else {
    float before = len2d(b->v.x, b->v.y), most = before > top ? top + (before - top) * (1.0f - ROLL_DRAG * DT) : top;
    if (dir.x != 0.0f || dir.y != 0.0f) {
      b->v.x += (dir.x * accel - b->v.x * ROLL_DRAG) * AIR_CONTROL * DT;
      b->v.y += (dir.y * accel - b->v.y * ROLL_DRAG) * AIR_CONTROL * DT;
    }
    float now = len2d(b->v.x, b->v.y);
    if (now > most) b->v.x *= most / now, b->v.y *= most / now;
  }
  if (b->dash_t > 0 && b->dash_t <= DASH_SKID) {
    float now = len2d(b->v.x, b->v.y), want = top * DASH_EXIT;
    if (now > want) {
      float k = (want + (now - want) * 0.75f) / now;
      b->v.x *= k;
      b->v.y *= k;
    }
  }
  b->v.z -= GRAVITY * DT;

  if ((in & IN_JUMP) && b->on_ground > 0 && !b->jump_lock) {
    b->v.z = hm_max(b->v.z, 0.0f) + JUMP_V;
    b->on_ground = 0;
    b->jump_lock = JUMP_LOCK;
    g->tot[i].jumps++;
    event(g, EV_JUMP, i, 0, b->p);
  }
  b->p = add(b->p, mul(b->v, DT));

  Contact c = collide(g->w, &b->p, &b->v, BALL_R, WALL_BOUNCE);
  if (c.boing) {
    b->on_ground = 0;
    b->jump_lock = JUMP_LOCK;
    event(g, EV_BOING, i, 0, b->p);
  } else if (c.floor) {
    if (b->on_ground == 0 && c.floor_hit > 2.0f) event(g, EV_LAND, i, (int)(c.floor_hit * 10.0f), b->p);
    b->on_ground = COYOTE;
    b->ground = c.normal;
  } else if (b->on_ground > 0) {
    b->on_ground--;
  }
  if (c.wall_hit > 2.0f) event(g, EV_WALL, i, (int)(c.wall_hit * 10.0f), b->p);
  if (c.wall_hit > 5.0f && dashing(b)) b->dash_t = 0;
  if (b->p.z < g->w->def->kill_z) fall(g, i);
}

// Hamster i takes a hit along (dx, dy), from the rival's dash or from a walnut the rival kicked: it drops half.
static void rammed(Game *g, int i, float dx, float dy) {
  Ball *b = &g->b[i];
  b->v = V(b->v.x * 0.3f + dx * HIT_KNOCK, b->v.y * 0.3f + dy * HIT_KNOCK, hm_max(b->v.z, 0.0f) + HIT_LIFT);
  b->on_ground = b->dash_t = b->last_hit = 0;
  b->stun = HIT_STUN;
  g->tot[!i].rams++;
  g->tot[i].rammed++;
  event(g, EV_RAM, !i, weight(b), b->p);
  if (!in_zone(g, b->p, i)) g->tot[!i].stolen += spill(g, i, (weight(b) + 1) / 2, dx, dy);
}

static void ball_vs_ball(Game *g) {
  Ball *a = &g->b[0], *b = &g->b[1];
  if (a->respawn > 0 || b->respawn > 0) return;
  v3 n;
  float closing = sphere_hit(&a->p, &a->v, BALL_R, 1.0f, &b->p, &b->v, BALL_R, 1.0f, BALL_BOUNCE, &n);
  if (closing < 1.0f) return;
  bool da = dashing(a) && a->face_x * n.x + a->face_y * n.y > 0.3f, db = dashing(b) && b->face_x * n.x + b->face_y * n.y < -0.3f;
  v3 mid = mul(add(a->p, b->p), 0.5f);
  if (da && db) {
    a->dash_t = b->dash_t = 0;
    event(g, EV_CLASH, -1, (int)(closing * 10.0f), mid);
  } else if (da) {
    rammed(g, 1, n.x, n.y);
    a->v = V(-n.x * HIT_RECOIL, -n.y * HIT_RECOIL, a->v.z);
    a->dash_t = 0;
  } else if (db) {
    rammed(g, 0, -n.x, -n.y);
    b->v = V(n.x * HIT_RECOIL, n.y * HIT_RECOIL, b->v.z);
    b->dash_t = 0;
  } else {
    event(g, EV_BUMP, -1, (int)(closing * 10.0f), mid);
  }
}

// ----------------------------------------------------------------------------------------------------------------- walnut
static void done_check(Game *g, int i, int kind) {
  if (g->b[i].stored[kind] == g->st->need[kind]) event(g, EV_PART_DONE, i, kind, g->b[i].p);
}

static void store(Game *g, int i, int kind, v3 p) {
  g->b[i].stored[kind]++;
  g->tot[i].stored[kind]++;
  event(g, EV_STORE, i, kind, p);
  done_check(g, i, kind);
}

static void nut_tick(Game *g) {
  Nut *n = &g->nut;
  const World *w = g->w;
  if (!n->live) {
    if (!needs(g, 0, NUT) && !(g->n_players == 2 && needs(g, 1, NUT))) return;
    if (n->back > 0 && --n->back > 0) return;
    *n = (Nut){.p = add(w->def->nut, V(0, rng_range(&g->rng, -1.0f, 1.0f) * w->def->nut_spread, NUT_R + 3.0f)), .live = 1, .last = -1};
    event(g, EV_NUT_NEW, -1, 0, w->def->nut);
  }
  if (n->on_ground) n->v = sub(n->v, mul(n->v, NUT_DRAG * DT));
  n->v.z -= GRAVITY * DT;
  n->p = add(n->p, mul(n->v, DT));
  // Both hamsters push against the same walnut state and their effects are added up, so neither side goes first.
  v3 p0 = n->p, v0 = n->v, dp = {0}, dv = {0};
  float hardest = 0.0f;
  int touched = -1;
  for (int i = 0; i < g->n_players; i++) {
    Ball *b = &g->b[i];
    if (b->respawn > 0) continue;
    v3 d, p = p0, v = v0;
    float closing = sphere_hit(&b->p, &b->v, BALL_R, 1.0f, &p, &v, NUT_R, NUT_MASS, 0.3f, &d);
    if (closing == 0.0f) continue;
    // Grip between ball and shell: the nut tends to go where the hamster is going, not just away from it.
    v3 slip = sub(sub(v, b->v), mul(d, dot(sub(v, b->v), d)));
    v = sub(v, mul(slip, 0.08f));
    float in = -dot(v0, d);
    if (n->last == !i && in > NUT_BEAN) rammed(g, i, -d.x, -d.y);
    if (dashing(b) && closing > 3.0f) {
      v.x += d.x * NUT_KICK;
      v.y += d.y * NUT_KICK;
      v.z += 1.5f;
      b->dash_t = 0;
    }
    if (closing > hardest || (closing == hardest && (g->tick & 1))) hardest = closing, touched = i;
    if (closing > 1.5f) g->tot[i].nut_hits++, event(g, EV_NUT_HIT, i, (int)(closing * 10.0f), p);
    dp = add(dp, sub(p, p0));
    dv = add(dv, sub(v, v0));
  }
  n->p = add(p0, dp);
  n->v = add(v0, dv);
  if (touched >= 0) n->last = (int16_t)touched;
  Contact c = collide(w, &n->p, &n->v, NUT_R, NUT_BOUNCE);
  n->on_ground = c.floor;
  if (n->p.z < w->def->kill_z) {
    event(g, EV_NUT_FALL, n->last, 0, n->p);
    n->live = 0;
    n->back = NUT_BACK / 2;
    return;
  }
  for (int i = 0; i < g->n_players; i++) {
    if (!in_zone(g, n->p, i)) continue;
    n->live = 0;
    n->back = NUT_BACK;
    if (needs(g, i, NUT)) {
      event(g, EV_NUT_HOME, i, 0, n->p);
      store(g, i, NUT, n->p);
    } else {
      event(g, EV_NUT_FALL, n->last, 1, n->p);  // this pantry has one already: no hiding the nut here
    }
    return;
  }
}

// ----------------------------------------------------------------------------------------------------- items, nests, cat
static void items_tick(Game *g) {
  const uint8_t *lying = g->st->lying;
  bool touch = g->st->flags & ST_TOUCH;
  int seeds = 0, growing = 0;
  for (int k = 0; k < MAX_ITEMS; k++) {
    Item *s = &g->item[k];
    if (!s->kind) continue;
    int kind = s->kind - 1;
    seeds += kind == SEED;
    growing += s->perch > 0;
    if (s->wake > 0) {
      s->wake--;
      continue;
    }
    // The closer hamster gets it; which one is checked first alternates, so nobody has an edge on a tie.
    int who = -1;
    float best = GRAB_R * GRAB_R;
    for (int q = 0; q < g->n_players; q++) {
      int i = g->n_players == 2 && (g->tick & 1) ? !q : q;
      const Ball *b = &g->b[i];
      if (b->respawn > 0 || b->stun > 0 || !needs(g, i, kind)) continue;
      if (!touch && weight(b) + (kind == BERRY ? BERRY_WEIGHT : 1) > CHEEKS) continue;
      float dx = b->p.x - s->p.x, dy = b->p.y - s->p.y, dz = b->p.z - BALL_R - s->p.z, d2 = dx * dx + dy * dy;
      if (d2 < best && hm_abs(dz) < 0.6f) best = d2, who = i;
    }
    if (who < 0) continue;
    seeds -= kind == SEED;
    if (s->perch) growing--, g->last_perch = s->perch, g->berry_t = BERRY_BACK;
    s->kind = s->perch = 0;
    g->tot[who].grabbed[kind]++;
    event(g, EV_GRAB, who, kind, s->p);
    if (touch) store(g, who, kind, s->p);
    else g->b[who].cheeks[kind]++;
  }
  if (g->seed_t > 0) g->seed_t--;
  if (seeds + g->st->clump <= lying[SEED] && !g->seed_t) {
    drop_seeds(g, touch ? 0 : SEED_FALL);
    g->seed_t = touch ? 0 : SEED_BACK;
  }
  if (g->berry_t > 0) g->berry_t--;
  if (growing < lying[BERRY] && !g->berry_t) grow_berry(g, 30);
}

static void nests_tick(Game *g) {
  if (g->w->def->nest_r <= 0) return;
  if (g->st->flags & ST_RAID) {
    int lead = fullness(g, 0) - fullness(g, 1);
    for (int i = 0; i < 2; i++) {
      Ball *b = &g->b[i];
      int mine = i ? -lead : lead, open = b->open ? mine > 0 : mine >= RAID_LEAD;
      if (open != b->open) b->open = (int16_t)open, event(g, EV_OPEN, i, open, g->w->def->nest[i]);
    }
  }
  for (int i = 0; i < g->n_players; i++) {
    Ball *b = &g->b[i], *r = &g->b[!i];
    b->in_nest = b->respawn > 0 ? 0 : in_zone(g, b->p, i) ? 1 : g->n_players == 2 && in_zone(g, b->p, !i) ? 2 : 0;
    if (b->in_nest == 1 && weight(b)) {
      if (++b->store_t >= STORE_TICKS) {
        int kind = b->cheeks[BERRY] ? BERRY : SEED;
        b->store_t = 0;
        b->cheeks[kind]--;
        g->haul[i] += kind == BERRY ? BERRY_WEIGHT : 1;
        if (g->haul[i] > g->tot[i].best_haul) g->tot[i].best_haul = g->haul[i];
        store(g, i, kind, b->p);
      }
    } else {
      b->store_t = 0;
      if (b->in_nest != 1) g->haul[i] = 0;
    }
    // The rival is well ahead? Help yourself.
    if (b->in_nest == 2 && r->open && b->stun == 0) {
      int room = CHEEKS - weight(b), kind = -1;
      if (needs(g, i, BERRY) && r->stored[BERRY] && room >= BERRY_WEIGHT) kind = BERRY;
      else if (needs(g, i, SEED) && r->stored[SEED] && room >= 1) kind = SEED;
      if (kind < 0) b->raid_t = 0;
      else if (++b->raid_t >= RAID_TICKS * (kind == BERRY ? BERRY_WEIGHT : 1)) {
        b->raid_t = 0;
        r->stored[kind]--;
        b->cheeks[kind]++;
        g->tot[i].raided += kind == BERRY ? BERRY_WEIGHT : 1;
        event(g, EV_RAID, i, kind, b->p);
      }
    } else {
      b->raid_t = 0;
    }
  }
}

static int cat_rest(Game *g) {
  float t = hm_min((float)g->tick / (float)(g->st->seconds * TICK_HZ), 1.0f);
  float rest = CAT_REST_START + (CAT_REST_END - CAT_REST_START) * t;
  return (int)(rest * rng_range(&g->rng, 0.8f, 1.2f));
}

static void cat_tick(Game *g) {
  if (g->cat_t > 0) g->cat_t--;
  switch (g->cat_phase) {
    case CAT_REST: {
      if (g->cat_t) return;
      // Goes for whoever carries the most. Hamsters at home are safe.
      int best = -1, most = -1;
      for (int q = 0; q < g->n_players; q++) {
        int i = g->n_players == 2 && (g->tick & 1) ? !q : q;
        const Ball *b = &g->b[i];
        if (b->respawn == 0 && !in_zone(g, b->p, i) && weight(b) > most) most = weight(b), best = i;
      }
      if (best < 0) {
        g->cat_t = 20;
        return;
      }
      g->cat_target = (int16_t)best;
      g->cat_phase = CAT_AIMING;
      g->cat_t = CAT_AIM;
      g->cat_p = g->b[best].p;
      event(g, EV_CAT_AIM, best, 0, g->cat_p);
      return;
    }
    case CAT_AIMING: {
      const Ball *b = &g->b[g->cat_target];
      const MapDef *m = g->w->def;
      if (b->respawn == 0) g->cat_p = b->p;
      if (g->cat_t) return;
      // Strike where it will be if it just keeps rolling.
      if (b->respawn == 0) {
        g->cat_p.x = hm_clamp(b->p.x + b->v.x * (CAT_LOCK * DT), m->x0, m->x1);
        g->cat_p.y = hm_clamp(b->p.y + b->v.y * (CAT_LOCK * DT), m->y0, m->y1);
      }
      float t = top_at(g->w, g->cat_p.x, g->cat_p.y);
      g->cat_p.z = t > NO_TOP ? t : 0.0f;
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
        if (b->respawn > 0 || l > CAT_R || in_zone(g, b->p, i)) continue;
        if (l < 0.05f) dx = 1.0f, dy = 0.0f, l = 1.0f;
        g->tot[i].cat_hits++;
        event(g, EV_CAT_HIT, i, weight(b), b->p);
        spill(g, i, weight(b), dx, dy);
        b->v = V(dx / l * 7.0f, dy / l * 7.0f, 7.0f);
        b->on_ground = 0;
        b->stun = CAT_STUN;
        b->dash_t = 0;
      }
      if (g->nut.live) {
        Nut *n = &g->nut;
        float dx = n->p.x - g->cat_p.x, dy = n->p.y - g->cat_p.y, l = len2d(dx, dy);
        if (l < CAT_R + 0.3f && l > 0.05f) n->v = V(dx / l * 9.0f, dy / l * 9.0f, 5.0f), n->on_ground = 0;
      }
      g->cat_phase = CAT_REST;
      g->cat_t = (int16_t)cat_rest(g);
  }
}

// ----------------------------------------------------------------------------------------------------------- whole matches
void game_init(Game *g, int stage, uint64_t seed) {
  memset(g, 0, sizeof *g);
  g->st = &STAGES[stage];
  g->w = &WORLDS[g->st->map];
  g->rng = rng_make(seed, 54);
  g->drops = rng_make(seed, 55);
  g->n_players = g->st->players;
  g->end_tick = g->st->seconds * TICK_HZ;
  g->winner = -1;
  for (int i = 0; i < 2; i++) place(g, i);
  if (g->n_players == 1) g->b[1].respawn = 32767, g->b[1].p = V(0, 0, -100);
  for (int i = 0; i < g->st->lying[SEED]; i += g->st->clump) drop_seeds(g, 0);
  for (int i = 0; i < g->st->lying[BERRY]; i++) grow_berry(g, 0);
  if (g->st->lying[NUT]) g->nut = (Nut){.p = add(g->w->def->nut, V(0, rng_range(&g->rng, -1.0f, 1.0f) * g->w->def->nut_spread, NUT_R + 0.02f)), .live = 1, .last = -1};
  g->cat_t = CAT_FIRST;
}

static bool finished(const Game *g, int i) {
  for (int k = 0; k < KINDS; k++)
    if (g->b[i].stored[k] < g->st->need[k]) return false;
  return true;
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
  if (g->st->lying[NUT]) nut_tick(g);
  if (g->st->flags & ST_CAT) cat_tick(g);
  nests_tick(g);
  items_tick(g);

  bool two = g->n_players == 2, full0 = finished(g, 0), full1 = two && finished(g, 1);
  int f0 = fullness(g, 0), f1 = two ? fullness(g, 1) : 0;
  if (full0 || full1) {
    g->winner = full0 && full1 ? -1 : full1;
    g->phase = G_DONE;
    event(g, EV_FULL, g->winner, 0, V(0, 0, 0));
  } else if (g->phase == G_OVERTIME ? f0 != f1 || g->tick >= g->end_tick : g->tick >= g->end_tick) {
    if (g->phase == G_PLAY && two && f0 == f1 && (g->st->flags & ST_OVERTIME)) {
      g->phase = G_OVERTIME;
      g->end_tick += OVERTIME_SECONDS * TICK_HZ;
      event(g, EV_OVERTIME, -1, 0, V(0, 0, 0));
      return;
    }
    g->winner = !two || f0 == f1 ? -1 : f1 > f0;
    g->phase = G_DONE;
  } else {
    return;
  }
  event(g, EV_END, g->winner, 0, V(0, 0, 0));
}

static inline uint64_t mix(uint64_t h, uint32_t x) { return (h ^ x) * 0x100000001B3ull; }
static uint64_t mix_v(uint64_t h, v3 v) {
  uint32_t u[3];
  memcpy(u, &v, sizeof u);
  return mix(mix(mix(h, u[0]), u[1]), u[2]);
}
uint64_t game_hash(const Game *g) {
  uint64_t h = 0xCBF29CE484222325ull;
  h = mix(mix(mix(h, (uint32_t)g->tick), (uint32_t)g->rng.s), (uint32_t)(g->drops.s >> 32));
  for (int i = 0; i < g->n_players; i++) {
    const Ball *b = &g->b[i];
    h = mix_v(mix_v(h, b->p), b->v);
    h = mix(h, (uint32_t)(b->cheeks[0] + 100 * b->cheeks[1] + 1000 * b->stored[0] + 100000 * b->stored[1] + 1000000 * b->stored[2]));
    h = mix(h, (uint32_t)(b->dash_cd * 1000 + b->stun + 100000 * b->open));
  }
  for (int i = 0; i < MAX_ITEMS; i++)
    if (g->item[i].kind) h = mix(mix_v(h, g->item[i].p), (uint32_t)(i * 100000 + g->item[i].wake * 4 + g->item[i].kind));
  return mix_v(mix_v(mix_v(h, g->nut.p), g->nut.v), g->cat_p);
}
