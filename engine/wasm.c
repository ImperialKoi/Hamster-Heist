// The engine and the AI for the browser (WebAssembly). JavaScript reads the state straight from memory; web/js/engine.js
// knows the layout. There is no libc here: the few functions the compiler needs are at the bottom.
#include "bots.h"
#include "golden.h"
#include "nn.h"
#include "obs.h"

#define API(name) __attribute__((export_name(#name))) name
#define GAMES 8               // a match, ghosts, a background scene...
#define BRAINS 4
#define PARAMS_MAX 160000

typedef struct {
  Game g;
  Eyes eyes[2];
  Bot bot[2];
} Seat;
static Seat S[GAMES];
static float params[BRAINS][PARAMS_MAX], obs[OBS_MAX], logits[32];
static Nn net[BRAINS];
static Rng dice;

// ------------------------------------------------------------------------------------------------------------- the game
void API(init)(void) {
  worlds_init();
  obs_init();
  dice = rng_make(1, 1);
}
void API(seed_dice)(uint32_t a) { dice = rng_make(a, 1); }
void API(begin)(int k, int stage, double seed) {
  game_init(&S[k].g, stage, (uint64_t)seed);
  for (int i = 0; i < 2; i++) eyes_reset(&S[k].eyes[i], &S[k].g, i);
}
void API(tick)(int k, uint32_t in0, uint32_t in1) { game_tick(&S[k].g, in0, in1); }
Game *API(game)(int k) { return &S[k].g; }
uint32_t API(hash_lo)(int k) { return (uint32_t)game_hash(&S[k].g); }
uint32_t API(hash_hi)(int k) { return (uint32_t)(game_hash(&S[k].g) >> 32); }
int API(points)(int k, int i) { return fullness(&S[k].g, i); }
int API(needs_more)(int k, int i, int kind) { return needs(&S[k].g, i, kind); }
double API(rules)(void) { return (double)rules_id(); }
void API(golden)(int k, int stage, double seed) { golden_play(stage, (uint64_t)seed, &S[k].g); }
float API(height)(int map, float x, float y) { return top_at(&WORLDS[map], x, y); }
void API(copy)(int from, int to) { __builtin_memcpy(&S[to], &S[from], sizeof(Seat)); }

// Offsets that web/js/engine.js needs, so that it never has to guess the layout of a struct.
#define OFF(f) (int)__builtin_offsetof(Game, f)
static const int LAYOUT[] = {
    OFF(tick), OFF(end_tick), OFF(phase), OFF(winner), OFF(b), (int)sizeof(Ball), OFF(item), (int)sizeof(Item), MAX_ITEMS, OFF(nut), OFF(cat_phase), OFF(cat_t), OFF(cat_target), OFF(cat_p),
    OFF(tot), (int)sizeof(Totals), OFF(ev), (int)sizeof(Event), OFF(n_ev), OFF(n_players),
    (int)__builtin_offsetof(Ball, on_ground), (int)__builtin_offsetof(Ball, face_x), (int)__builtin_offsetof(Ball, jump_lock), (int)__builtin_offsetof(Nut, live), (int)__builtin_offsetof(Item, kind),
};
const int *API(layout)(void) { return LAYOUT; }
int API(stage_info)(int st, int what) {  // map, players, flags, seconds, need x3, lying x3
  const StageDef *s = &STAGES[st];
  switch (what) {
    case 0: return s->map;
    case 1: return s->players;
    case 2: return s->flags;
    case 3: return s->seconds;
    case 4: case 5: case 6: return s->need[what - 4];
    default: return s->lying[what - 7];
  }
}

// --------------------------------------------------------------------------------------------------------------- the AI
float *API(brain_params)(int b, int hidden1, int hidden2) {  // where to put the parameters of a brain file; 0 = does not fit
  net[b] = nn_make((int[]){OBS_N, hidden1, hidden2, ACT_LOGITS}, 3);
  return net[b].n_params <= PARAMS_MAX ? params[b] : 0;
}
int API(brain_size)(int b) { return (int)net[b].n_params; }
int API(obs_size)(void) { return OBS_N; }

static float exp_(float x) {  // only for picking actions: the simulation itself never uses it
  if (x < -40.0f) return 0.0f;
  int n = hm_floor(x * 1.44269504f + 0.5f);
  float r = x - (float)n * 0.693147181f, e = 1.0f + r * (1.0f + r * (0.5f + r * (0.16666667f + r * (0.041666667f + r * 0.0083333333f))));
  union { uint32_t u; float f; } p = {(uint32_t)(n + 127) << 23};
  return e * p.f;
}

// One decision for hamster i, as buttons for the next STEP_TICKS ticks. Call it once per step, and hold the result back one
// step before using it: that is how the AI was trained. heat: 1 = as in training, 0 = always the favourite, higher = sloppier.
uint32_t API(think)(int k, int i, int b, float heat) {
  Seat *s = &S[k];
  observe(&s->g, i, &s->eyes[i], obs);
  static float a1[512], a2[512];
  float *act[3] = {a1, a2, logits};
  nn_forward(&net[b], params[b], obs, OBS_N, 1, act);
  uint32_t mask = act_mask(&s->g, i);
  static const int off[3] = {0, ACT_DIRS, ACT_DIRS + 2}, size[3] = {ACT_DIRS, 2, 2};
  for (int h = 0; h < 3; h++) {
    float mx = -1e30f, sum = 0.0f;
    int best = 0;
    for (int j = 0; j < size[h]; j++)
      if ((mask >> (off[h] + j) & 1) && logits[off[h] + j] > mx) mx = logits[off[h] + j], best = j;
    if (heat > 0.01f) {
      float p[ACT_DIRS] = {0};
      for (int j = 0; j < size[h]; j++)
        if (mask >> (off[h] + j) & 1) sum += p[j] = exp_((logits[off[h] + j] - mx) / heat);
      float u = rng_f(&dice) * sum;
      for (int j = 0; j < size[h]; j++) {
        if (p[j] <= 0.0f) continue;
        best = j;
        if ((u -= p[j]) < 0.0f) break;
      }
    }
    s->eyes[i].act[h] = (uint8_t)best;
  }
  return act_input(s->eyes[i].act, i);
}
void API(look)(int k) {  // after every step, for all hamsters
  for (int i = 0; i < S[k].g.n_players; i++) eyes_look(&S[k].eyes[i], &S[k].g, i);
}
void API(bot_begin)(int k, int i, int kind, uint32_t seed) { bot_init(&S[k].bot[i], kind, seed); }
uint32_t API(bot_think)(int k, int i) { return bot_act(&S[k].bot[i], &S[k].g, i); }

// ---------------------------------------------------------------------------------------------------------------- libc
void *memset(void *p, int c, size_t n) { return __builtin_memset(p, c, n); }  // one instruction with bulk memory
void *memcpy(void *a, const void *b, size_t n) { return __builtin_memcpy(a, b, n); }
