#include "learn.h"

#include <math.h>
#include <stdlib.h>
#include <string.h>

#define CHUNK 96  // samples per forward/backward block: activations stay in the L2 cache, and 96 divides by 4 and 6

static void *alloc64(size_t bytes) {
  bytes = (bytes + 63) & ~(size_t)63;
#ifdef _WIN32
  void *p = _aligned_malloc(bytes, 64);
#else
  void *p = aligned_alloc(64, bytes);
#endif
  if (!p) abort();
  memset(p, 0, bytes);
  return p;
}
static void free64(void *p) {
#ifdef _WIN32
  _aligned_free(p);
#else
  free(p);
#endif
}

typedef struct {
  float *act[NN_MAX_LAYERS];   // layer outputs  [CHUNK][pad]
  float *g[NN_MAX_LAYERS];     // d loss / d layer output
  float *wt[NN_MAX_LAYERS];    // transposed weights, panels of 16 inputs, for passing gradients backwards
  float *zero;                 // zero "bias" for the backward affine
} NetScratch;

struct LearnScratch {
  float *x;
  NetScratch pi, vf;
};

static NetScratch net_scratch(const Nn *nn) {
  NetScratch s = {0};
  int widest = 0;
  for (int k = 0; k < nn->n; k++) {
    const NnLayer *l = &nn->l[k];
    s.act[k] = alloc64(sizeof(float) * CHUNK * l->pad);
    s.g[k] = alloc64(sizeof(float) * CHUNK * l->pad);
    if (k) s.wt[k] = alloc64(sizeof(float) * (size_t)l->in * l->pad);
    if (l->in > widest) widest = l->in;
  }
  s.zero = alloc64(sizeof(float) * nn_pad(widest));
  return s;
}
static void net_scratch_free(NetScratch *s) {
  for (int k = 0; k < NN_MAX_LAYERS; k++) {
    if (s->act[k]) free64(s->act[k]);
    if (s->g[k]) free64(s->g[k]);
    if (s->wt[k]) free64(s->wt[k]);
  }
  free64(s->zero);
}

LearnScratch *learn_scratch_new(const Nn *pi, const Nn *vf) {
  LearnScratch *s = alloc64(sizeof *s);
  s->x = alloc64(sizeof(float) * CHUNK * pi->l[0].in);
  s->pi = net_scratch(pi);
  s->vf = net_scratch(vf);
  return s;
}
void learn_scratch_free(LearnScratch *s) {
  net_scratch_free(&s->pi);
  net_scratch_free(&s->vf);
  free64(s->x);
  free64(s);
}

// Weights change once per optimiser step, so the transposed copies are rebuilt once per ppo_grad call.
static void transpose_weights(const Nn *nn, const float *params, NetScratch *s) {
  for (int k = 1; k < nn->n; k++) {
    const NnLayer *l = &nn->l[k];  // l->in is a multiple of 16 for k >= 1
    const float *w = params + l->w;
    for (int o = 0; o < l->pad; o++)
      for (int i = 0; i < l->in; i++)
        s->wt[k][((size_t)(i / NN_PANEL) * l->pad + o) * NN_PANEL + i % NN_PANEL] = w[nn_windex(l, i, o)];
  }
}

// dw[i][0..15] += sum_r x[r][i] * g[r][0..15], for mi inputs and one panel
static inline __attribute__((always_inline)) void grad_kernel(int mi, const float *restrict x, size_t xs,
                                                              const float *restrict g, size_t gs, int batch,
                                                              float *restrict dw) {
  nn_vf acc[NN_MR][NN_NV];
#pragma clang loop unroll(full)
  for (int i = 0; i < mi; i++)
#pragma clang loop unroll(full)
    for (int v = 0; v < NN_NV; v++) acc[i][v] = *(const nn_vf *)(dw + i * NN_PANEL + v * NN_VL);
  for (int r = 0; r < batch; r++, x += xs, g += gs) {
#pragma clang loop unroll(full)
    for (int i = 0; i < mi; i++) {
      float xi = x[i];
#pragma clang loop unroll(full)
      for (int v = 0; v < NN_NV; v++) acc[i][v] += xi * *(const nn_vf *)(g + v * NN_VL);
    }
  }
#pragma clang loop unroll(full)
  for (int i = 0; i < mi; i++)
#pragma clang loop unroll(full)
    for (int v = 0; v < NN_NV; v++) *(nn_vf *)(dw + i * NN_PANEL + v * NN_VL) = acc[i][v];
}

// Expects s->g[last] to hold d loss / d output. Adds to grad.
static void nn_backward(const Nn *nn, const float *x, int batch, NetScratch *s, float *grad) {
  for (int k = nn->n - 1; k >= 0; k--) {
    const NnLayer *l = &nn->l[k];
    const float *in = k ? s->act[k - 1] : x;
    const float *g = s->g[k];
    for (int p = 0; p < l->pad / NN_PANEL; p++) {
      float *dw = grad + l->w + (size_t)p * l->in * NN_PANEL;
      int i = 0;
      for (; i + NN_MR <= l->in; i += NN_MR)
        grad_kernel(NN_MR, in + i, l->in, g + p * NN_PANEL, l->pad, batch, dw + (size_t)i * NN_PANEL);
      for (; i < l->in; i++)
        grad_kernel(1, in + i, l->in, g + p * NN_PANEL, l->pad, batch, dw + (size_t)i * NN_PANEL);
    }
    float *db = grad + l->b;
    for (int r = 0; r < batch; r++)
      for (int o = 0; o < l->pad; o++) db[o] += g[(size_t)r * l->pad + o];
    if (k) {
      float *gp = s->g[k - 1];
      nn_affine(g, l->pad, batch, l->pad, l->in, s->wt[k], s->zero, gp);
      const float *a = s->act[k - 1];
      for (size_t j = 0; j < (size_t)batch * l->in; j++) gp[j] *= a[j] > 0.0f ? 1.0f : NN_LEAK;
    }
  }
}

void heads_logsoftmax(const Heads *h, const float *logits, uint32_t mask, float *out) {
  for (int k = 0; k < h->n; k++) {
    int o = h->off[k], n = h->size[k];
    float mx = -1e30f;
    for (int j = 0; j < n; j++)
      if ((mask >> (o + j) & 1) && logits[o + j] > mx) mx = logits[o + j];
    float sum = 0.0f;
    for (int j = 0; j < n; j++)
      if (mask >> (o + j) & 1) sum += expf(logits[o + j] - mx);
    float lse = mx + logf(sum);
    for (int j = 0; j < n; j++) out[o + j] = (mask >> (o + j) & 1) ? logits[o + j] - lse : -1e30f;
  }
}

void ppo_grad(LearnScratch *s, const Nn *pi, const float *p_pi, const Nn *vf, const float *p_vf, const Heads *heads,
              const PpoCfg *cfg, const PpoBatch *b, const uint32_t *idx, int n, float scale, float *grad_pi,
              float *grad_vf, PpoStats *st) {
  const int obs_dim = pi->l[0].in;
  const int pl = pi->n - 1, vl = vf->n - 1;
  const int ppad = pi->l[pl].pad, vpad = vf->l[vl].pad;
  transpose_weights(pi, p_pi, &s->pi);
  transpose_weights(vf, p_vf, &s->vf);

  for (int start = 0; start < n; start += CHUNK) {
    int m = n - start < CHUNK ? n - start : CHUNK;
    for (int r = 0; r < m; r++)
      memcpy(s->x + (size_t)r * obs_dim, b->obs + (size_t)idx[start + r] * obs_dim, sizeof(float) * obs_dim);
    nn_forward(pi, p_pi, s->x, obs_dim, m, s->pi.act);
    nn_forward(vf, p_vf, s->x, obs_dim, m, s->vf.act);
    memset(s->pi.g[pl], 0, sizeof(float) * (size_t)m * ppad);
    memset(s->vf.g[vl], 0, sizeof(float) * (size_t)m * vpad);

    for (int r = 0; r < m; r++) {
      uint32_t j = idx[start + r];
      const uint8_t *act = b->act + (size_t)j * heads->n;
      uint32_t mask = b->mask[j];
      float lp[LOGITS_MAX];
      heads_logsoftmax(heads, s->pi.act[pl] + (size_t)r * ppad, mask, lp);

      float logp = 0.0f;
      for (int k = 0; k < heads->n; k++) logp += lp[heads->off[k] + act[k]];
      float logratio = logp - b->logp[j];
      float ratio = expf(logratio);
      float adv = b->adv[j];
      float lo = 1.0f - cfg->clip, hi = 1.0f + cfg->clip;
      float clipped = ratio < lo ? lo : ratio > hi ? hi : ratio;
      float s1 = ratio * adv, s2 = clipped * adv;
      // d(-min(s1, s2))/d logp. When the clipped branch is the smaller one its gradient is zero.
      float dlogp = s1 <= s2 ? -adv * ratio : 0.0f;

      float *g = s->pi.g[pl] + (size_t)r * ppad;
      for (int k = 0; k < heads->n; k++) {
        int o = heads->off[k], sz = heads->size[k];
        float ent = 0.0f, prob[LOGITS_MAX];
        for (int q = 0; q < sz; q++) {
          prob[q] = (mask >> (o + q) & 1) ? expf(lp[o + q]) : 0.0f;
          if (prob[q] > 0.0f) ent -= prob[q] * lp[o + q];
        }
        for (int q = 0; q < sz; q++) {
          if (!(mask >> (o + q) & 1)) continue;
          float dpg = dlogp * ((q == act[k] ? 1.0f : 0.0f) - prob[q]);
          float dent = prob[q] > 0.0f ? -prob[q] * (lp[o + q] + ent) : 0.0f;
          g[o + q] = scale * (dpg - cfg->ent_coef[k] * dent);
        }
        st->entropy[k] += ent;
      }

      float v = s->vf.act[vl][(size_t)r * vpad];
      float dv = v - b->ret[j];
      s->vf.g[vl][(size_t)r * vpad] = scale * cfg->vf_coef * dv;

      st->pg_loss += -(s1 < s2 ? s1 : s2);
      st->v_loss += 0.5 * dv * dv;
      st->approx_kl += (ratio - 1.0f) - logratio;
      st->clip_frac += ratio < lo || ratio > hi;
      st->n += 1;
    }
    nn_backward(pi, s->x, m, &s->pi, grad_pi);
    nn_backward(vf, s->x, m, &s->vf, grad_vf);
  }
}

void adam_step(float *p, const float *g, float *m, float *v, size_t from, size_t to, const AdamCfg *c, int64_t t,
               float gs) {
  float b1 = c->beta1, b2 = c->beta2, eps = c->eps;
  float a1 = (float)(1.0 - pow(b1, (double)t)), a2 = (float)(1.0 - pow(b2, (double)t));
  float step = c->lr / a1, inv2 = 1.0f / a2;
  for (size_t i = from; i < to; i++) {
    float gi = g[i] * gs;
    m[i] = b1 * m[i] + (1.0f - b1) * gi;
    v[i] = b2 * v[i] + (1.0f - b2) * gi * gi;
    p[i] -= step * m[i] / (sqrtf(v[i] * inv2) + eps);
  }
}

static uint64_t splitmix(uint64_t *s) {
  uint64_t z = (*s += 0x9E3779B97F4A7C15ull);
  z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull;
  z = (z ^ (z >> 27)) * 0x94D049BB133111EBull;
  return z ^ (z >> 31);
}
static double gauss(uint64_t *s) {
  double u = ((splitmix(s) >> 11) + 1) * (1.0 / 9007199254740993.0), v = (splitmix(s) >> 11) * (1.0 / 9007199254740992.0);
  return sqrt(-2.0 * log(u)) * cos(6.283185307179586 * v);
}

void nn_init_orthogonal(const Nn *nn, float *params, float out_gain, uint64_t seed) {
  memset(params, 0, sizeof(float) * nn->n_params);
  for (int k = 0; k < nn->n; k++) {
    const NnLayer *l = &nn->l[k];
    int in = l->in, out = k + 1 < nn->n ? l->pad : l->out;
    // Orthonormalise the shorter side with Gram-Schmidt (run twice for accuracy).
    int rows = in < out ? in : out, cols = in < out ? out : in;
    double *q = malloc(sizeof(double) * (size_t)rows * cols);
    if (!q) abort();
    for (int r = 0; r < rows; r++) {
      double *v = q + (size_t)r * cols;
      for (int c = 0; c < cols; c++) v[c] = gauss(&seed);
      for (int pass = 0; pass < 2; pass++)
        for (int p = 0; p < r; p++) {
          const double *u = q + (size_t)p * cols;
          double d = 0;
          for (int c = 0; c < cols; c++) d += u[c] * v[c];
          for (int c = 0; c < cols; c++) v[c] -= d * u[c];
        }
      double len = 0;
      for (int c = 0; c < cols; c++) len += v[c] * v[c];
      len = 1.0 / sqrt(len);
      for (int c = 0; c < cols; c++) v[c] *= len;
    }
    double gain = k + 1 < nn->n ? sqrt(2.0) : out_gain;
    for (int i = 0; i < in; i++)
      for (int o = 0; o < out; o++)
        params[l->w + nn_windex(l, i, o)] = (float)(gain * (in < out ? q[(size_t)i * cols + o] : q[(size_t)o * cols + i]));
    free(q);
  }
}
