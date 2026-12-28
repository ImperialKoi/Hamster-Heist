// Matches for training: who plays whom on which map, rewards, results.
#pragma once
#include "../engine/bots.h"
#include "brain.h"

#define DECISIONS_MAX ((180 + OVERTIME_SECONDS) * TICK_HZ / STEP_TICKS + 8)

enum { FOE_NOBODY = -3, FOE_SELF = -2, FOE_BOT = -1 };  // 0 and up: a slot in the league of older versions

typedef struct {              // everything needed to judge a match and to save it as a replay
  int stage, foe, bot, side;  // side: which hamster the learner played (0 when it played both)
  int64_t foe_round;
  int ticks, winner, points[2], lead_changes, deficit;  // deficit: how far behind the winner was at worst
  int stored[2][KINDS];
  Totals tot[2];
  uint64_t seed, hash;
  bool moved;                 // practice start: somewhere else than at home. Cannot be replayed and does not count
  bool varied;                // the rival was not one of the fixed yardsticks: does not count for the strength
  float score;                // sum of rewards of the learner (hamster `side`)
  int n;                      // decisions
  char log[2][DECISIONS_MAX]; // the buttons held during each step, one letter each (see replay.c)
} Result;

typedef struct {              // how new matches are set up. Written by the main thread between rollouts
  float stage_p[STAGE_COUNT];
  float self_p, bot_p;        // in duels: chance to play itself, a scripted bot. The rest goes to older versions
  float bot_kind_p[BOT_COUNT];
  float scatter;              // share of solo matches with a practice start; half as many duels
  float variety;              // share of bots with a random character, and of older versions that play less carefully
#define ACTIVE 4
  int active[ACTIVE], n_active;  // league slots currently playing
  const float *league_pi[64];    // their parameters
  int64_t league_round[64];
} Plan;

typedef struct {
  Game g;
  Eyes eyes[2];
  uint32_t in[2];             // buttons chosen at the last decision, now taking effect
  Bot bot;
  float foe_heat;             // how carefully an older version plays: 1 = as it learnt, more = sloppier
  Rng rng;
  float phi[2], got[2];
  int lead, worst[2];
  Result r;
} Match;

typedef struct { float gamma, list, win, fall; } RewardCfg;

void match_begin(Match *m, const Plan *p);
static inline bool match_learns(const Match *m, int side) { return m->r.foe == FOE_SELF || side == m->r.side; }
// Plays one step (STEP_TICKS ticks) with the buttons chosen before. Returns true when the match is over; reward[2] always gets filled.
bool match_step(Match *m, const RewardCfg *c, float reward[2]);
// Sets the buttons for the next step.
static inline void match_choose(Match *m, int side, const uint8_t act[ACT_HEADS]) {
  for (int k = 0; k < ACT_HEADS; k++) m->eyes[side].act[k] = act[k];
  m->in[side] = act_input(act, side);
}
