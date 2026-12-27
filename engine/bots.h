// Scripted hamsters: sparring partners for early training and a fixed yardstick for the AI's strength.
#pragma once
#include "sim.h"

typedef struct {
  int greed;        // goes home once it carries this much
  int hunt;         // chases the rival when the rival carries at least this much (99 = never)
  float wander;     // chance per decision of a random move: clumsiness
  float caution;    // 0 = ignores the cat and edges at speed, 1 = careful
} BotStyle;

typedef enum { BOT_IDLE, BOT_ROOKIE, BOT_FORAGER, BOT_BULLY, BOT_MISER, BOT_COUNT } BotKind;
extern const BotStyle BOT_STYLES[BOT_COUNT];

typedef struct {
  int kind;
  Rng rng;
  int target;       // seed slot, -1 = none
  int stuck;        // decisions spent hardly moving
  int detour, detour_dir;
} Bot;

void bot_init(Bot *b, int kind, uint64_t seed);
uint32_t bot_act(Bot *b, const Game *g, int me);  // call every STEP_TICKS, hold the result in between
