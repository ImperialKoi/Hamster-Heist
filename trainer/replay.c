#include "replay.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

// One letter per decision: direction + 17 * jump + 34 * dash.
static const char LETTERS[] = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz+-*/=_";

char replay_letter(uint32_t in) {
  int d = in & IN_MOVE ? (int)(in & IN_ANGLE) / 16 + 1 : 0;
  return LETTERS[d + ((in & IN_JUMP) ? 17 : 0) + ((in & IN_DASH) ? 34 : 0)];
}
uint32_t replay_buttons(char c) {
  const char *p = strchr(LETTERS, c);
  int k = p && c ? (int)(p - LETTERS) : 0;
  return in_dir(k % 17) | (k / 17 & 1 ? IN_JUMP : 0) | (k / 34 ? IN_DASH : 0);
}

uint64_t rules_id(void) {
  static uint64_t id;
  if (id) return id;
  uint64_t h = 1469598103934665603ull;
  Game *g = calloc(1, sizeof *g);
  for (int st = 0; st < STAGE_COUNT; st++)
    for (int m = 0; m < 2; m++) {
      game_init(g, st, 1000 + (uint64_t)m);
      Bot b[2];
      bot_init(&b[0], BOT_BULLY, 1);
      bot_init(&b[1], BOT_RAIDER, 2);
      uint32_t in[2] = {0, 0};
      while (g->phase != G_DONE) {
        if (g->tick % STEP_TICKS == 0)
          for (int i = 0; i < g->n_players; i++) in[i] = bot_act(&b[i], g, i);
        game_tick(g, in[0], in[1]);
      }
      h = (h ^ game_hash(g)) * 1099511628211ull;
    }
  free(g);
  return id = h & 0xFFFFFFFFFFFFull;
}

#define TRACK_TICKS 15
static void print_track(FILE *f, const int16_t *t, int n) {
  for (int i = 0; i < n; i++) fprintf(f, i ? ",%d" : "%d", t[i]);
}

static void print_player(FILE *f, const Result *r, int i, int64_t round) {
  bool learner = r->foe == FOE_SELF || i == r->side;
  if (learner) fprintf(f, "{\"kind\":\"ai\",\"round\":%lld}", (long long)round);
  else if (r->foe == FOE_BOT) fprintf(f, "{\"kind\":\"bot\",\"name\":\"%s\"}", (const char *[]){"idle", "rookie", "forager", "bully", "raider"}[r->bot]);
  else fprintf(f, "{\"kind\":\"ai\",\"round\":%lld}", (long long)r->foe_round);
}

bool replay_save(const char *path, const Result *r, int64_t round, const char *why) {
  static int16_t track[3][(180 + OVERTIME_SECONDS + 2) * TICK_HZ / TRACK_TICKS * 3];
  static char part[512], tmp[600];
  Game *g = calloc(1, sizeof *g);
  game_init(g, r->stage, r->seed);
  int n = 0, players = g->n_players;
  for (int k = 0; k < r->n; k++)
    for (int t = 0; t < STEP_TICKS; t++) {
      if (g->tick % TRACK_TICKS == 0 && g->phase != G_DONE) {
        v3 p[3] = {g->b[0].p, g->b[1].p, g->nut.p};
        for (int q = 0; q < 3; q++) track[q][n] = (int16_t)hm_floor(p[q].x * 10.0f + 0.5f), track[q][n + 1] = (int16_t)hm_floor(p[q].y * 10.0f + 0.5f), track[q][n + 2] = (int16_t)hm_floor(p[q].z * 10.0f + 0.5f);
        n += 3;
      }
      game_tick(g, replay_buttons(r->log[0][k]), replay_buttons(r->log[1][k]));
    }
  bool same = game_hash(g) == r->hash && g->phase == G_DONE;
  free(g);
  if (!same) return false;

  snprintf(tmp, sizeof tmp, "%s.tmp", path);
  FILE *f = fopen(tmp, "wb");
  if (!f) return false;
  snprintf(part, sizeof part, "\"stored\":[[%d,%d,%d]", r->stored[0][0], r->stored[0][1], r->stored[0][2]);
  fprintf(f, "{\"game\":\"Hamster Heist\",\"format\":1,\"rules\":\"%012llx\",\n", (unsigned long long)rules_id());
  fprintf(f, "\"round\":%lld,\"why\":\"%s\",\"stage\":%d,\"name\":\"%s\",\"seed\":%llu,\n\"players\":[", (long long)round, why, r->stage + 1, STAGES[r->stage].name, (unsigned long long)r->seed);
  print_player(f, r, 0, round);
  if (players == 2) fputc(',', f), print_player(f, r, 1, round);
  fprintf(f, "],\n\"result\":{\"winner\":%d,\"seconds\":%.2f,\"points\":[%d", r->winner, (double)r->ticks / TICK_HZ, r->points[0]);
  if (players == 2) fprintf(f, ",%d", r->points[1]);
  fprintf(f, "],%s", part);
  if (players == 2) fprintf(f, ",[%d,%d,%d]", r->stored[1][0], r->stored[1][1], r->stored[1][2]);
  fprintf(f, "],\"lead_changes\":%d,\"comeback\":%d},\n\"hash\":\"%016llx\",\n\"step\":%d,\n\"buttons\":[\"%.*s\"", r->lead_changes, r->deficit, (unsigned long long)r->hash, STEP_TICKS, r->n, r->log[0]);
  if (players == 2) fprintf(f, ",\n\"%.*s\"", r->n, r->log[1]);
  fprintf(f, "],\n\"track\":{\"ticks\":%d,\"scale\":10,\"hamsters\":[[", TRACK_TICKS);
  print_track(f, track[0], n);
  if (players == 2) fprintf(f, "],\n["), print_track(f, track[1], n);
  fprintf(f, "]],\n\"walnut\":[");
  if (STAGES[r->stage].lying[NUT]) print_track(f, track[2], n);
  fprintf(f, "]}}\n");
  bool ok = !ferror(f);
  ok = !fclose(f) && ok;
  remove(path);  // Windows cannot rename over an existing file
  return ok && !rename(tmp, path);
}
