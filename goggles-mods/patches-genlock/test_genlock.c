/* SPDX-License-Identifier: AGPL-3.0-or-later
 * Runs genlock.inc on the PC against a simulated panel and clock (no goggles).
 * Built and run by tests/test_genlock_patch.py: cc test_genlock.c -I<folder with genlock.inc> -lm -lpthread */
#define _GNU_SOURCE
#include <assert.h>
#include <pthread.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static double now;                                    /* us */
static uint64_t now_us(void) { return (uint64_t)now; }
static char logbuf[1 << 20]; static size_t loglen;
static void vlog(const char *f, ...) {
    va_list a; va_start(a, f);
    loglen += (size_t)vsnprintf(logbuf + loglen, sizeof logbuf - loglen - 2, f, a);
    va_end(a); logbuf[loglen++] = '\n'; logbuf[loglen] = 0;
    assert(loglen < sizeof logbuf - 4096);
}
static const uint32_t STOCK[14] = {237600, 1920, 2040, 2084, 2135, 0, 1080, 1096, 1098, 1112};
static uint32_t panel[14];
static double refresh;                                /* time of the next refresh */
static int sets, fail_sets, missing;
static double t_sets[4096], min_gap;                  /* min_gap: after the first change */
static double period(void) { return (double)panel[4] * panel[9] / panel[0] * 1000.0; }
static int fake_get(void *d, void *b) { (void)d; memcpy(b, panel, 56); return 0; }
static int fake_set(void *d, void *b) {
    assert(d);
    const uint32_t *u = b;
    if (fail_sets > 0) { fail_sets--; return -5; }
    assert(u[4] > u[3] && u[9] > u[8]);               /* a back porch is always left */
    if (memcmp(u, STOCK, 56) && sets) {
        double g = now - t_sets[sets - 1]; if (!min_gap || g < min_gap) min_gap = g;
    }
    memcpy(panel, b, 56); t_sets[sets++] = now; refresh += 17300;   /* one long refresh, phase -2.7 ms */
    return 0;
}
static void *fake_dlsym(void *h, const char *n) {
    (void)h; return missing ? NULL : strstr(n, "_get") ? (void *)fake_get : (void *)fake_set;
}
#define dlsym fake_dlsym
#include "genlock.inc"

static pthread_mutex_t mu = PTHREAD_MUTEX_INITIALIZER;
static void start(const char *env, uint32_t h, uint32_t v) {
    now = 1e6; loglen = 0; logbuf[0] = 0; sets = 0; min_gap = 0; fail_sets = 0;
    memcpy(panel, STOCK, 56); panel[4] = h; panel[9] = v;
    refresh = now + 5000;
    if (env) setenv("EYEPIECE_GENLOCK", env, 1); else unsetenv("EYEPIECE_GENLOCK");
    gl_init(NULL, (void *)1);
}
/* jump_every s: the PC's phase jumps by a random amount, like a sim's long frame (0 = paced) */
static double late_hitch;                             /* last time a frame missed its refresh */
static void run(double secs, double fps, double jump_every) {
    double due = now, push = now, end = now + secs * 1e6, next_jump = now + jump_every * 1e6, last = 0;
    while (push < end) {
        now = push;
        pthread_mutex_lock(&mu); pthread_mutex_unlock(&mu);
        gl_apply(&mu);
        while (refresh < push + 2500) refresh += period();
        if (last && refresh - last > 1.5 * period()) late_hitch = now;
        last = refresh;
        pthread_mutex_lock(&mu); now = refresh; gl_sample(now_us(), (uint32_t)(refresh - push)); pthread_mutex_unlock(&mu);
        due += 1e6 / fps;
        if (jump_every > 0 && due > next_jump) { due += rand() % 10000; next_jump = due + jump_every * 1e6; }
        push = due + (rand() % 400 - 200) * 0.5;
    }
    now = push;
}
static int on_stock(void) { return !memcmp(panel, STOCK, 56); }

int main(void) {
    const char *off[] = {NULL, "", "0", "off", "false", "true", "1.5", "7", "3x", "-1", "nan", "2 "};
    for (size_t i = 0; i < sizeof off / sizeof *off; i++) {
        start(off[i], 2135, 1112); run(60, 100, 0); dispout_timing_restore();
        assert(!G.on && !sets && on_stock());
    }
    const char *on[] = {"1", "2", "3.6", "6"}; const double lo[] = {3.6, 2, 3.6, 6};
    for (int i = 0; i < 4; i++) { start(on[i], 2135, 1112); assert(G.on && G.target == lo[i]); }

    /* paced stream: locks, then leaves the panel alone; stock again on exit */
    for (int seed = 1; seed <= 20; seed++) {
        srand((unsigned)seed); start("1", 2135, 1112); run(600, 100, 0);
        if (!G.on) { fputs(logbuf, stderr); return 1; }
        assert(sets >= 1 && sets <= 8 && !on_stock());
        assert(fabs(gl_fps(panel[4], panel[9]) - 100.0) < 0.01);
        assert(min_gap == 0 || min_gap >= 20e6);
        if (seed == 1) printf("paced 10 min: %d changes, last at %.0f s, last missed refresh at %.0f s\n",
                              sets, t_sets[sets - 1] / 1e6, late_hitch / 1e6);
        dispout_timing_restore(); assert(on_stock());
    }
    /* uneven stream: gap kept, gives up with stock timing, never touches it again */
    int gave_up = 0, most = 0;
    for (int seed = 1; seed <= 20; seed++) {
        srand((unsigned)seed); start("1", 2135, 1112); run(660, 100, 8);
        assert(min_gap == 0 || min_gap >= 20e6);
        if (sets > most) most = sets;
        if (!G.on) { gave_up++; assert(on_stock() && sets <= 15); int n = sets; run(120, 100, 8); assert(sets == n); }
        dispout_timing_restore(); assert(on_stock());
    }
    printf("uneven 11 min, 20 runs: gave up in %d, most changes %d\n", gave_up, most);
    assert(gave_up >= 15);

    start("1", 2135, 1112); run(120, 60, 0); assert(!sets && G.on);            /* 60 fps: left alone */
    start("1", 2131, 1115); assert(strstr(logbuf, "2131") && strstr(logbuf, "left by an earlier bridge"));
    dispout_timing_restore(); assert(sets == 1 && on_stock());                 /* leftover -> stock   */
    start("1", 2135, 1112); fail_sets = 1; run(60, 100, 0);                    /* refused: stock back */
    assert(!G.on && sets == 1 && on_stock() && strstr(logbuf, "-> -5, off"));
    start("1", 2135, 1112); fail_sets = 2; run(60, 100, 0); assert(!G.on && !sets && G.dirty);
    dispout_timing_restore(); assert(sets == 1 && on_stock());                 /* tried again on exit */
    start("1", 2135, 1112); G.base[GL_HSE] = 2134; G.base[GL_VSE] = 1111;      /* narrow porches      */
    uint32_t h = 0, v = 0; gl_pick(101.5, &h, &v); assert(h == 2135 && v == 1112);
    start("1", 2135, 1112); run(20, 100, 0); dispout_timing_restore(); run(30, 100, 4);   /* exit while pushing */
    assert(on_stock());
    missing = 1; start("1", 2135, 1112); assert(!G.on); missing = 0;
    puts("ok");
    return 0;
}
