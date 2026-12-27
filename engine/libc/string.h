// Only for the WebAssembly build, which has no C library. The functions are in engine/wasm.c.
#pragma once
#include <stddef.h>
void *memset(void *p, int c, size_t n);
void *memcpy(void *a, const void *b, size_t n);
