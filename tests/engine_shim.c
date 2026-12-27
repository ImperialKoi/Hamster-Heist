// The engine as a DLL for tests/*.py.
#include <stdlib.h>
#include <string.h>
#include "../engine/bots.h"
#define API __declspec(dllexport)
API void e_init(void) { worlds_init(); }
API int e_size(void) { return (int)sizeof(Game); }
API Game *e_new(int stage, unsigned long long seed) { Game *g = calloc(1, sizeof *g); game_init(g, stage, seed); return g; }
API void e_free(Game *g) { free(g); }
API void e_tick(Game *g, unsigned a, unsigned b) { game_tick(g, a, b); }
API unsigned long long e_hash(const Game *g) { return game_hash(g); }
// out: tick, phase, winner, then per ball x y z vx vy vz load full respawn ground stun dash_cd
API void e_state(const Game *g, float *o) {
  *o++ = (float)g->tick; *o++ = g->phase; *o++ = g->winner;
  for (int i = 0; i < 2; i++) { const Ball *b = &g->b[i];
    *o++ = b->p.x; *o++ = b->p.y; *o++ = b->p.z; *o++ = b->v.x; *o++ = b->v.y; *o++ = b->v.z; *o++ = weight(b); *o++ = fullness(g, i); *o++ = b->respawn; *o++ = b->on_ground; *o++ = b->stun; *o++ = b->dash_cd; }
}
API void e_place(Game *g, int i, float x, float y, float z, float vx, float vy, float vz, int seeds) {
  g->b[i].p = V(x, y, z); g->b[i].v = V(vx, vy, vz); g->b[i].cheeks[0] = (int16_t)seeds; g->b[i].respawn = 0; g->b[i].on_ground = 0; g->b[i].mercy = 0; }
API void e_nut(Game *g, float x, float y, float *out) { if (x > -90) { g->nut.p = V(x, y, NUT_R + .02f); g->nut.v = V(0,0,0); g->nut.live = 1; } out[0] = g->nut.p.x; out[1] = g->nut.p.y; out[2] = g->nut.p.z; out[3] = g->nut.v.x; out[4] = g->nut.v.y; out[5] = g->nut.live; }
API void e_clear(Game *g) { for (int i = 0; i < MAX_ITEMS; i++) g->item[i].kind = 0; }
API int e_grid(int map, int what, float *out, int *gw, float *gx, float *gy) {  // what: 0 top, 1 can, 2 home0, 3 home1, 4+ climb
  const World *w = &WORLDS[map]; *gw = w->gw; *gx = w->gx; *gy = w->gy;
  for (int j = 0; j < w->gh; j++) for (int i = 0; i < w->gw; i++)
    out[j * w->gw + i] = what == 0 ? w->top[j][i] : what == 1 ? w->can[j][i] : (what < 4 ? w->home[what - 2] : w->climb[what - 4])[j][i] == FAR ? -1.0f : (what < 4 ? w->home[what - 2] : w->climb[what - 4])[j][i] / 8.0f;
  return w->gh; }
API int e_events(const Game *g, int *o) { for (int i = 0; i < g->n_ev; i++) { o[i * 3] = g->ev[i].type; o[i * 3 + 1] = g->ev[i].who; o[i * 3 + 2] = g->ev[i].n; } return g->n_ev; }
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
