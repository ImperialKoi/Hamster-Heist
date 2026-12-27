// Exposes the learning code to tests/test_learn.py through ctypes.
#include "../trainer/learn.c"
#define API __declspec(dllexport)
static Nn g_pi, g_vf;
static Heads g_h;
static LearnScratch *g_s;
API void t_setup(const int *pi_sizes, int pi_n, const int *vf_sizes, int vf_n, const int *heads, int nh) {
  g_pi = nn_make(pi_sizes, pi_n);
  g_vf = nn_make(vf_sizes, vf_n);
  g_h.n = nh; g_h.logits = 0;
  for (int i = 0; i < nh; i++) { g_h.size[i] = heads[i]; g_h.off[i] = g_h.logits; g_h.logits += heads[i]; }
  g_s = learn_scratch_new(&g_pi, &g_vf);
}
static const Nn *net(int w) { return w ? &g_vf : &g_pi; }
API long long t_nparams(int w) { return (long long)net(w)->n_params; }
API long long t_windex(int w, int k, int i, int o) { const NnLayer *l = &net(w)->l[k]; return (long long)(l->w + nn_windex(l, i, o)); }
API long long t_bindex(int w, int k, int o) { return (long long)(net(w)->l[k].b + o); }
API int t_pad(int w, int k) { return net(w)->l[k].pad; }
API void t_init(int w, float *p, float gain, unsigned long long seed) { nn_init_orthogonal(net(w), p, gain, seed); }
API void t_forward(int w, const float *p, const float *x, int n, float *out) {
  NetScratch *s = w ? &g_s->vf : &g_s->pi; const Nn *nn = net(w); int L = nn->n - 1;
  for (int a = 0; a < n; a += CHUNK) {
    int m = n - a < CHUNK ? n - a : CHUNK;
    nn_forward(nn, p, x + (size_t)a * nn->l[0].in, nn->l[0].in, m, s->act);
    memcpy(out + (size_t)a * nn->l[L].pad, s->act[L], sizeof(float) * (size_t)m * nn->l[L].pad);
  }
}
API void t_grad(const float *ppi, const float *pvf, float clip, float vfc, const float *ent, const float *obs, const uint8_t *act,
                const uint32_t *mask, const float *logp, const float *adv, const float *ret, const uint32_t *idx, int n, float *gpi, float *gvf, double *stats) {
  PpoCfg c = {.clip = clip, .vf_coef = vfc}; for (int i = 0; i < g_h.n; i++) c.ent_coef[i] = ent[i];
  PpoBatch b = {obs, act, mask, logp, adv, ret}; PpoStats st = {0};
  ppo_grad(g_s, &g_pi, ppi, &g_vf, pvf, &g_h, &c, &b, idx, n, 1.0f / n, gpi, gvf, &st);
  stats[0] = st.pg_loss / st.n; stats[1] = st.v_loss / st.n; stats[2] = st.approx_kl / st.n; stats[3] = st.clip_frac / st.n;
  for (int i = 0; i < g_h.n; i++) stats[4 + i] = st.entropy[i] / st.n;
}
API void t_adam(float *p, const float *g, float *m, float *v, int n, float lr, long long t) {
  AdamCfg c = {lr, 0.9f, 0.999f, 1e-5f}; adam_step(p, g, m, v, 0, (size_t)n, &c, t, 1.0f);
}
