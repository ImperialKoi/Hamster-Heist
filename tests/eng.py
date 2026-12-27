"""ctypes access to the engine test DLL, shared by the test scripts."""
import ctypes as C, os
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
L = C.CDLL(os.path.join(ROOT, "build", "engine_test.dll"))
L.e_new.restype = C.c_void_p; L.e_new.argtypes = [C.c_int, C.c_ulonglong]
L.e_free.argtypes = [C.c_void_p]; L.e_tick.argtypes = [C.c_void_p, C.c_uint, C.c_uint]
L.e_hash.restype = C.c_ulonglong; L.e_hash.argtypes = [C.c_void_p]
L.e_state.argtypes = [C.c_void_p, C.c_void_p]; L.e_events.argtypes = [C.c_void_p, C.c_void_p]
L.e_place.argtypes = [C.c_void_p, C.c_int] + [C.c_float] * 6 + [C.c_int]
L.e_nut.argtypes = [C.c_void_p, C.c_float, C.c_float, C.c_void_p]; L.e_clear.argtypes = [C.c_void_p]
L.e_grid.argtypes = [C.c_int, C.c_int, C.c_void_p, C.c_void_p, C.c_void_p, C.c_void_p]
L.e_matches.argtypes = [C.c_int, C.c_int, C.c_int, C.c_int, C.c_ulonglong, C.c_void_p]
L.e_init()
MAPS = ["board", "coasters", "tray", "shelf", "nutball", "sill", "tin", "desk"]
STAGES = ["roll", "edges", "stash", "climb", "nutball", "cat", "rival", "desk"]
BOTS = ["idle", "rookie", "forager", "bully", "raider"]
EV = "NONE JUMP LAND BOING DASH GRAB STORE PART_DONE FULL BUMP RAM SPILL RAID FALL RESPAWN WALL NUT_HIT NUT_HOME NUT_FALL NUT_NEW CAT_AIM CAT_LOCK CAT_SLAM CAT_HIT OVERTIME END".split()
JUMP, DASH = 32, 64
TOT = "grab_seed grab_berry store_seed store_berry store_nut spilled stolen raided falls knockoffs rams rammed cat_hits nut_hits jumps dashes best_haul".split()
assert L.e_totals_size() == len(TOT)


def grid(m, what):
    out = np.zeros(64 * 96, np.float32); gw, gx, gy = C.c_int(), C.c_float(), C.c_float()
    gh = L.e_grid(m, what, out.ctypes.data, C.addressof(gw), C.addressof(gx), C.addressof(gy))
    return out[: gh * gw.value].reshape(gh, gw.value), gx.value, gy.value


class Game:
    def __init__(self, stage, seed=1): self.g = L.e_new(stage, seed); self.buf = np.zeros(27, np.float32); self.eb = np.zeros(160, np.int32); self.nb = np.zeros(6, np.float32)
    def __del__(self): L.e_free(self.g)
    def tick(self, a=0, b=0, n=1):
        ev = []
        for _ in range(n):
            L.e_tick(self.g, a, b); k = L.e_events(self.g, self.eb.ctypes.data); ev += [(EV[t], int(w), int(x)) for t, w, x in self.eb[: 3 * k].reshape(-1, 3)]
        return ev
    def place(self, i, x, y, z, vx=0, vy=0, vz=0, seeds=0): L.e_place(self.g, i, x, y, z, vx, vy, vz, seeds)
    def ball(self, i=0):
        L.e_state(self.g, self.buf.ctypes.data); s = self.buf[3 + 12 * i: 15 + 12 * i]
        return dict(zip("x y z vx vy vz load full respawn ground stun dash_cd".split(), s.tolist()))
    def nut(self, x=-99, y=0): L.e_nut(self.g, x, y, self.nb.ctypes.data); return dict(zip("x y z vx vy live".split(), self.nb.tolist()))
    def clear(self): L.e_clear(self.g)
    @property
    def hash(self): return L.e_hash(self.g)


def matches(stage, a, b, n=200, seed=1):
    out = np.zeros((n, 64), np.int32); L.e_matches(stage, a, b, n, seed, out.ctypes.data)
    return out
