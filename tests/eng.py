"""ctypes access to the engine test DLL, shared by the test scripts. The structs mirror engine/sim.h field by field."""
import ctypes as C, os
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
L = C.CDLL(os.path.join(ROOT, "build", "engine_test.dll"))

SEED, BERRY, NUT = 0, 1, 2
MOVE, JUMP, DASH, COYOTE = 256, 512, 1024, 5
def DIR(d): return MOVE | (d - 1) * 16 if d else 0  # 0 = none, 1..16 = (d - 1) / 16 turns from +x
MAPS = ["board", "coasters", "tray", "shelf", "nutball", "sill", "tin", "desk"]
STAGES = ["roll", "edges", "stash", "climb", "nutball", "cat", "rival", "desk"]
BOTS = ["idle", "rookie", "forager", "bully", "raider"]
EV = "NONE JUMP LAND BOING REV DASH GRAB STORE PART_DONE FULL BUMP RAM CLASH SPILL OPEN RAID FALL RESPAWN WALL NUT_HIT NUT_HOME NUT_FALL NUT_NEW CAT_AIM CAT_LOCK CAT_SLAM CAT_HIT OVERTIME END".split()
TOT = "grab_seed grab_berry store_seed store_berry store_nut spilled stolen raided falls knockoffs rams rammed cat_hits nut_hits jumps dashes best_haul".split()


def _struct(name, text):
    """'f a b; h c[2]' -> a ctypes struct. f float, h int16, i int32, q uint64, V v3."""
    T = {"f": C.c_float, "h": C.c_int16, "i": C.c_int32, "q": C.c_uint64, "p": C.c_void_p, **_struct.known}
    fields = []
    for part in text.split(";"):
        t, *names = part.split()
        for n in names:
            n, _, k = n.partition("["); fields.append((n, T[t] * int(k[:-1]) if k else T[t]))
    _struct.known[name] = s = type(name, (C.Structure,), {"_fields_": fields})
    return s


_struct.known = {}
V3 = _struct("V", "f x y z")
Ball = _struct("Ball", "V p v ground; h on_ground; f face_x face_y; h jump_lock stun respawn dash_t dash_cd cheeks[2] stored[3] in_nest store_t raid_t open last_hit")
Item = _struct("Item", "V p from_; h kind wake perch")
Nut = _struct("Nut", "V p v; h live back last on_ground")
Event = _struct("Event", "h type who n; V p")
Totals = _struct("Totals", "i " + " ".join(TOT))
State = _struct("State", "p w st; q rng_s rng_inc drops_s drops_inc; i tick end_tick; h phase winner; Ball b[2]; Item item[48]; Nut nut; h n_players seed_t berry_t last_perch haul[2]; i n_drops; V heap[4] recent[3]; h cat_phase cat_t cat_target; V cat_p; Totals tot[2]; Event ev[48]; i n_ev")

for f, res, args in (("e_new", C.POINTER(State), [C.c_int, C.c_ulonglong]), ("e_free", None, [C.c_void_p]), ("e_tick", None, [C.c_void_p, C.c_uint, C.c_uint]),
                     ("e_hash", C.c_ulonglong, [C.c_void_p]), ("e_grid", C.c_int, [C.c_int, C.c_int] + [C.c_void_p] * 4), ("e_weight", C.c_int, [C.c_void_p, C.c_int]),
                     ("e_fullness", C.c_int, [C.c_void_p, C.c_int]), ("e_perches", C.c_int, [C.c_int, C.c_void_p]),
                     ("e_matches", None, [C.c_int] * 4 + [C.c_ulonglong, C.c_void_p]), ("e_speed", C.c_double, [C.c_int, C.c_int]),
                     ("e_fuzz", C.c_int, [C.c_int, C.c_int, C.c_ulonglong, C.c_void_p, C.c_void_p])):
    getattr(L, f).restype = res; getattr(L, f).argtypes = args
assert L.e_size() == C.sizeof(State), f"tests/eng.py is out of step with engine/sim.h: {L.e_size()} != {C.sizeof(State)}"
assert L.e_totals_size() == len(TOT)
L.e_init()


def grid(m, what):
    """0 height, 1 seed can lie here, 2/3 distance home, 4+ distance to perch. Returns array, x and y of its corner."""
    out = np.zeros(64 * 96, np.float32); gw, gx, gy = C.c_int(), C.c_float(), C.c_float()
    gh = L.e_grid(m, what, out.ctypes.data, C.addressof(gw), C.addressof(gx), C.addressof(gy))
    return out[: gh * gw.value].reshape(gh, gw.value), gx.value, gy.value


def perches(m):
    o = np.zeros(24, np.float32); n = L.e_perches(m, o.ctypes.data)
    return o[: 3 * n].reshape(n, 3)


class Game:
    """g.s is the live C struct: read or write any field."""
    def __init__(self, stage, seed=1): self.ptr = L.e_new(stage, seed); self.s = self.ptr.contents
    def __del__(self): L.e_free(self.ptr)
    def tick(self, a=0, b=0, n=1):
        """Runs n ticks holding the same buttons. Returns the events as (name, who, n)."""
        ev, s = [], self.s
        for _ in range(n):
            L.e_tick(self.ptr, a, b)
            if s.n_ev: ev += [(EV[e.type], e.who, e.n) for e in s.ev[: s.n_ev]]
        return ev
    def place(self, i, x, y, z=0.52, vx=0, vy=0, vz=0, seeds=0, berries=0):
        b = self.s.b[i]; b.p = V3(x, y, z); b.v = V3(vx, vy, vz); b.cheeks[0], b.cheeks[1] = seeds, berries
        b.respawn = b.stun = b.dash_t = b.dash_cd = b.jump_lock = b.on_ground = 0
    def clear(self):
        """Removes all items and stops new ones for a while."""
        for it in self.s.item: it.kind = it.perch = 0
        self.s.seed_t = self.s.berry_t = 30000
    def put(self, slot, kind, x, y, z=0.0): it = self.s.item[slot]; it.p = V3(x, y, z); it.kind = kind + 1; it.wake = it.perch = 0
    def weight(self, i=0): return L.e_weight(self.ptr, i)
    def fullness(self, i=0): return L.e_fullness(self.ptr, i)
    @property
    def hash(self): return L.e_hash(self.ptr)


def matches(stage, a, b, n=200, seed=1):
    out = np.zeros((n, 64), np.int32); L.e_matches(stage, a, b, n, seed, out.ctypes.data)
    return out
