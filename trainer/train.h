#pragma once
#include <stdbool.h>
#include <stdint.h>

typedef struct {
  char dir[400];          // everything goes here
  int threads, matches, horizon, epochs, minibatch;
  int64_t save_every;     // rounds between saved replays
  int64_t patience;       // decisions after which a stage is left even if it is not mastered
  double hours;           // stop after this long, 0 = never
  int first_stage, last_stage;
  float lr, gamma, lambda, kl;
  float scatter, scatter_duel;  // share of matches that start somewhere on the map instead of at home, 0..1: alone, in duels
  float variety;          // how often sparring partners get a random character, 0..1
  float lr_max, entropy;  // upper limit of the learning rate (0 = falls slowly by itself), factor for the bonus for being unpredictable
  uint64_t seed;
} TrainCfg;

void train_defaults(TrainCfg *c);
int train(const TrainCfg *c);
double now_seconds(void);
