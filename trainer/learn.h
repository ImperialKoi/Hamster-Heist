// The learning half of the trainer: backward pass, PPO loss, Adam. Nothing in here knows about the game.
// tests/test_learn.py checks every gradient against PyTorch.
#pragma once
#include "../engine/nn.h"

#define HEADS_MAX 4
#define LOGITS_MAX 32

typedef struct {
  int n;                 // number of independent categorical action heads
  int size[HEADS_MAX];   // choices per head
  int off[HEADS_MAX];    // first logit of each head
  int logits;            // total
} Heads;

typedef struct {
  float clip;            // PPO ratio clip
  float vf_coef;
  float ent_coef[HEADS_MAX];
} PpoCfg;

// Sums over samples (divide by n). Used for logging and for spotting broken learning.
typedef struct {
  double n, pg_loss, v_loss, entropy[HEADS_MAX], approx_kl, clip_frac;
} PpoStats;

typedef struct {
  const float *obs;      // [n][obs_dim]
  const uint8_t *act;    // [n][heads]
  const uint32_t *mask;  // [n] bit k set = logit k is allowed
  const float *logp;     // [n] log-probability when the action was taken
  const float *adv;      // [n] normalised advantage
  const float *ret;      // [n] value target
} PpoBatch;

// Scratch memory for one thread. Create once with learn_scratch_new.
typedef struct LearnScratch LearnScratch;
LearnScratch *learn_scratch_new(const Nn *pi, const Nn *vf);
void learn_scratch_free(LearnScratch *s);

// Adds d(loss)/d(params) for the samples idx[0..n) to grad_pi / grad_vf. The loss is a sum over samples, scaled by
// `scale` (use 1/minibatch size), so threads can split a minibatch and add up their gradients.
void ppo_grad(LearnScratch *s, const Nn *pi, const float *p_pi, const Nn *vf, const float *p_vf, const Heads *heads,
              const PpoCfg *cfg, const PpoBatch *b, const uint32_t *idx, int n, float scale, float *grad_pi,
              float *grad_vf, PpoStats *st);

// Masked log-softmax for all heads. out_logp[k] = -inf-like for disallowed logits.
void heads_logsoftmax(const Heads *h, const float *logits, uint32_t mask, float *out_logp);

typedef struct {
  float lr, beta1, beta2, eps;
} AdamCfg;

// One Adam step over params[from..to). t is the 1-based step count.
void adam_step(float *p, const float *g, float *m, float *v, size_t from, size_t to, const AdamCfg *c, int64_t t,
               float grad_scale);

// Orthogonal initialisation: hidden layers gain sqrt(2), last layer `out_gain`, biases 0.
void nn_init_orthogonal(const Nn *nn, float *params, float out_gain, uint64_t seed);
