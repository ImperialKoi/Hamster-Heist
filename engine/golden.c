#include "golden.h"

#include "bots.h"

uint64_t golden_play(int stage, uint64_t seed, Game *g) {
  game_init(g, stage, seed);
  Bot b[2];
  bot_init(&b[0], BOT_BULLY, seed + 1);
  bot_init(&b[1], BOT_RAIDER, seed + 2);
  uint32_t in[2] = {0, 0};
  while (g->phase != G_DONE) {
    if (g->tick % STEP_TICKS == 0)
      for (int i = 0; i < g->n_players; i++) in[i] = bot_act(&b[i], g, i);
    game_tick(g, in[0], in[1]);
  }
  return game_hash(g);
}

uint64_t rules_id(void) {
  static uint64_t id;
  static Game g;
  if (id) return id;
  uint64_t h = 1469598103934665603ull;
  for (int st = 0; st < STAGE_COUNT; st++)
    for (int m = 0; m < 2; m++) h = (h ^ golden_play(st, 1000 + (uint64_t)m, &g)) * 1099511628211ull;
  return id = h & 0xFFFFFFFFFFFFull;
}
