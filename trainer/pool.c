#include "pool.h"

#include <pthread.h>
#include <stdint.h>
#include <stdlib.h>

static struct {
  pthread_mutex_t mu;
  pthread_cond_t go, done;
  Job f;
  void *arg;
  int n, turn, left;
} P = {.mu = PTHREAD_MUTEX_INITIALIZER, .go = PTHREAD_COND_INITIALIZER, .done = PTHREAD_COND_INITIALIZER, .n = 1};

static void *worker(void *id) {
  for (int seen = 0;;) {
    pthread_mutex_lock(&P.mu);
    while (P.turn == seen) pthread_cond_wait(&P.go, &P.mu);
    seen = P.turn;
    pthread_mutex_unlock(&P.mu);
    P.f((int)(intptr_t)id, P.arg);
    pthread_mutex_lock(&P.mu);
    if (--P.left == 0) pthread_cond_signal(&P.done);
    pthread_mutex_unlock(&P.mu);
  }
  return 0;
}

void pool_start(int threads) {
  P.n = threads;
  pthread_attr_t a;
  pthread_attr_init(&a);
  pthread_attr_setstacksize(&a, 4 << 20);  // musl's default of 128 KB is too small
  for (int i = 1; i < threads; i++) {
    pthread_t t;
    if (pthread_create(&t, &a, worker, (void *)(intptr_t)i)) abort();
  }
}

void pool_run(Job f, void *arg) {
  pthread_mutex_lock(&P.mu);
  P.f = f;
  P.arg = arg;
  P.left = P.n - 1;
  P.turn++;
  pthread_cond_broadcast(&P.go);
  pthread_mutex_unlock(&P.mu);
  f(0, arg);
  pthread_mutex_lock(&P.mu);
  while (P.left) pthread_cond_wait(&P.done, &P.mu);
  pthread_mutex_unlock(&P.mu);
}

int pool_size(void) { return P.n; }
