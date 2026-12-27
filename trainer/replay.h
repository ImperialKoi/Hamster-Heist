// Replays as JSON. See docs/REPLAYS.md for the format.
#pragma once
#include "match.h"

// Changes whenever the rules, the physics or the maps change. A replay plays back exactly on an engine with the same id.
uint64_t rules_id(void);

char replay_letter(uint32_t in);
uint32_t replay_buttons(char letter);

// Plays the match again from its seed and buttons, checks that it ends the same way, and writes the file.
// `why` is e.g. "every 1000th round". Returns false if the match does not reproduce or the file cannot be written.
bool replay_save(const char *path, const Result *r, int64_t round, const char *why);
