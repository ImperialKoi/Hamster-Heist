#include "obs.h"

#include <string.h>

int OBS_N;
static const char *NAME[OBS_MAX];

static Seen look(const Game *g, int me) {
  const Ball *r = &g->b[!me];
  return (Seen){.p = r->p, .v = r->v, .face_x = r->face_x, .face_y = r->face_y, .on_ground = r->on_ground, .stun = r->stun, .respawn = r->respawn,
                .dash_t = r->dash_t, .dash_cd = r->dash_cd, .cheeks = {r->cheeks[0], r->cheeks[1]}, .in_nest = r->in_nest,
                .cat_phase = g->cat_phase, .cat_t = g->cat_t, .cat_target = g->cat_target, .cat_p = g->cat_p};
}

void eyes_reset(Eyes *e, const Game *g, int me) {
  memset(e, 0, sizeof *e);
  for (int i = 0; i <= LAG; i++) e->past[i] = look(g, me);
}

void eyes_look(Eyes *e, const Game *g, int me) {
  for (int i = LAG; i > 0; i--) e->past[i] = e->past[i - 1];
  e->past[0] = look(g, me);
}

// ---------------------------------------------------------------------------------------------------------------- writer
typedef struct {
  float *o, *start;
  float sx;                   // -1 for the mirrored side
  v3 p;                       // our own position
  bool naming;
} W;
static void put(W *w, const char *name, float x) {
  if (w->naming) NAME[w->o - w->start] = name;
  *w->o++ = hm_clamp(x, -2.0f, 2.0f);
}
// Direction (longer when farther, up to 1) and closeness (1 = here) from one place to another.
static void rel(W *w, const char *name, v3 from, v3 to) {
  float dx = (to.x - from.x) * w->sx, dy = to.y - from.y, d = len2d(dx, dy), k = 1.0f / (d + 2.0f);
  put(w, name, dx * k);
  put(w, name, dy * k);
  put(w, name, 1.0f / (1.0f + 0.4f * d));
}
static void zeros(W *w, const char *name, int n) {
  while (n--) put(w, name, 0.0f);
}

// The shortest way along a distance field: direction, how far it still is, and how directly this direction leads there.
static void path(W *w, const char *name, const World *m, const uint16_t f[GH_MAX][GW_MAX]) {
  static const int8_t X[16] = {3, 3, 2, 1, 0, -1, -2, -3, -3, -3, -2, -1, 0, 1, 2, 3}, Y[16] = {0, 1, 2, 3, 3, 3, 2, 1, 0, -1, -2, -3, -3, -3, -2, -1};
  static const float L[16] = {3, 3.1623f, 2.8284f, 3.1623f, 3, 3.1623f, 2.8284f, 3.1623f, 3, 3.1623f, 2.8284f, 3.1623f, 3, 3.1623f, 2.8284f, 3.1623f};
  int x = grid_x(m, w->p.x), y = grid_y(m, w->p.y), here = f[y][x], best = FAR, k = -1, flip = w->sx < 0 ? -1 : 1;
  for (int i = 0; i < 16; i++) {
    int a = x + X[i] * flip, b = y + Y[i];
    if (a < 0 || b < 0 || a >= m->gw || b >= m->gh || f[b][a] >= best) continue;
    best = f[b][a], k = i;
  }
  if (here == FAR) here = best == FAR ? FAR : best + 12;
  if (here == FAR || k < 0) {
    zeros(w, name, 2);
    put(w, name, 1.0f);
    put(w, name, 0.0f);
    return;
  }
  bool there = here <= best;
  put(w, name, there ? 0.0f : (float)X[k] / L[k]);
  put(w, name, there ? 0.0f : (float)Y[k] / L[k]);
  put(w, name, (float)here * (1.0f / 8.0f / 32.0f));
  put(w, name, (float)(here - best) * (1.0f / 8.0f / 1.5f));
}

static float height(const World *m, float x, float y, float z) {  // of the ground there, relative to the ball's lowest point
  return hm_clamp((top_at(m, x, y) - z) * (1.0f / 1.5f), -1.0f, 1.0f);
}

#define NEAR_SEEDS 5
#define NEAR_BERRIES 3
typedef struct { float d; int i; } Near;
static int nearest(const Game *g, v3 p, int kind, Near *n, int max) {
  int count = 0;
  for (int i = 0; i < MAX_ITEMS; i++) {
    const Item *s = &g->item[i];
    if (s->kind != kind + 1) continue;
    float dx = s->p.x - p.x, dy = s->p.y - p.y, dz = s->p.z - p.z, d = dx * dx + dy * dy + 4.0f * dz * dz;
    if (count == max && n[max - 1].d <= d) continue;
    int k = count < max ? count++ : max - 1;
    for (; k > 0 && n[k - 1].d > d; k--) n[k] = n[k - 1];
    n[k] = (Near){d, i};
  }
  return count;
}

static void write_obs(W *w, const Game *g, int me, const Eyes *e) {
  const World *m = g->w;
  const StageDef *st = g->st;
  const Ball *b = &g->b[me], *r = &g->b[!me];
  const Seen *s = &e->past[LAG];
  float sx = w->sx;
  v3 p = w->p = b->p;
  float feet = p.z - BALL_R;
  bool nests = m->def->nest_r > 0, two = g->n_players == 2;

  // Myself, right now
  put(w, "x", p.x * sx * (1.0f / 17.0f));
  put(w, "y", p.y * (1.0f / 11.0f));
  put(w, "z", feet * (1.0f / 3.0f));
  put(w, "vx", b->v.x * sx * (1.0f / 9.0f));
  put(w, "vy", b->v.y * (1.0f / 9.0f));
  put(w, "vz", b->v.z * (1.0f / 10.0f));
  put(w, "on ground", (float)b->on_ground * (1.0f / COYOTE));
  put(w, "slope x", b->ground.x * sx * 2.0f);
  put(w, "slope y", b->ground.y * 2.0f);
  put(w, "dash ready", b->dash_cd == 0);
  put(w, "dash cooldown", (float)b->dash_cd * (1.0f / DASH_COOLDOWN));
  put(w, "revving", revving(b) ? (float)(DASH_REV + DASH_GO + DASH_SKID + 1 - b->dash_t) * (1.0f / DASH_REV) : 0.0f);
  put(w, "dashing", dashing(b));
  put(w, "face x", b->face_x * sx);
  put(w, "face y", b->face_y);
  put(w, "stun", (float)b->stun * (1.0f / CAT_STUN));
  put(w, "respawn", (float)b->respawn * (1.0f / RESPAWN));
  put(w, "weight", (float)weight(b) * (1.0f / CHEEKS));
  put(w, "berries in cheeks", (float)b->cheeks[BERRY] * 0.5f);
  put(w, "room for berry", weight(b) + BERRY_WEIGHT <= CHEEKS);
  put(w, "full", weight(b) == CHEEKS);
  int d = e->act[0];
  put(w, "next act x", DIR_X[d]);
  put(w, "next act y", DIR_Y[d]);
  put(w, "next act jump", e->act[1]);
  put(w, "next act dash", e->act[2]);

  // The list, the clock, the rules of this stage
  for (int k = 0; k < KINDS; k++) {
    int need = st->need[k];
    put(w, "still missing", need ? (float)(need - b->stored[k]) / (float)need : 0.0f);
    put(w, "want more", needs(g, me, k));
    put(w, "rival missing", two && need ? (float)(need - r->stored[k]) / (float)need : 0.0f);
  }
  put(w, "lead", two ? (float)(fullness(g, me) - fullness(g, !me)) * (1.0f / 1000.0f) : 0.0f);
  put(w, "my nest open", b->open);
  put(w, "rival nest open", r->open);
  float left = (float)(g->end_tick - g->tick) * DT;
  put(w, "time left", left * (1.0f / 90.0f));
  put(w, "last seconds", hm_clamp(1.0f - left * 0.1f, 0.0f, 1.0f));
  put(w, "overtime", g->phase == G_OVERTIME);
  put(w, "touch rules", (st->flags & ST_TOUCH) != 0);

  // Home
  if (nests) {
    rel(w, "home", p, m->def->nest[me]);
    path(w, "way home", m, m->home[me]);
    put(w, "at home", b->in_nest == 1);
  } else {
    zeros(w, "home", 8);
  }

  // The ground around me: 16 directions near and far, and where I am rolling to
  for (int k = 1; k <= 16; k++) {
    put(w, "ground near", height(m, p.x + DIR_X[k] * 0.9f * sx, p.y + DIR_Y[k] * 0.9f, feet));
    put(w, "ground far", height(m, p.x + DIR_X[k] * 2.4f * sx, p.y + DIR_Y[k] * 2.4f, feet));
  }
  put(w, "ground below", height(m, p.x, p.y, feet));
  for (int k = 1; k <= 3; k++) put(w, "ground ahead", height(m, p.x + b->v.x * 0.22f * (float)k, p.y + b->v.y * 0.22f * (float)k, feet));
  float gum = 1e9f;
  int gi = -1;
  for (int k = 0; k < m->n_gums; k++) {
    float dx = m->gum[k].x - p.x, dy = m->gum[k].y - p.y, l = dx * dx + dy * dy;
    if (l < gum) gum = l, gi = k;
  }
  if (gi >= 0) rel(w, "gumdrop", p, m->gum[gi]);
  else zeros(w, "gumdrop", 3);

  // Seeds: the nearest ones, and how many there are in each direction
  Near n[NEAR_SEEDS];
  int count = nearest(g, V(p.x + b->v.x * 0.2f, p.y + b->v.y * 0.2f, feet), SEED, n, NEAR_SEEDS);
  for (int k = 0; k < NEAR_SEEDS; k++) {
    if (k >= count) {
      zeros(w, "seed", 6);
      continue;
    }
    const Item *it = &g->item[n[k].i];
    float heap = 0;
    for (int i = 0; i < MAX_ITEMS; i++)
      if (g->item[i].kind == SEED + 1 && hm_abs(g->item[i].p.x - it->p.x) < 1.8f && hm_abs(g->item[i].p.y - it->p.y) < 1.8f) heap += 0.25f;
    rel(w, "seed", p, it->p);
    put(w, "seed height", (it->p.z - feet) * 0.7f);
    put(w, "seed landing in", (float)it->wake * (1.0f / 60.0f));
    put(w, "seed heap", heap);
  }
  float sector[8] = {0};
  for (int i = 0; i < MAX_ITEMS; i++) {
    const Item *it = &g->item[i];
    if (it->kind != SEED + 1) continue;
    float dx = (it->p.x - p.x) * sx, dy = it->p.y - p.y, ax = hm_abs(dx), ay = hm_abs(dy);
    int o = (dy < 0) * 4 + ((dx < 0) != (dy < 0)) * 2 + (((ay > ax) != (dx < 0)) != (dy < 0));  // octant
    sector[o] += 1.0f / (2.0f + 0.3f * len2d(dx, dy));
  }
  for (int k = 0; k < 8; k++) put(w, "seeds that way", sector[k]);

  // Berries: the nearest ones, and the way up to the perch that is quickest to reach
  if (st->need[BERRY]) {
    Near nb[NEAR_BERRIES];
    int c = nearest(g, V(p.x, p.y, feet), BERRY, nb, NEAR_BERRIES), perch = -1, far = FAR, x = grid_x(m, p.x), y = grid_y(m, p.y);
    for (int k = 0; k < NEAR_BERRIES; k++) {
      if (k >= c) {
        zeros(w, "berry", 5);
        continue;
      }
      const Item *it = &g->item[nb[k].i];
      rel(w, "berry", p, it->p);
      put(w, "berry height", (it->p.z - feet) * (1.0f / 2.6f));
      put(w, "berry loose", it->perch == 0);
    }
    for (int i = 0; i < MAX_ITEMS; i++) {
      const Item *it = &g->item[i];
      if (it->kind == BERRY + 1 && it->perch && m->climb[it->perch - 1][y][x] < far) far = m->climb[it->perch - 1][y][x], perch = it->perch - 1;
    }
    if (perch >= 0) path(w, "way to berry", m, m->climb[perch]);
    else zeros(w, "way to berry", 4);
  } else {
    zeros(w, "berry", 5 * NEAR_BERRIES + 4);
  }

  // The walnut
  if (st->need[NUT] && g->nut.live) {
    const Nut *nut = &g->nut;
    v3 h = m->def->nest[me];
    float ax = nut->p.x - p.x, ay = nut->p.y - p.y, al = len2d(ax, ay) + 1e-3f, hx = h.x - nut->p.x, hy = h.y - nut->p.y, hl = len2d(hx, hy) + 1e-3f;
    put(w, "nut there", 1.0f);
    rel(w, "nut", p, nut->p);
    put(w, "nut height", nut->p.z - p.z);
    put(w, "nut vx", nut->v.x * sx * (1.0f / 9.0f));
    put(w, "nut vy", nut->v.y * (1.0f / 9.0f));
    put(w, "nut to home x", hx / hl * sx);
    put(w, "nut to home y", hy / hl);
    put(w, "nut to home", hl * (1.0f / 20.0f));
    put(w, "nut lined up", (ax * hx + ay * hy) / (al * hl));          // 1 = I am right behind it
    put(w, "nut off to the side", (ax * hy - ay * hx) / hl * sx * 0.5f);
    put(w, "nut touched by", nut->last < 0 ? 0.0f : nut->last == me ? 1.0f : -1.0f);
    if (two) {
      v3 rh = m->def->nest[!me];
      put(w, "nut to rival home", len2d(rh.x - nut->p.x, rh.y - nut->p.y) * (1.0f / 20.0f));
    } else {
      zeros(w, "nut to rival home", 1);
    }
  } else {
    zeros(w, "nut", 14);
  }

  // The rival, a little late
  if (two) {
    put(w, "rival there", s->respawn == 0);
    rel(w, "rival", p, s->p);
    put(w, "rival height", s->p.z - p.z);
    put(w, "rival vx", s->v.x * sx * (1.0f / 9.0f));
    put(w, "rival vy", s->v.y * (1.0f / 9.0f));
    put(w, "rival vz", s->v.z * (1.0f / 10.0f));
    put(w, "rival on ground", s->on_ground > 0);
    int w8 = s->cheeks[SEED] + BERRY_WEIGHT * s->cheeks[BERRY];
    put(w, "rival weight", (float)w8 * (1.0f / CHEEKS));
    put(w, "rival stun", (float)s->stun * (1.0f / CAT_STUN));
    put(w, "rival dash ready", s->dash_cd == 0);
    put(w, "rival revving", s->dash_t > DASH_GO + DASH_SKID);
    put(w, "rival dashing", s->dash_t > DASH_SKID && s->dash_t <= DASH_GO + DASH_SKID);
    put(w, "rival face x", s->face_x * sx);
    put(w, "rival face y", s->face_y);
    float ax = p.x - s->p.x, ay = p.y - s->p.y, al = len2d(ax, ay) + 1e-3f;
    put(w, "rival faces me", (ax * s->face_x + ay * s->face_y) / al);
    put(w, "rival at home", s->in_nest == 1);
    put(w, "rival in my nest", s->in_nest == 2);
    if (nests) {
      rel(w, "rival nest", p, m->def->nest[!me]);
      path(w, "way to rival nest", m, m->home[!me]);
      rel(w, "rival to its home", s->p, m->def->nest[!me]);
    } else {
      zeros(w, "rival nest", 10);
    }
  } else {
    zeros(w, "rival", 29);
  }

  // The cat, a little late
  if (st->flags & ST_CAT) {
    float until = s->cat_phase == CAT_REST ? 4.0f : (float)(s->cat_t - LAG * STEP_TICKS + (s->cat_phase == CAT_AIMING ? CAT_LOCK : 0)) * DT;
    put(w, "cat aims", s->cat_phase == CAT_AIMING);
    put(w, "cat locked", s->cat_phase == CAT_LOCKED);
    put(w, "cat wants me", s->cat_phase == CAT_REST ? 0.0f : s->cat_target == me ? 1.0f : -1.0f);
    put(w, "paw comes down", s->cat_phase == CAT_REST ? 0.0f : 1.0f - until * 0.4f);
    if (s->cat_phase == CAT_REST) zeros(w, "paw", 3);
    else rel(w, "paw", p, s->cat_p);
  } else {
    zeros(w, "cat", 7);
  }
}

void observe(const Game *g, int me, const Eyes *e, float *out) {
  W w = {.o = out, .start = out, .sx = me ? -1.0f : 1.0f};
  write_obs(&w, g, me, e);
}

void obs_init(void) {
  static Game g;
  float buf[OBS_MAX];
  Eyes e;
  for (int st = 0; st < STAGE_COUNT; st++) {
    game_init(&g, st, 1);
    eyes_reset(&e, &g, 0);
    W w = {.o = buf, .start = buf, .sx = 1.0f, .naming = true};
    write_obs(&w, &g, 0, &e);
    int n = (int)(w.o - buf);
    if (n > OBS_MAX || (OBS_N && n != OBS_N)) __builtin_trap();  // every stage must fill the same slots
    OBS_N = n;
  }
}

const char *obs_name(int i) { return i >= 0 && i < OBS_N ? NAME[i] : ""; }

uint32_t act_mask(const Game *g, int me) {
  const Ball *b = &g->b[me];
  const uint32_t none = 1u | 1u << ACT_DIRS | 1u << (ACT_DIRS + 2);
  if (b->respawn > 2 * STEP_TICKS || b->stun > 2 * STEP_TICKS) return none;  // nothing it does now matters
  uint32_t m = (1u << (ACT_DIRS + 3)) - 1;                                  // all directions, jumping or not, no dash
  if (b->dash_cd <= STEP_TICKS) m |= 1u << (ACT_DIRS + 3);
  return m;
}
