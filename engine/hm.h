// Maths and random numbers for the simulation.
//
// DETERMINISM: a replay must play back bit for bit on x86, ARM and WebAssembly. That holds only if the simulation uses
// nothing but + - * / sqrt and comparisons on floats, is compiled with -ffp-contract=off (Clang fuses multiply-adds by
// default, and only some CPUs have them), and never calls libm. sinf/cosf/expf differ between platforms: use hm_sincos.
#pragma once
#include <stdint.h>

typedef struct { float x, y, z; } v3;

static inline v3 V(float x, float y, float z) { return (v3){x, y, z}; }
static inline v3 add(v3 a, v3 b) { return V(a.x + b.x, a.y + b.y, a.z + b.z); }
static inline v3 sub(v3 a, v3 b) { return V(a.x - b.x, a.y - b.y, a.z - b.z); }
static inline v3 mul(v3 a, float s) { return V(a.x * s, a.y * s, a.z * s); }
static inline float dot(v3 a, v3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static inline float hm_sqrt(float x) { return __builtin_sqrtf(x); }
static inline float hm_abs(float x) { return x < 0 ? -x : x; }
static inline float hm_min(float a, float b) { return a < b ? a : b; }
static inline float hm_max(float a, float b) { return a > b ? a : b; }
static inline float hm_clamp(float x, float lo, float hi) { return x < lo ? lo : x > hi ? hi : x; }
static inline float len(v3 a) { return hm_sqrt(dot(a, a)); }
static inline float len2d(float x, float y) { return hm_sqrt(x * x + y * y); }
// floor to int for |x| < 2^30; float -> int casts truncate identically everywhere inside the int range
static inline int hm_floor(float x) { int i = (int)x; return i - ((float)i > x); }

// sin and cos of t turns (t = 1 is a full circle), |error| < 1e-6
static inline void hm_sincos(float t, float *s, float *c) {
  t -= (float)hm_floor(t);
  int q = (int)(t * 4.0f);
  float a = (t - (float)q * 0.25f) * 6.283185307f;  // 0 .. pi/2
  float a2 = a * a;
  float sn = a * (1.0f + a2 * (-1.6666667e-1f + a2 * (8.3333333e-3f + a2 * (-1.9841270e-4f + a2 * (2.7557319e-6f + a2 * -2.5052108e-8f)))));
  float cs = 1.0f + a2 * (-0.5f + a2 * (4.1666667e-2f + a2 * (-1.3888889e-3f + a2 * (2.4801587e-5f + a2 * (-2.7557319e-7f + a2 * 2.0876757e-9f)))));
  switch (q & 3) {
    case 0: *s = sn; *c = cs; break;
    case 1: *s = cs; *c = -sn; break;
    case 2: *s = -sn; *c = -cs; break;
    default: *s = -cs; *c = sn; break;
  }
}

// PCG32. Integer only, so identical everywhere.
typedef struct { uint64_t s, inc; } Rng;
static inline uint32_t rng_u32(Rng *r) {
  uint64_t o = r->s;
  r->s = o * 6364136223846793005ull + r->inc;
  uint32_t x = (uint32_t)(((o >> 18) ^ o) >> 27), rot = (uint32_t)(o >> 59);
  return (x >> rot) | (x << ((32 - rot) & 31));
}
static inline Rng rng_make(uint64_t seed, uint64_t stream) {
  Rng r = {0, (stream << 1) | 1};
  rng_u32(&r);
  r.s += seed;
  rng_u32(&r);
  return r;
}
static inline float rng_f(Rng *r) { return (float)(rng_u32(r) >> 8) * (1.0f / 16777216.0f); }  // [0, 1)
static inline float rng_range(Rng *r, float lo, float hi) { return lo + (hi - lo) * rng_f(r); }
static inline int rng_int(Rng *r, int n) { return (int)(((uint64_t)rng_u32(r) * (uint32_t)n) >> 32); }  // 0 .. n-1
