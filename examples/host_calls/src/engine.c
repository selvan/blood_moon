// The C side of the example. Nothing here knows of Lua or Blood.
#include <math.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <time.h>

// Quick: called from the frame loop.
double engine_wave(double t) { return 10 * sin(t / 5); }

void engine_draw(const char *what, size_t len, int64_t x, int64_t y) {
    printf("  draw %.*s at %lld, %lld\n", (int)len, what, (long long)x, (long long)y);
    fflush(stdout);
}

// Slow: called from a thread of its own. Fills `out` and returns the length.
int64_t engine_load(const char *name, size_t len, char *out, size_t cap) {
    struct timespec t = {0, 100 * 1000 * 1000};
    nanosleep(&t, NULL);
    int n = snprintf(out, cap, "contents of %.*s", (int)len, name);
    return n < (int)cap ? n : (int64_t)cap;
}
