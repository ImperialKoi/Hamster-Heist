// What the AI sees and what its choices mean. Shared by the trainer and the browser, so both feed the network the same way.
//
// Hamster 1 sees a mirrored world: to the network, home is always on the left. Everything is roughly in -1..1.
#pragma once
#include "sim.h"

#define LAG 2                 // the rival and the cat are seen this many decisions late, like a person would
#define ACT_DIRS 17
#define ACT_HEADS 3           // direction, jump, dash
#define ACT_LOGITS (ACT_DIRS + 2 + 2)

typedef struct {              // the part of the world that is seen late
  v3 p, v;
  float face_x, face_y;
  int16_t on_ground, stun, respawn, dash_t, dash_cd, cheeks[2], in_nest;
  int16_t cat_phase, cat_t, cat_target;
  v3 cat_p;
} Seen;

typedef struct {
  Seen past[LAG + 1];         // past[0] = now
  uint8_t act[ACT_HEADS];     // the choice that is waiting to take effect
} Eyes;

void eyes_reset(Eyes *e, const Game *g, int me);  // at the start of a match
void eyes_look(Eyes *e, const Game *g, int me);   // once per decision, before observe()

extern int OBS_N;             // length of an observation (set by obs_init)
#define OBS_MAX 240
void obs_init(void);          // after worlds_init
void observe(const Game *g, int me, const Eyes *e, float *out);
const char *obs_name(int i);  // for debugging and tests

// Bit k set = logit k makes sense right now.
uint32_t act_mask(const Game *g, int me);
// Buttons for the engine, un-mirrored.
static inline uint32_t act_input(const uint8_t act[ACT_HEADS], int me) {
  int d = act[0];
  if (me && d) d = ((8 - (d - 1)) & 15) + 1;
  return in_dir(d) | (act[1] ? IN_JUMP : 0) | (act[2] ? IN_DASH : 0);
}
