#include "brain.h"

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

Nn PI, VF;
Heads ACT;

void *big_alloc(size_t bytes) {
  bytes = (bytes + 63) & ~(size_t)63;
#ifdef _WIN32
  void *p = _aligned_malloc(bytes, 64);
#else
  void *p = aligned_alloc(64, bytes);
#endif
  if (!p) {
    fprintf(stderr, "out of memory (%zu MB)\n", bytes >> 20);
    abort();
  }
  return memset(p, 0, bytes);
}

void brain_init(void) {
  PI = nn_make((int[]){OBS_N, HIDDEN1, HIDDEN2, ACT_LOGITS}, 3);
  VF = nn_make((int[]){OBS_N, HIDDEN1, HIDDEN2, 1}, 3);
  ACT = (Heads){.n = ACT_HEADS, .size = {ACT_DIRS, 2, 2}, .off = {0, ACT_DIRS, ACT_DIRS + 2}, .logits = ACT_LOGITS};
}

void fwd_new(Fwd *f) {
  for (int k = 0; k < PI.n; k++) {
    int pad = PI.l[k].pad > VF.l[k].pad ? PI.l[k].pad : VF.l[k].pad;
    f->act[k] = big_alloc(sizeof(float) * FWD_BATCH * pad);
  }
}

void fwd_run(Fwd *f, const Nn *nn, const float *params, const float *x, const uint32_t *idx, int n, float *out, int width) {
  float *rows = 0;
  static _Thread_local float *gather;
  if (idx) {
    if (!gather) gather = big_alloc(sizeof(float) * FWD_BATCH * OBS_MAX);
    rows = gather;
  }
  int last = nn->n - 1, pad = nn->l[last].pad;
  for (int a = 0; a < n; a += FWD_BATCH) {
    int m = n - a < FWD_BATCH ? n - a : FWD_BATCH;
    const float *in = x + (size_t)a * OBS_N;
    if (idx) {
      for (int r = 0; r < m; r++) memcpy(rows + (size_t)r * OBS_N, x + (size_t)idx[a + r] * OBS_N, sizeof(float) * OBS_N);
      in = rows;
    }
    nn_forward(nn, params, in, OBS_N, m, f->act);
    for (int r = 0; r < m; r++) memcpy(out + (size_t)(a + r) * width, f->act[last] + (size_t)r * pad, sizeof(float) * width);
  }
}

float act_sample(Rng *r, const float *logits, uint32_t mask, uint8_t act[ACT_HEADS]) {
  float lp[LOGITS_MAX], total = 0.0f;
  heads_logsoftmax(&ACT, logits, mask, lp);
  for (int k = 0; k < ACT.n; k++) {
    int o = ACT.off[k], n = ACT.size[k], pick = 0;
    float u = rng_f(r);
    for (int j = 0; j < n; j++) {
      if (!(mask >> (o + j) & 1)) continue;
      pick = j;
      u -= expf(lp[o + j]);
      if (u < 0.0f) break;
    }
    act[k] = (uint8_t)pick;
    total += lp[o + pick];
  }
  return total;
}

bool brain_save(const char *path, const float *pi, int64_t round, int64_t decisions, int stage, float elo, uint64_t rules) {
  BrainHead h = {.magic = "HHBRAIN", .obs = OBS_N, .hidden1 = HIDDEN1, .hidden2 = HIDDEN2, .logits = ACT_LOGITS, .stage = stage, .elo = elo, .round = round, .decisions = decisions, .rules = rules};
  h.magic[7] = '1';
  FILE *f = fopen(path, "wb");
  if (!f) return false;
  bool ok = fwrite(&h, sizeof h, 1, f) == 1 && fwrite(pi, sizeof(float), PI.n_params, f) == PI.n_params;
  return !fclose(f) && ok;
}

bool brain_load(const char *path, float *pi, BrainHead *h) {
  FILE *f = fopen(path, "rb");
  if (!f) return false;
  bool ok = fread(h, sizeof *h, 1, f) == 1 && !memcmp(h->magic, "HHBRAIN1", 8) && h->obs == OBS_N && h->hidden1 == HIDDEN1 && h->hidden2 == HIDDEN2 && h->logits == ACT_LOGITS &&
            fread(pi, sizeof(float), PI.n_params, f) == PI.n_params;
  fclose(f);
  return ok;
}
