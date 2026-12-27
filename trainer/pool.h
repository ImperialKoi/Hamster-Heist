// A tiny thread pool: pool_run(f, arg) runs f(0..n-1, arg) on n threads and returns when all are done.
#pragma once
typedef void (*Job)(int tid, void *arg);
void pool_start(int threads);
void pool_run(Job f, void *arg);
int pool_size(void);
