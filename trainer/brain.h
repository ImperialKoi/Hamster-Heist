// The networks: their shapes, playing with them, and brain files (*.brain), which the browser loads too.
#pragma once
#include "../engine/obs.h"
#include "learn.h"

#define HIDDEN1 256
#define HIDDEN2 128

extern Nn PI, VF;            // policy and value network
extern Heads ACT;            // direction, jump, dash
void brain_init(void);       // after obs_init

// Forward passes with their own scratch memory (one per thread).
typedef struct { float *act[NN_MAX_LAYERS]; } Fwd;
#define FWD_BATCH 96
void fwd_new(Fwd *f);
// Runs rows x[idx[i]] (or x[i] when idx is 0), stride OBS_N, through a network. out: [n][out_stride], first `width` outputs of each row.
void fwd_run(Fwd *f, const Nn *nn, const float *params, const float *x, const uint32_t *idx, int n, float *out, int width);

// Draws an action from the logits. Returns its log-probability.
float act_sample(Rng *r, const float *logits, uint32_t mask, uint8_t act[ACT_HEADS]);

typedef struct {
  char magic[8];             // "HHBRAIN1"
  int32_t obs, hidden1, hidden2, logits;
  int32_t stage;             // furthest stage it was trained on, 0..7
  float elo;
  int64_t round, decisions;
  uint64_t rules;
} BrainHead;                 // followed by the policy's parameters as float32
bool brain_save(const char *path, const float *pi, int64_t round, int64_t decisions, int stage, float elo, uint64_t rules);
bool brain_load(const char *path, float *pi, BrainHead *h);

void *big_alloc(size_t bytes);  // zeroed, 64-byte aligned, never fails (aborts instead)
