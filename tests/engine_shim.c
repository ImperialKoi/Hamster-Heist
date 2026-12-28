// The engine as a DLL for tests/*.py, which read and write the Game struct directly (see eng.py).
#include <stdlib.h>
#include <string.h>
#include "../engine/bots.h"
#include "../engine/golden.h"
#include "../engine/obs.h"
#define API __declspec(dllexport)
API void e_init(void) { worlds_init(); obs_init(); }
API unsigned long long e_golden(int stage, unsigned long long seed) { static Game g; return golden_play(stage, seed, &g); }
API unsigned long long e_rules(void) { return rules_id(); }
API int o_n(void) { return OBS_N; }
API const char *o_name(int i) { return obs_name(i); }
API int o_eyes(void) { return (int)sizeof(Eyes); }
API void o_reset(Eyes *e, const Game *g, int me) { eyes_reset(e, g, me); }
API void o_look(Eyes *e, const Game *g, int me) { eyes_look(e, g, me); }
API void o_observe(const Game *g, int me, const Eyes *e, float *out) { observe(g, me, e, out); }
API unsigned o_mask(const Game *g, int me) { return act_mask(g, me); }
API int e_size(void) { return (int)sizeof(Game); }
API Game *e_new(int stage, unsigned long long seed) { Game *g = calloc(1, sizeof *g); game_init(g, stage, seed); return g; }
API void e_free(Game *g) { free(g); }
API void e_tick(Game *g, unsigned a, unsigned b) { game_tick(g, a, b); }
API unsigned long long e_hash(const Game *g) { return game_hash(g); }
API int e_weight(const Game *g, int i) { return weight(&g->b[i]); }
API int e_fullness(const Game *g, int i) { return fullness(g, i); }
API int e_perches(int map, float *o) { const World *w = &WORLDS[map]; for (int k = 0; k < w->def->n_perches; k++) *o++ = w->perch[k].x, *o++ = w->perch[k].y, *o++ = w->perch[k].z; return w->def->n_perches; }
API int e_spots(int map) { return WORLDS[map].n_spots; }

static float field(const uint16_t f[GH_MAX][GW_MAX], int i, int j) { return f[j][i] == FAR ? -1.0f : f[j][i] / 8.0f; }
API int e_grid(int map, int what, float *out, int *gw, float *gx, float *gy) {  // what: 0 top, 1 can, 2 home0, 3 home1, 4+ climb
  const World *w = &WORLDS[map]; *gw = w->gw; *gx = w->gx; *gy = w->gy;
  for (int j = 0; j < w->gh; j++) for (int i = 0; i < w->gw; i++)
    out[j * w->gw + i] = what == 0 ? w->top[j][i] : what == 1 ? w->can[j][i] : what < 4 ? field(w->home[what - 2], i, j) : field(w->climb[what - 4], i, j);
  return w->gh; }

// Whole matches between scripted bots. out per match (64 ints): fullness0 fullness1 winner lead_changes meetings ticks, stored of both, then Totals of both.
API int e_totals_size(void) { return (int)(sizeof(Totals) / 4); }
API void e_matches(int stage, int k0, int k1, int n, unsigned long long seed, int *out) {
  static Game g;
  for (int m = 0; m < n; m++) {
    game_init(&g, stage, seed + m); Bot b[2]; bot_init(&b[0], k0, seed * 31 + m); bot_init(&b[1], k1, seed * 37 + m);
    uint32_t in[2] = {0, 0}; int lead = 0, changes = 0, meet = 0; bool near = false;
    while (g.phase != G_DONE) {
      if (g.tick % STEP_TICKS == 0) for (int i = 0; i < g.n_players; i++) in[i] = bot_act(&b[i], &g, i);
      game_tick(&g, in[0], in[1]);
      int s = fullness(&g, 0) - fullness(&g, 1), l = (s > 0) - (s < 0); if (l && l != lead) { if (lead) changes++; lead = l; }
      float d = len2d(g.b[0].p.x - g.b[1].p.x, g.b[0].p.y - g.b[1].p.y); if (!near && d < 2.5f) meet++, near = true; if (d > 5.0f) near = false;
    }
    int *o = out + m * 64; memset(o, 0, 256); o[0] = fullness(&g, 0); o[1] = fullness(&g, 1); o[2] = g.winner; o[3] = changes; o[4] = meet; o[5] = g.tick;
    for (int k = 0; k < 3; k++) o[6 + k] = g.b[0].stored[k], o[9 + k] = g.b[1].stored[k];
    memcpy(o + 12, &g.tot[0], sizeof(Totals)); memcpy(o + 12 + sizeof(Totals) / 4, &g.tot[1], sizeof(Totals));
  }
}

// How deep a sphere is inside the scenery, and which solid it is in.
static float depth(const World *w, v3 p, float r, int *which) {
  float worst = 0; v3 n;
  for (int k = 0; k < w->def->n_solids; k++) { float d = solid_hit(&w->def->solids[k], p, r, &n); if (d > worst) worst = d, *which = k; }
  return worst;
}
API float e_deepest(int stage, int n, unsigned long long seed, float *where) {  // out: x y z, solid, tick, seed offset, 0 hamster / 1 walnut, speed
  static Game g; float worst = 0; Rng r = rng_make(seed, 6);
  for (int m = 0; m < n; m++) {
    game_init(&g, stage, seed + m); uint32_t in[2] = {0, 0}; int hold[2] = {0, 0};
    while (g.phase != G_DONE) {
      for (int i = 0; i < 2; i++) if (--hold[i] <= 0) in[i] = rng_u32(&r) & 2047, hold[i] = 1 + rng_int(&r, 40);
      game_tick(&g, in[0], in[1]);
      for (int i = 0; i < 3; i++) {
        if (i < 2 ? i >= g.n_players || g.b[i].respawn > 0 : !(g.st->lying[NUT] && g.nut.live)) continue;
        v3 p = i < 2 ? g.b[i].p : g.nut.p, v = i < 2 ? g.b[i].v : g.nut.v; int k = -1; float d = depth(g.w, p, i < 2 ? BALL_R : NUT_R, &k);
        if (d > worst) { worst = d; where[0] = p.x; where[1] = p.y; where[2] = p.z; where[3] = k; where[4] = g.tick; where[5] = m; where[6] = i == 2; where[7] = len(v); }
      }
    }
  }
  return worst;
}

// Random button mashing with every rule checked after every tick. Returns 0, or the number of the broken rule and *when.
API int e_fuzz(int stage, int n, unsigned long long seed, int *when, long long *ticks) {
  static Game g;
  Rng r = rng_make(seed, 5);
  for (int m = 0; m < n; m++) {
    game_init(&g, stage, seed + m);
    uint32_t in[2] = {0, 0};
    int hold[2] = {0, 0};
    while (g.phase != G_DONE) {
      for (int i = 0; i < 2; i++) if (--hold[i] <= 0) in[i] = rng_u32(&r) & 2047, hold[i] = 1 + rng_int(&r, 40);
      game_tick(&g, in[0], in[1]);
      *when = g.tick; ++*ticks;
      const MapDef *d = g.w->def;
      for (int i = 0; i < g.n_players; i++) {
        const Ball *b = &g.b[i];
        if (!(len(b->p) < 100.0f) || !(len(b->v) < 60.0f)) return 1;                          // also catches NaN
        if (b->cheeks[0] < 0 || b->cheeks[1] < 0 || weight(b) > CHEEKS) return 2;
        for (int k = 0; k < KINDS; k++) if (b->stored[k] < 0 || b->stored[k] > g.st->need[k]) return 3;
        if (b->respawn == 0 && b->p.z < d->kill_z) return 4;
        if (b->respawn == 0 && b->on_ground == COYOTE && top_at(g.w, b->p.x, b->p.y) > b->p.z + 0.6f) return 5;  // inside something
      }
      int perch[MAX_PERCHES + 1] = {0};
      for (int i = 0; i < MAX_ITEMS; i++) {
        const Item *s = &g.item[i];
        if (!s->kind) continue;
        if (s->kind > 2 || !(len(s->p) < 100.0f) || s->p.z < d->kill_z || s->wake < 0) return 6;
        if (s->perch && perch[s->perch]++) return 7;                                          // two berries on one perch
      }
      if (g.st->lying[NUT] && g.nut.live && (!(len(g.nut.p) < 100.0f) || !(len(g.nut.v) < 60.0f))) return 8;
      if (g.n_ev >= MAX_EVENTS) return 9;
      if (g.tick > (g.st->seconds + OVERTIME_SECONDS) * TICK_HZ) return 10;
    }
  }
  return 0;
}
// Ticks per second of the bare engine with steady random input.
API double e_speed(int stage, int n) {
  static Game g; long long t = 0; Rng r = rng_make(9, 9);
  for (int m = 0; m < n; m++) { game_init(&g, stage, m); uint32_t a = 0, b = 0; while (g.phase != G_DONE) { if (g.tick % 30 == 0) a = rng_u32(&r) & 1023, b = rng_u32(&r) & 1023; game_tick(&g, a, b); t++; } }
  return (double)t;
}

// Observations of whole bot matches: writes n rows spread over many matches (for value ranges) and returns observations per tick loop.
API int o_sample(int stage, int k0, int k1, unsigned long long seed, int n, float *out) {
  static Game g; int done = 0;
  for (int m = 0; done < n; m++) {
    game_init(&g, stage, seed + m); Bot b[2]; bot_init(&b[0], k0, seed + m); bot_init(&b[1], k1, seed + 7 * m); Eyes e[2]; eyes_reset(&e[0], &g, 0); eyes_reset(&e[1], &g, 1);
    while (g.phase != G_DONE && done < n) {
      uint32_t in[2] = {0, 0};
      for (int i = 0; i < g.n_players; i++) { in[i] = bot_act(&b[i], &g, i); eyes_look(&e[i], &g, i); if (done < n) observe(&g, i, &e[i], out + (size_t)done++ * OBS_N); }
      for (int t = 0; t < STEP_TICKS; t++) game_tick(&g, in[0], in[1]);
    }
  }
  return done;
}
