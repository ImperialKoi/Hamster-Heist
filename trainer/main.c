// hamster: trains the AI, checks this machine, measures speed.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "arena.h"
#include "match.h"
#include "replay.h"
#include "train.h"

static const char HELP[] =
    "hamster train [--run runs/main] [--threads 4] [--hours 0] [--save-every 1000] [--matches 256]\n"
    "    Trains, or goes on where the run in that folder stopped. Ctrl+C saves and stops.\n"
    "hamster check [--rules ID]\n"
    "    Plays test matches and prints an id for the exact way this machine plays them. With --rules: is it the same as on the PC?\n"
    "hamster rate, hamster solo\n"
    "    Let saved brains play against each other or alone (used by publish.py; without options they explain themselves).\n";

int main(int argc, char **argv) {
  setvbuf(stdout, 0, _IOLBF, 4096);
  worlds_init();
  obs_init();
  brain_init();
  const char *what = argc > 1 ? argv[1] : "help";
  if (!strcmp(what, "rate")) return arena_rate(argc - 2, argv + 2);
  if (!strcmp(what, "solo")) return arena_solo(argc - 2, argv + 2);
  TrainCfg c;
  unsigned long long expect = 0;
  train_defaults(&c);
  for (int i = 2; i + 1 < argc; i += 2) {
    const char *k = argv[i], *v = argv[i + 1];
    if (!strcmp(k, "--run")) snprintf(c.dir, sizeof c.dir, "%s", v);
    else if (!strcmp(k, "--rules")) expect = strtoull(v, 0, 16);
    else if (!strcmp(k, "--threads")) c.threads = atoi(v);
    else if (!strcmp(k, "--hours")) c.hours = atof(v);
    else if (!strcmp(k, "--save-every")) c.save_every = atoll(v);
    else if (!strcmp(k, "--matches")) c.matches = atoi(v);
    else if (!strcmp(k, "--horizon")) c.horizon = atoi(v);
    else if (!strcmp(k, "--epochs")) c.epochs = atoi(v);
    else if (!strcmp(k, "--minibatch")) c.minibatch = atoi(v);
    else if (!strcmp(k, "--patience")) c.patience = atoll(v);
    else if (!strcmp(k, "--first-stage")) c.first_stage = atoi(v) - 1;
    else if (!strcmp(k, "--last-stage")) c.last_stage = atoi(v) - 1;
    else if (!strcmp(k, "--lr")) c.lr = (float)atof(v);
    else if (!strcmp(k, "--lr-max")) c.lr_max = (float)atof(v);
    else if (!strcmp(k, "--scatter")) c.scatter = (float)atof(v);
    else if (!strcmp(k, "--scatter-duel")) c.scatter_duel = (float)atof(v);
    else if (!strcmp(k, "--variety")) c.variety = (float)atof(v);
    else if (!strcmp(k, "--entropy")) c.entropy = (float)atof(v);
    else if (!strcmp(k, "--gamma")) c.gamma = (float)atof(v);
    else if (!strcmp(k, "--kl")) c.kl = (float)atof(v);
    else if (!strcmp(k, "--seed")) c.seed = (uint64_t)atoll(v);
    else return fprintf(stderr, "unknown option %s\n%s", k, HELP), 2;
  }
  if (!strcmp(what, "train")) {
    if (c.threads < 1 || c.threads > 64 || c.matches < c.threads || c.save_every < 1) return fprintf(stderr, "bad options\n%s", HELP), 2;
    return train(&c);
  }
  if (!strcmp(what, "check")) {
    unsigned long long id = (unsigned long long)rules_id();
    printf("rules %012llx%s\n", id, !expect ? "" : id == expect ? "  same game as on the PC" : "  DIFFERENT from the PC: replays and AIs from there will not match");
    return expect && id != expect;
  }
  fputs(HELP, stdout);
  return strcmp(what, "help") != 0;
}
