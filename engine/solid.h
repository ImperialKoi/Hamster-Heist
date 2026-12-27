// Static collision shapes. Every shape has rounded edges, like the bevelled models they stand for, so a ball rolls over
// an edge instead of snagging on it.
#pragma once
#include "hm.h"

typedef enum {
  SOLID_BOX,   // any orientation: books, rulers, ramps, blocks, the desk itself
  SOLID_CYL,   // upright cylinder: mugs, pots, coasters, tins. With radius and height 0 it is a ball of radius r
  SOLID_CAP,   // capsule between two points: pencils
  SOLID_RING,  // flat torus: rims of lids and plates
} SolidKind;

typedef struct {
  int kind;
  float bounce;   // launch speed when landed on (gumdrops), 0 = ordinary
  float r;        // rounding radius (capsule, ring: tube radius)
  v3 c;           // centre (capsule: one end)
  v3 ax, ay, az;  // box: unit axes. Capsule: ax = vector to the other end
  v3 h;           // box: half extents without the rounding. Cylinder: x = radius, z = half height, both without rounding.
                  // Ring: x = ring radius
} Solid;

static inline v3 to_local(const Solid *s, v3 p) {
  v3 d = sub(p, s->c);
  return V(dot(d, s->ax), dot(d, s->ay), dot(d, s->az));
}
static inline v3 to_world(const Solid *s, v3 q) {
  return V(s->ax.x * q.x + s->ay.x * q.y + s->az.x * q.z, s->ax.y * q.x + s->ay.y * q.y + s->az.y * q.z,
           s->ax.z * q.x + s->ay.z * q.y + s->az.z * q.z);
}

// How deep a sphere (centre p, radius rad) is inside the solid. > 0 means overlap, and *n is then the unit direction
// that pushes the sphere out. Returns a value <= 0 when apart (not a distance).
static inline float solid_hit(const Solid *s, v3 p, float rad, v3 *n) {
  float R = rad + s->r;
  v3 e;  // from the closest point of the core shape to the sphere centre
  switch (s->kind) {
    case SOLID_BOX: {
      v3 q = to_local(s, p);
      v3 k = V(hm_clamp(q.x, -s->h.x, s->h.x), hm_clamp(q.y, -s->h.y, s->h.y), hm_clamp(q.z, -s->h.z, s->h.z));
      v3 d = sub(q, k);
      float d2 = dot(d, d);
      if (d2 >= R * R) return 0.0f;
      if (d2 > 1e-10f) {
        float l = hm_sqrt(d2);
        *n = to_world(s, mul(d, 1.0f / l));
        return R - l;
      }
      // Centre inside the core box: leave through the nearest face, the top winning ties.
      float px = s->h.x - hm_abs(q.x), py = s->h.y - hm_abs(q.y), pz = s->h.z - hm_abs(q.z);
      if (pz <= px && pz <= py) { *n = q.z >= 0 ? s->az : mul(s->az, -1.0f); return R + pz; }
      if (px <= py) { *n = q.x >= 0 ? s->ax : mul(s->ax, -1.0f); return R + px; }
      *n = q.y >= 0 ? s->ay : mul(s->ay, -1.0f);
      return R + py;
    }
    case SOLID_CYL: {
      v3 q = sub(p, s->c);
      float l2 = q.x * q.x + q.y * q.y, kz = hm_clamp(q.z, -s->h.z, s->h.z);
      float l = 0.0f, dl = 0.0f;
      if (l2 > s->h.x * s->h.x) { l = hm_sqrt(l2); dl = l - s->h.x; }
      float dz = q.z - kz, d2 = dl * dl + dz * dz;
      if (d2 >= R * R) return 0.0f;
      if (d2 > 1e-10f) {
        float d = hm_sqrt(d2), i = 1.0f / d, k = dl > 0.0f ? dl * i / l : 0.0f;
        *n = V(q.x * k, q.y * k, dz * i);
        return R - d;
      }
      float side = s->h.x - hm_sqrt(l2), pz = s->h.z - hm_abs(q.z);
      if (pz <= side || l2 < 1e-10f) { *n = V(0, 0, q.z >= 0 ? 1.0f : -1.0f); return R + pz; }
      float i = 1.0f / hm_sqrt(l2);
      *n = V(q.x * i, q.y * i, 0);
      return R + side;
    }
    case SOLID_CAP: {
      v3 q = sub(p, s->c);
      float t = hm_clamp(dot(q, s->ax) / dot(s->ax, s->ax), 0.0f, 1.0f);
      e = sub(q, mul(s->ax, t));
      break;
    }
    default: {  // SOLID_RING
      v3 q = sub(p, s->c);
      float l2 = q.x * q.x + q.y * q.y;
      if (l2 < 1e-10f) return 0.0f;
      float k = s->h.x / hm_sqrt(l2);
      e = V(q.x - q.x * k, q.y - q.y * k, q.z);
      break;
    }
  }
  float d2 = dot(e, e);
  if (d2 >= R * R || d2 < 1e-10f) return 0.0f;
  float l = hm_sqrt(d2);
  *n = mul(e, 1.0f / l);
  return R - l;
}

// Height of the solid's surface above/below (x, y), or -1000 when the vertical line misses it. Rounding is ignored at
// the outer edges (the sharp outline is used), which is what seeds and the AI's height map want.
#define NO_TOP (-1000.0f)
static inline float solid_top(const Solid *s, float x, float y) {
  switch (s->kind) {
    case SOLID_BOX: {
      // Clip the vertical line against the three slabs of the box.
      float t0 = -1000.0f, t1 = 1000.0f;
      v3 o = V(x - s->c.x, y - s->c.y, 0.0f);
      const v3 *a[3] = {&s->ax, &s->ay, &s->az};
      float h[3] = {s->h.x + s->r, s->h.y + s->r, s->h.z + s->r};
      for (int i = 0; i < 3; i++) {
        float od = dot(o, *a[i]), dz = a[i]->z;
        if (hm_abs(dz) < 1e-6f) {
          if (hm_abs(od) > h[i]) return NO_TOP;
        } else {
          float u = (-h[i] - od) / dz, v = (h[i] - od) / dz;
          if (u > v) { float w = u; u = v; v = w; }
          t0 = hm_max(t0, u);
          t1 = hm_min(t1, v);
          if (t0 > t1) return NO_TOP;
        }
      }
      return s->c.z + t1;
    }
    case SOLID_CYL: {
      float dx = x - s->c.x, dy = y - s->c.y, R = s->h.x + s->r;
      return dx * dx + dy * dy <= R * R ? s->c.z + s->h.z + s->r : NO_TOP;
    }
    case SOLID_CAP: {
      float ex = s->ax.x, ey = s->ax.y, dx = x - s->c.x, dy = y - s->c.y;
      float t = hm_clamp((dx * ex + dy * ey) / (ex * ex + ey * ey), 0.0f, 1.0f);
      dx -= ex * t;
      dy -= ey * t;
      float d2 = dx * dx + dy * dy;
      return d2 <= s->r * s->r ? s->c.z + s->ax.z * t + hm_sqrt(s->r * s->r - d2) : NO_TOP;
    }
    default: {
      float dx = x - s->c.x, dy = y - s->c.y, d = len2d(dx, dy) - s->h.x;
      return d * d <= s->r * s->r ? s->c.z + hm_sqrt(s->r * s->r - d * d) : NO_TOP;
    }
  }
}
