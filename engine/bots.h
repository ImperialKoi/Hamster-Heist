// Scripted hamsters: sparring partners for early training and a fixed yardstick for the AI's strength.
#pragma once
#include "sim.h"

typedef struct {
  int greed;        // goes home once its cheeks hold this much weight
  int hunt;         // chases the rival when the rival carries at least this much (99 = never)
  float raid;       // appetite for the rival's pantry, 0..1
  float wander;     // chance per decision of a random move: clumsiness
  float caution;    // 0 = ignores the cat and edges, 1 = careful
} BotStyle;

typedef enum { BOT_IDLE, BOT_ROOKIE, BOT_FORAGER, BOT_BULLY, BOT_RAIDER, BOT_COUNT } BotKind;
extern const BotStyle BOT_STYLES[BOT_COUNT];

typedef struct {
  int kind;
  BotStyle style;   // starts as BOT_STYLES[kind]
  Rng rng;
  int goal;         // what it is doing: a slot in item[], or one of the values below. Kept to avoid dithering
  int stuck, detour, detour_dir;
} Bot;
enum { GOAL_NONE = -1, GOAL_NUT = 100, GOAL_HOME, GOAL_HUNT, GOAL_RAID };

void bot_init(Bot *b, int kind, uint64_t seed);
void bot_vary(Bot *b);  // gives it a random character: variety for training
uint32_t bot_act(Bot *b, const Game *g, int me);  // call every STEP_TICKS, hold the result in between
