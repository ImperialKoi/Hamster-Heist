// Hamster Heist: the game rules and physics. No rendering, no AI, no allocation, no libm.
// See hm.h for what keeps this bit-identical on every platform.
#pragma once
#include <stdbool.h>
#include <stdint.h>

#include "solid.h"

// ---------------------------------------------------------------------------------------------------------------- rules
// Units: 1 = one ball diameter. Times in ticks (60 per second) unless a name says otherwise.
#define TICK_HZ 60
#define DT (1.0f / 60.0f)
#define STEP_TICKS 5            // the AI decides every 5 ticks, 12 times a second
#define BALL_R 0.5f

#define ROLL_ACCEL 16.0f        // with ROLL_DRAG this gives a top speed of 9 units/s
#define ROLL_DRAG 1.78f         // per second; time constant 0.56 s
#define AIR_CONTROL 0.35f       // in the air you steer and speed up this much more slowly, with the same top speed
#define BOING_KEEP 0.6f         // gumdrops are sticky: they take some of your sideways speed
#define GRAVITY 25.0f
#define JUMP_V 8.0f             // 1.28 high, 0.64 s
#define COYOTE 5                // you can still jump this long after leaving the ground
#define JUMP_LOCK 12
#define WALL_BOUNCE 0.45f

// A dash: the hamster revs up (everyone can see it coming), shoots off in a straight line, then skids to a normal speed.
// Over a distance it is no faster than rolling. It is for ramming, dodging, kicking the walnut and crossing gaps.
#define DASH_REV 15
#define DASH_GO 15
#define DASH_SKID 8
#define DASH_SPEED 16.0f        // 4 units in DASH_GO ticks, a little less with full cheeks
#define DASH_EXIT 0.55f         // speed after the skid, as a share of top speed: a dash that misses leaves you open
#define DASH_COOLDOWN 180       // from the press

// Cheeks and pantry. A seed weighs 1, a berry 2.
#define CHEEKS 8                // room in the cheeks, by weight
#define BERRY_WEIGHT 2
#define SLOW_PER_WEIGHT 0.04f   // full cheeks: 32 % less acceleration and top speed
#define STORE_TICKS 6           // one item every 0.1 s while you are in your nest
#define RAID_LEAD 250           // lead by this much (5 seeds' worth) and your nest pops open, until the pantries are level
#define RAID_TICKS 24           // in an open nest the rival takes 1 weight every 0.4 s, berries first

// The walnut: too big to carry, push it home.
#define NUT_R 0.7f
#define NUT_MASS 1.5f
#define NUT_DRAG 0.9f
#define NUT_BOUNCE 0.4f
#define NUT_KICK 4.0f           // extra speed when dashed into
#define NUT_BACK 240            // ticks until the next one appears
#define NUT_BEAN 7.0f           // a walnut this fast hits like a dash

// Rolling into each other only bumps. A dash makes the other one drop half of what it carries. Two dashes cancel out.
#define BALL_BOUNCE 0.7f
#define HIT_KNOCK 9.0f          // speed after being hit
#define HIT_LIFT 3.0f
#define HIT_RECOIL 3.0f
#define HIT_STUN 21

#define SPILL_NEAR 1.5f
#define SPILL_FAR 4.5f
#define SPILL_FLIGHT 30         // spilled seeds can be picked up when they land
#define RESPAWN 90
#define GRAB_R 1.0f             // distance from ball centre at which a seed is picked up

// The cat goes for whoever carries the most. It strikes where that hamster is heading: rolling on gets you hit, braking
// or turning saves you.
#define CAT_FIRST 1200
#define CAT_REST_START 900      // it gets livelier through the night: 15 s between swats at first, 7 s near sunrise
#define CAT_REST_END 420
#define CAT_AIM 72              // the paw hovers over its target
#define CAT_LOCK 66             // the shadow stands still where the target will be when the paw comes down
#define CAT_R 1.8f
#define CAT_STUN 48

#define OVERTIME_SECONDS 30
#define SEED_BACK 60            // ticks between drops of new seeds
#define SEED_FALL 60            // you see the shadow of a drop this long before it lands
#define BERRY_BACK 300          // a picked berry grows back elsewhere after 5 s

// ----------------------------------------------------------------------------------------------------------------- maps
typedef enum { MAP_BOARD, MAP_COASTERS, MAP_TRAY, MAP_SHELF, MAP_NUTBALL, MAP_SILL, MAP_TIN, MAP_DESK, MAP_COUNT } MapId;
#define MAX_PERCHES 8

typedef struct {
  const char *name;
  float x0, y0, x1, y1, kill_z;  // playing area; balls below kill_z are gone
  const Solid *solids;
  int n_solids;
  const float (*zones)[4];       // rectangles x0, y0, x1, y1 where seeds appear
  int n_zones;
  const float (*perches)[2];     // x, y of the high or far places where berries grow
  int n_perches;
  v3 nest[2];
  float nest_r;
  v3 start[2];
  v3 nut;                        // where the walnut appears
  float nut_spread;              // up to this far off in y, at random (practice map only)
  int mirror;                    // left and right halves are mirror images
} MapDef;

// Tables worked out once per map by worlds_init().
#define G 0.5f                   // grid spacing of the tables below
#define GW_MAX 96
#define GH_MAX 64
#define CELL_MAX 14
#define FAR 65535
typedef struct {
  const MapDef *def;
  int gw, gh;                                // grid size
  float gx, gy;                              // corner of the grid
  uint8_t cell_n[GH_MAX / 2][GW_MAX / 2];    // solids near each 1x1 cell
  uint8_t cell[GH_MAX / 2][GW_MAX / 2][CELL_MAX];
  float top[GH_MAX][GW_MAX];                 // surface height, NO_TOP over the void
  uint8_t can[GH_MAX][GW_MAX];               // a seed may lie here (flat, reachable, clear of props)
  uint16_t near_can[GH_MAX][GW_MAX];         // closest such grid point, y * GW_MAX + x
  uint16_t spots[GH_MAX * GW_MAX];           // the ones inside seed zones, where new seeds appear
  int n_spots;
  uint8_t boing[GH_MAX][GW_MAX];             // on a gumdrop
  uint8_t stand[GH_MAX][GW_MAX];             // a ball can rest here touching only the floor
  uint16_t home[2][GH_MAX][GW_MAX];          // travel distance to each nest in 1/8 units, FAR if there is no way
  uint16_t climb[MAX_PERCHES][GH_MAX][GW_MAX];  // the same to each perch
  v3 perch[MAX_PERCHES];
  v3 gum[8];                                 // where the gumdrops are
  int n_gums;
} World;
extern World WORLDS[MAP_COUNT];
void worlds_init(void);

static inline int grid_x(const World *w, float x) {
  int i = hm_floor((x - w->gx) / G + 0.5f);
  return i < 0 ? 0 : i >= w->gw ? w->gw - 1 : i;
}
static inline int grid_y(const World *w, float y) {
  int i = hm_floor((y - w->gy) / G + 0.5f);
  return i < 0 ? 0 : i >= w->gh ? w->gh - 1 : i;
}
static inline float top_at(const World *w, float x, float y) {  // NO_TOP outside the grid
  int i = hm_floor((x - w->gx) / G + 0.5f), j = hm_floor((y - w->gy) / G + 0.5f);
  return i < 0 || j < 0 || i >= w->gw || j >= w->gh ? NO_TOP : w->top[j][i];
}

// --------------------------------------------------------------------------------------------------------------- stages
typedef enum { SEED, BERRY, NUT, KINDS } Kind;

#define ST_TOUCH 1      // things count the moment you touch them (no nest)
#define ST_SINGLE 2     // seeds appear one after another
#define ST_CAT 4
#define ST_RAID 8
#define ST_OVERTIME 16
typedef struct {
  const char *name;
  uint8_t map, players, flags;
  uint8_t need[KINDS];  // the shopping list. The round ends as soon as someone has all of it
  uint8_t lying[KINDS]; // how many of each lie around at once
  uint8_t clump;        // seeds land in heaps of this many: something to race for
  uint16_t seconds;     // until sunrise
} StageDef;
#define STAGE_COUNT 8
extern const StageDef STAGES[STAGE_COUNT];

// ---------------------------------------------------------------------------------------------------------------- state
// Input for one tick: the low byte is the direction in 1/256 turns counter-clockwise from +x, then three flags.
#define IN_ANGLE 255
#define IN_MOVE 256
#define IN_JUMP 512
#define IN_DASH 1024
extern const float DIR_X[17], DIR_Y[17];  // the AI and the bots choose from 0 = none, 1..16 = (d - 1) / 16 turns
static inline uint32_t in_dir(int d) { return d ? IN_MOVE | (uint32_t)(d - 1) * 16 : 0; }

typedef struct {
  v3 p, v, ground;            // position, velocity, ground normal
  int16_t on_ground;          // ticks of coyote time left, COYOTE while touching the ground
  float face_x, face_y;       // where the hamster looks: last direction steered, fixed during a dash
  int16_t jump_lock, stun, respawn;
  int16_t dash_t, dash_cd;    // dash_t runs from DASH_REV + DASH_GO + DASH_SKID to 0
  int16_t cheeks[2];          // seeds, berries
  int16_t stored[KINDS];      // the pantry
  int16_t in_nest, store_t;   // in_nest: 1 own nest, 2 the rival's
  int16_t raid_t;
  int16_t open;               // our nest is open for raiders
  int16_t last_hit;           // ticks since the rival last rammed us (for crediting falls)
} Ball;
static inline bool revving(const Ball *b) { return b->dash_t > DASH_GO + DASH_SKID; }
static inline bool dashing(const Ball *b) { return b->dash_t > DASH_SKID && b->dash_t <= DASH_GO + DASH_SKID; }

typedef struct {
  v3 p, from;                 // where it lies, where it flew from
  int16_t kind;               // 0 = free slot, otherwise Kind + 1
  int16_t wake;               // ticks until it lands and can be picked up
  int16_t perch;              // berries growing on perch - 1, 0 = lying loose
} Item;
#define MAX_ITEMS 48
#define HEAP_MAX 4

typedef struct {
  v3 p, v;
  int16_t live;               // in play
  int16_t back;               // ticks until it returns
  int16_t last;               // who touched it last, -1 = nobody
  int16_t on_ground;
} Nut;

typedef enum { CAT_REST, CAT_AIMING, CAT_LOCKED } CatPhase;
typedef enum { G_PLAY, G_OVERTIME, G_DONE } GamePhase;

typedef enum {
  EV_NONE, EV_JUMP, EV_LAND, EV_BOING, EV_REV, EV_DASH, EV_GRAB, EV_STORE, EV_PART_DONE, EV_FULL, EV_BUMP, EV_RAM, EV_CLASH, EV_SPILL, EV_OPEN, EV_RAID, EV_FALL,
  EV_RESPAWN, EV_WALL, EV_NUT_HIT, EV_NUT_HOME, EV_NUT_FALL, EV_NUT_NEW, EV_CAT_AIM, EV_CAT_LOCK, EV_CAT_SLAM, EV_CAT_HIT, EV_OVERTIME, EV_END,
} EventType;
typedef struct {
  int16_t type, who, n;       // who: 0, 1 or -1. n: Kind, count, or strength * 10
  v3 p;
} Event;
#define MAX_EVENTS 48

// Running totals per player. The trainer turns differences of these into rewards, the game shows them after a match.
typedef struct {
  int32_t grabbed[2], stored[KINDS], spilled, stolen, raided, falls, knockoffs, rams, rammed, cat_hits, nut_hits, jumps, dashes, best_haul;
} Totals;

typedef struct {
  const World *w;
  const StageDef *st;
  Rng rng, drops;             // drops decides only where new seeds and berries appear: same seed, same drops, whoever plays
  int32_t tick, end_tick;
  int16_t phase, winner;      // winner: 0, 1, or -1 for a draw / not over / nobody finished
  Ball b[2];
  Item item[MAX_ITEMS];
  Nut nut;
  int16_t n_players, seed_t, berry_t, last_perch, haul[2];
  int32_t n_drops;
  v3 heap[HEAP_MAX], recent[3];  // the last heap dropped (a duel gets every heap twice, mirrored), and the last centres
  int16_t cat_phase, cat_t, cat_target;
  v3 cat_p;
  Totals tot[2];
  Event ev[MAX_EVENTS];
  int32_t n_ev;
} Game;

void game_init(Game *g, int stage, uint64_t seed);
void game_tick(Game *g, uint32_t in0, uint32_t in1);  // no effect once phase is G_DONE
uint64_t game_hash(const Game *g);

static inline int game_seconds_left(const Game *g) { return (g->end_tick - g->tick + TICK_HZ - 1) / TICK_HZ; }
static inline int weight(const Ball *b) { return b->cheeks[SEED] + BERRY_WEIGHT * b->cheeks[BERRY]; }
// How full a pantry is: 1000 for every completed part of the list.
int fullness(const Game *g, int i);
// Can hamster i still use one more of this (for its list, not counting room in the cheeks)?
bool needs(const Game *g, int i, int kind);
