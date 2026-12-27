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
// out: tick, phase, winner, then per ball x y z vx vy vz carry banked respawn ground stun dash_cd
API void e_state(const Game *g, float *o) {
  *o++ = (float)g->tick; *o++ = g->phase; *o++ = g->winner;
  for (int i = 0; i < 2; i++) { const Ball *b = &g->b[i];
    *o++ = b->p.x; *o++ = b->p.y; *o++ = b->p.z; *o++ = b->v.x; *o++ = b->v.y; *o++ = b->v.z; *o++ = b->carry; *o++ = b->banked; *o++ = b->respawn; *o++ = b->on_ground; *o++ = b->stun; *o++ = b->dash_cd; }
}
API void e_place(Game *g, int i, float x, float y, float z, float vx, float vy, float vz, int carry) {
  g->b[i].p = V(x, y, z); g->b[i].v = V(vx, vy, vz); g->b[i].carry = (int16_t)carry; g->b[i].respawn = 0; g->b[i].on_ground = 0; g->b[i].mercy = 0; }
API int e_grid(int map, int what, float *out, int *gw, float *gx, float *gy) {  // what: 0 top, 1 can, 2 home0, 3 home1
  const World *w = &WORLDS[map]; *gw = w->gw; *gx = w->gx; *gy = w->gy;
  for (int j = 0; j < w->gh; j++) for (int i = 0; i < w->gw; i++)
    out[j * w->gw + i] = what == 0 ? w->top[j][i] : what == 1 ? w->can[j][i] : w->home[what - 2][j][i] == FAR ? -1.0f : w->home[what - 2][j][i] / 8.0f;
  return w->gh; }
API int e_events(const Game *g, int *o) { for (int i = 0; i < g->n_ev; i++) { o[i * 3] = g->ev[i].type; o[i * 3 + 1] = g->ev[i].who; o[i * 3 + 2] = g->ev[i].n; } return g->n_ev; }
// Whole matches between scripted bots. out per match: score0 score1 winner lead_changes meetings ticks, then Totals of both.
API void e_matches(int stage, int k0, int k1, int n, unsigned long long seed, int *out) {
  static Game g;
  for (int m = 0; m < n; m++) {
    game_init(&g, stage, seed + m); Bot b[2]; bot_init(&b[0], k0, seed * 31 + m); bot_init(&b[1], k1, seed * 37 + m);
    uint32_t in[2] = {0, 0}; int lead = 0, changes = 0, meet = 0; bool near = false;
    while (g.phase != G_DONE) {
      if (g.tick % STEP_TICKS == 0) for (int i = 0; i < g.n_players; i++) in[i] = bot_act(&b[i], &g, i);
      game_tick(&g, in[0], in[1]);
      int s = g.b[0].banked - g.b[1].banked, l = (s > 0) - (s < 0); if (l && l != lead) { if (lead) changes++; lead = l; }
      float d = len2d(g.b[0].p.x - g.b[1].p.x, g.b[0].p.y - g.b[1].p.y); if (!near && d < 2.5f) meet++, near = true; if (d > 5.0f) near = false;
    }
    int *o = out + m * 32; memset(o, 0, 128); o[0] = g.b[0].banked; o[1] = g.b[1].banked; o[2] = g.winner; o[3] = changes; o[4] = meet; o[5] = g.tick;
    memcpy(o + 6, &g.tot[0], 13 * 4); memcpy(o + 19, &g.tot[1], 13 * 4);
  }
}
