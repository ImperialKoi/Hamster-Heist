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
#define AIR_CONTROL 0.35f
#define AIR_DRAG 0.15f
#define GRAVITY 25.0f
#define JUMP_V 8.0f             // 1.28 high, 0.64 s
#define COYOTE 5                // you can still jump this long after leaving the ground
#define JUMP_LOCK 12
#define WALL_BOUNCE 0.45f

#define DASH_V 8.0f
#define DASH_MAX 17.0f
#define DASH_TICKS 18
#define DASH_COOLDOWN 150

#define CHEEKS 12               // room for this many seeds
#define SLOW_PER_SEED 0.03f
#define MASS_PER_SEED 0.06f
#define GOLD_WORTH 5            // the golden peanut counts, and weighs, as this many seeds
#define BANK_TICKS 6            // one seed every 0.1 s while you are in your nest

#define BALL_BOUNCE 0.85f
#define RAM_MIN 4.0f            // slower hits spill nothing
#define RAM_FULL 14.0f          // hits this fast spill everything
#define DASH_RAM_KICK 5.0f      // extra knockback from a dash hit
#define DASH_RAM_LIFT 3.5f
#define DASH_STUN 21
#define MERCY 60                // no second spill this soon after one

#define SPILL_NEAR 1.5f
#define SPILL_FAR 4.5f
#define SPILL_FLIGHT 30         // spilled seeds can be picked up when they land
#define RESPAWN 90
#define GRAB_R 0.8f             // distance from ball centre at which a seed is picked up

#define CAT_REST_MIN 480
#define CAT_REST_MAX 840
#define CAT_AIM 72              // the paw follows its target
#define CAT_LOCK 42             // the shadow stands still: run
#define CAT_R 1.8f
#define CAT_STUN 48
#define CAT_AIM_SPEED 7.5f

#define FRENZY_SECONDS 25
#define OVERTIME_SECONDS 30
#define SPAWN_EVERY 24
#define SPAWN_EVERY_FRENZY 9

// ----------------------------------------------------------------------------------------------------------------- maps
typedef enum { MAP_BOARD, MAP_COASTERS, MAP_BOOKS, MAP_SILL, MAP_TIN, MAP_DESK, MAP_COUNT } MapId;

typedef struct {
  const char *name;
  float x0, y0, x1, y1, kill_z;  // playing area; balls below kill_z are gone
  const Solid *solids;
  int n_solids;
  const float (*zones)[4];       // rectangles x0, y0, x1, y1 where seeds appear
  int n_zones;
  v3 nest[2];
  float nest_r;
  v3 start[2];
  v3 gold;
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
  uint16_t home[2][GH_MAX][GW_MAX];          // rolling distance to each nest in 1/8 units, FAR if unreachable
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
#define ST_TOUCH 1      // a seed counts the moment you touch it (no nest)
#define ST_SINGLE 2     // seeds appear one after another
#define ST_CAT 4
#define ST_GOLD 8
#define ST_FRENZY 16
#define ST_OVERTIME 32
typedef struct {
  const char *name;
  uint8_t map, players, seeds, target, flags;  // target: the round ends when this score is reached (0 = never)
  uint16_t seconds;
} StageDef;
#define STAGE_COUNT 6
extern const StageDef STAGES[STAGE_COUNT];

// ---------------------------------------------------------------------------------------------------------------- state
// Input for one tick: direction 0 = none, 1..16 = (d - 1) / 16 turns counter-clockwise from +x, plus the two buttons.
#define IN_DIR 31
#define IN_JUMP 32
#define IN_DASH 64
extern const float DIR_X[17], DIR_Y[17];

typedef struct {
  v3 p, v, ground;            // position, velocity, ground normal
  int16_t on_ground;          // ticks of coyote time left, COYOTE while touching the ground
  int16_t jump_lock, dash_t, dash_cd, stun, mercy, respawn;
  int16_t carry;              // weight in the cheeks, peanut included
  int16_t gold;               // carrying the peanut
  int16_t banked;             // score
  int16_t in_nest, bank_t;
  int16_t last_hit;           // ticks since the rival last rammed us (for crediting falls)
} Ball;

typedef struct {
  v3 p, from;                 // where it lies, where it flew from
  int16_t kind;               // 0 = free slot, 1 = seed, 2 = golden peanut
  int16_t wake;               // ticks until it lands and can be picked up
} Seed;
#define MAX_SEEDS 40

typedef enum { CAT_REST, CAT_AIMING, CAT_LOCKED } CatPhase;
typedef enum { G_PLAY, G_OVERTIME, G_DONE } GamePhase;

typedef enum {
  EV_NONE, EV_JUMP, EV_LAND, EV_DASH, EV_GRAB, EV_GRAB_GOLD, EV_BANK, EV_BANK_GOLD, EV_BUMP, EV_RAM, EV_SPILL, EV_FALL, EV_RESPAWN, EV_WALL,
  EV_CAT_AIM, EV_CAT_LOCK, EV_CAT_SLAM, EV_CAT_HIT, EV_GOLD_SOON, EV_GOLD, EV_FRENZY, EV_OVERTIME, EV_END,
} EventType;
typedef struct {
  int16_t type, who, n;       // who: 0, 1 or -1. n: how many seeds, or strength * 10
  v3 p;
} Event;
#define MAX_EVENTS 32

// Running totals per player. The trainer turns differences of these into rewards, the game shows them after a match.
typedef struct {
  int32_t grabbed, banked, spilled, stolen, falls, knockoffs, rams, rammed, cat_hits, best_haul, golds, jumps, dashes;
} Totals;

typedef struct {
  const World *w;
  const StageDef *st;
  Rng rng;
  int32_t tick, end_tick;
  int16_t phase, winner;      // winner: 0, 1, or -1 for a draw / not over
  Ball b[2];
  Seed seed[MAX_SEEDS];
  int16_t n_players, spawn_t, gold_state, haul[2];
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
static inline bool in_frenzy(const Game *g) { return (g->st->flags & ST_FRENZY) && g->end_tick - g->tick <= FRENZY_SECONDS * TICK_HZ; }
