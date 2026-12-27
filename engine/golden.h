// Proof that this machine plays the game exactly like every other one.
#pragma once
#include "sim.h"

// A whole match between two scripted bots. Returns the hash of its last moment.
uint64_t golden_play(int stage, uint64_t seed, Game *g);

// Changes whenever the rules, the physics, the bots or the maps change; the same on every platform. A replay plays back
// exactly on an engine with the same id.
uint64_t rules_id(void);
