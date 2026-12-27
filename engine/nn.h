// Small fully connected networks: forward and backward passes in portable C.
//
// The same forward code runs in the trainer (PC, Kaggle, Pi 5) and in the browser (WebAssembly), so the AI people play
// is the AI that was trained. Only basic arithmetic is used here; softmax and sampling live with the callers.
//
// Weights are stored in panels of 16 outputs, W[panel][input][16], which lets one kernel stream through memory in
// order on every CPU. Layer widths are rounded up to a multiple of 16; the padding outputs never receive gradients.
#pragma once
#include <stddef.h>
#include <stdint.h>

#define NN_PANEL 16
#define NN_MAX_LAYERS 4
#define NN_LEAK 0.05f  // leaky ReLU slope: units can never die, which matters over days of training

#if defined(__AVX__)
#define NN_VL 8
#define NN_MR 6
#else  // NEON, SSE2, WebAssembly SIMD
#define NN_VL 4
#define NN_MR 4
#endif
#define NN_NV (NN_PANEL / NN_VL)
typedef float nn_vf __attribute__((vector_size(NN_VL * 4), aligned(4), may_alias));

typedef struct {
  int in, out, pad;     // inputs, real outputs, outputs rounded up to a whole panel
  size_t w, b;          // offsets of weights and biases in the parameter vector
} NnLayer;

typedef struct {
  int n;
  NnLayer l[NN_MAX_LAYERS];
  size_t n_params;
} Nn;

static inline int nn_pad(int n) { return (n + NN_PANEL - 1) / NN_PANEL * NN_PANEL; }

// sizes = {in, hidden..., out}
static inline Nn nn_make(const int *sizes, int n_layers) {
  Nn nn = {.n = n_layers, .n_params = 0};
  for (int i = 0; i < n_layers; i++) {
    NnLayer *l = &nn.l[i];
    // A hidden layer's padded width is its real width, so the next layer may read all of it.
    l->in = i ? nn_pad(sizes[i]) : sizes[i];
    l->out = sizes[i + 1];
    l->pad = nn_pad(l->out);
    l->w = nn.n_params;
    nn.n_params += (size_t)l->in * l->pad;
    l->b = nn.n_params;
    nn.n_params += (size_t)l->pad;
  }
  return nn;
}

// Index of weight (input i -> output o) relative to the layer's weight offset.
static inline size_t nn_windex(const NnLayer *l, int i, int o) {
  return ((size_t)(o / NN_PANEL) * l->in + i) * NN_PANEL + o % NN_PANEL;
}

// y[r][0..15] = b + sum_i x[r][i] * w[i][0..15], for mr rows and one panel
static inline __attribute__((always_inline)) void nn_kernel(int mr, const float *restrict x, size_t xs, int in,
                                                            const float *restrict w, const float *restrict b,
                                                            float *restrict y, size_t ys) {
  nn_vf acc[NN_MR][NN_NV];
#pragma clang loop unroll(full)
  for (int r = 0; r < mr; r++)
#pragma clang loop unroll(full)
    for (int v = 0; v < NN_NV; v++) acc[r][v] = *(const nn_vf *)(b + v * NN_VL);
  for (int i = 0; i < in; i++, w += NN_PANEL) {
#pragma clang loop unroll(full)
    for (int r = 0; r < mr; r++) {
      float xi = x[r * xs + i];
#pragma clang loop unroll(full)
      for (int v = 0; v < NN_NV; v++) acc[r][v] += xi * *(const nn_vf *)(w + v * NN_VL);
    }
  }
#pragma clang loop unroll(full)
  for (int r = 0; r < mr; r++)
#pragma clang loop unroll(full)
    for (int v = 0; v < NN_NV; v++) *(nn_vf *)(y + r * ys + v * NN_VL) = acc[r][v];
}

// y = x * W + b for a batch. x: [batch][in] with stride xs, y: [batch][pad].
static inline void nn_affine(const float *x, size_t xs, int batch, int in, int pad, const float *w, const float *b,
                             float *y) {
  int r = 0;
  for (; r + NN_MR <= batch; r += NN_MR)
    for (int p = 0; p < pad / NN_PANEL; p++)
      nn_kernel(NN_MR, x + r * xs, xs, in, w + (size_t)p * in * NN_PANEL, b + p * NN_PANEL, y + (size_t)r * pad + p * NN_PANEL, pad);
  for (; r < batch; r++)
    for (int p = 0; p < pad / NN_PANEL; p++)
      nn_kernel(1, x + r * xs, xs, in, w + (size_t)p * in * NN_PANEL, b + p * NN_PANEL, y + (size_t)r * pad + p * NN_PANEL, pad);
}

static inline void nn_leaky_relu(float *y, size_t n) {
  for (size_t i = 0; i < n; i++) y[i] = y[i] > 0.0f ? y[i] : NN_LEAK * y[i];
}

// Forward pass. act[k] receives the output of layer k: [batch][pad]. Hidden layers are activated, the last is linear.
static inline void nn_forward(const Nn *nn, const float *params, const float *x, size_t xs, int batch,
                              float *const *act) {
  for (int k = 0; k < nn->n; k++) {
    const NnLayer *l = &nn->l[k];
    nn_affine(x, xs, batch, l->in, l->pad, params + l->w, params + l->b, act[k]);
    if (k + 1 < nn->n) nn_leaky_relu(act[k], (size_t)batch * l->pad);
    x = act[k];
    xs = l->pad;
  }
}
