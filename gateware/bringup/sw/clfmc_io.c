/* clfmc_io.c - the small program that runs on the carrier (ZedBoard, ZC706 or ZCU102, all Linux on Arm). It takes commands, one a line, on its standard input, does
 * register and I2C accesses, and answers with one line each. Everything clever is in sw/clfmc.py on the PC, which starts this over ssh.
 *
 *   r OFF [N]              read N registers from OFF on, 4 bytes apart         (addresses and values hexadecimal, counts decimal)
 *   R OFF N                read the same register N times
 *   w OFF VAL              write
 *   i ADDR N [B ...]       I2C: write the bytes B, then read N bytes; "nak" if nobody answers
 *   p                      one SPI frame: writes "go" and waits for its end; answers with the bits that came back, 79..64 63..32 31..0; "busy" if it does not end
 *   s US                   wait
 *   a MS                   keep the watchdog fed with MS milliseconds from now on; 0 stops that. It also stops when no command came for 3 seconds
 *
 * When the input ends, or on a signal, it withdraws the transmitter's permission, stops the carrier loop and puts PA_EN low (the second lock is the watchdog in the
 * gateware: it does the first of these by itself if this program dies).
 *
 *   clfmc_io BASE pins            I2C on the gateware's pins (the ZedBoard: its FMC's I2C goes to the programmable logic)
 *   clfmc_io BASE mux ADDR CH     I2C through a multiplexer that the kernel drives (ZC706: 74; ZCU102: 1-0075, as bus 0 has another at 0x75)
 * The same file is compiled into the simulator (sim/bsim.cpp), which supplies the four functions of the platform. From RabbitEars' rabbit_io.c, by the same author.
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define ID 0x434C464Du
#define STATUS 0x0C
#define WATCHDOG 0x10
#define CONTROL 0x14
#define I2C_LOW 0x18
#define I2C_IN 0x1C
#define SPI_GO 0x30
#define SPI_BACK 0x34
#define LOOP 0xA0
#define U1200 0x20
#define U1201 0x21

/* the platform */
uint32_t rd(uint32_t off);
void wr(uint32_t off, uint32_t val);
void wait_us(unsigned us);
int i2c_dev(int addr, const uint8_t *w, int nw, uint8_t *r, int nr); /* -2: use the gateware's pins */

struct io_state { unsigned feed_ms; };

/* ---- I2C on the gateware's pins, open drain. Half a bit is 5 us: under 100 kHz */
#ifdef SIMULATED
#define HALF 1
#else
#define HALF 5
#endif
static void pins(int scl, int sda) { wr(I2C_LOW, (uint32_t)((scl ? 0 : 1) | (sda ? 0 : 2))); }
static int sda_in(void) { return (rd(I2C_IN) >> 1) & 1; }
static int scl_up(int sda) { /* lets the clock go and waits for it: a chip may hold it */
    int k;
    pins(1, sda);
    for (k = 0; k < 200; k++) { wait_us(HALF); if (rd(I2C_IN) & 1) return 0; }
    return -1;
}
static int bit_out(int b) { pins(0, b); wait_us(HALF); if (scl_up(b)) return -1; pins(0, b); return 0; }
static int bit_in(void) { int b; pins(0, 1); wait_us(HALF); if (scl_up(1)) return -1; b = sda_in(); pins(0, 1); return b; }
static int start(void) { /* also a repeated start */
    pins(0, 1); wait_us(HALF);
    if (scl_up(1) || !sda_in()) return -1;
    pins(1, 0); wait_us(HALF); pins(0, 0);
    return 0;
}
static void stop(void) { pins(0, 0); wait_us(HALF); scl_up(0); pins(1, 1); wait_us(HALF); }
static int byte_out(int v) { int k; for (k = 7; k >= 0; k--) if (bit_out((v >> k) & 1)) return -1; return bit_in(); } /* 0 if acknowledged */
static int i2c_pins(int addr, const uint8_t *w, int nw, uint8_t *r, int nr) {
    int k, j, bad = 0;
    if (!sda_in()) { /* a chip was left in the middle of a byte: clock it out, and not once more than it takes; then START and STOP end what it was in */
        for (k = 0; k < 9 && !sda_in(); k++) bit_in();
        if (!start()) stop();
    }
    if (nw || !nr) { bad = start() || byte_out(addr << 1); for (k = 0; k < nw && !bad; k++) bad = byte_out(w[k]); }
    if (!bad && nr) {
        bad = start() || byte_out((addr << 1) | 1);
        for (k = 0; k < nr && !bad; k++) {
            int v = 0;
            for (j = 0; j < 8; j++) { int b = bit_in(); if (b < 0) bad = 1; v = (v << 1) | (b & 1); }
            if (bit_out(k == nr - 1)) bad = 1;
            r[k] = (uint8_t)v;
        }
    }
    stop();
    return bad ? -1 : 0;
}
static int i2c(int addr, const uint8_t *w, int nw, uint8_t *r, int nr) { int e = i2c_dev(addr, w, nw, r, nr); return e == -2 ? i2c_pins(addr, w, nw, r, nr) : e; }

/* ---- leaving: TX_ENABLE low, the loop off the bus, PA_EN low (bit 3 of the first expander's port), both antenna feeds off (bits 0 and 1 of the second's): 12 V on a jack must not outlive the program that watches it */
void io_leave(struct io_state *s) {
    uint8_t reg = 1, v = 0, b[2];
    s->feed_ms = 0;
    wr(CONTROL, rd(CONTROL) & ~1u);
    wr(WATCHDOG, 0);
    wr(LOOP, 0);
    if (!i2c(U1200, &reg, 1, &v, 1) && (v & 8)) { b[0] = 1; b[1] = (uint8_t)(v & ~8); i2c(U1200, b, 2, 0, 0); }
    reg = 1; v = 0;
    if (!i2c(U1201, &reg, 1, &v, 1) && (v & 3)) { b[0] = 1; b[1] = (uint8_t)(v & ~3); i2c(U1201, b, 2, 0, 0); }
}
void io_feed(struct io_state *s) { if (s->feed_ms) wr(WATCHDOG, s->feed_ms); }

/* ---- one command */
void io_line(struct io_state *s, char *line, FILE *out) {
    char *save = 0, *op = strtok_r(line, " \r\n", &save), *t;
    unsigned long v[3] = {0, 0, 0};
    unsigned n = 0, k;
    io_feed(s);
    if (!op) { fprintf(out, "ok\n"); return; }
#define NEXT (t = strtok_r(0, " \r\n", &save))
#define HEX (NEXT ? strtoul(t, 0, 16) : 0)
#define DEC(d) (NEXT ? strtoul(t, 0, 10) : (d))
    switch (op[0]) {
    case 'r': case 'R':
        v[0] = HEX; v[1] = DEC(1);
        for (k = 0; k < v[1]; k++) fprintf(out, k ? " %x" : "%x", rd((uint32_t)(v[0] + (op[0] == 'r' ? 4 * k : 0))));
        fprintf(out, "\n");
        return;
    case 'w': v[0] = HEX; v[1] = HEX; wr((uint32_t)v[0], (uint32_t)v[1]); break;
    case 'p':
        for (k = 0; k < 1000 && (rd(STATUS) & 1); k++) wait_us(1);
        wr(SPI_GO, 1);
        for (k = 0; k < 1000 && (rd(STATUS) & 1); k++) wait_us(1);
        if (k == 1000) { fprintf(out, "busy\n"); return; }
        fprintf(out, "%x %x %x\n", rd(SPI_BACK + 8), rd(SPI_BACK + 4), rd(SPI_BACK));
        return;
    case 'i': {
        uint8_t b[64], q[256];
        v[1] = HEX; v[2] = DEC(0);
        while (n < sizeof b && NEXT) b[n++] = (uint8_t)strtoul(t, 0, 16);
        if (v[2] > sizeof q) { fprintf(out, "bad\n"); return; }
        if (i2c((int)v[1], b, (int)n, q, (int)v[2])) { fprintf(out, "nak\n"); return; }
        fprintf(out, "ok");
        for (k = 0; k < v[2]; k++) fprintf(out, " %02x", q[k]);
        fprintf(out, "\n");
        return;
    }
    case 's': wait_us((unsigned)DEC(0)); break;
    case 'a': s->feed_ms = (unsigned)DEC(0); if (!s->feed_ms) wr(WATCHDOG, 0); io_feed(s); break;
    default: fprintf(out, "bad\n"); return;
    }
    fprintf(out, "ok\n");
}

#ifndef SIMULATED
#include <fcntl.h>
#include <glob.h>
#include <linux/i2c-dev.h>
#include <linux/i2c.h>
#include <poll.h>
#include <signal.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>

static volatile uint32_t *regs;
static int bus = -1;
static volatile sig_atomic_t leaving;
uint32_t rd(uint32_t off) { return regs[off >> 2]; }
void wr(uint32_t off, uint32_t val) { regs[off >> 2] = val; __sync_synchronize(); }
void wait_us(unsigned us) {
    struct timespec a, b;
    if (us >= 200) { a.tv_sec = us / 1000000; a.tv_nsec = (long)(us % 1000000) * 1000; nanosleep(&a, 0); return; }
    clock_gettime(CLOCK_MONOTONIC, &a);
    do clock_gettime(CLOCK_MONOTONIC, &b); while ((b.tv_sec - a.tv_sec) * 1000000000LL + (b.tv_nsec - a.tv_nsec) < us * 1000LL);
}
int i2c_dev(int addr, const uint8_t *w, int nw, uint8_t *r, int nr) {
    struct i2c_msg m[2];
    struct i2c_rdwr_ioctl_data d;
    int n = 0;
    if (bus < 0) return -2;
    if (nw || !nr) { m[n].addr = (uint16_t)addr; m[n].flags = 0; m[n].len = (uint16_t)nw; m[n].buf = (uint8_t *)w; n++; }
    if (nr) { m[n].addr = (uint16_t)addr; m[n].flags = I2C_M_RD; m[n].len = (uint16_t)nr; m[n].buf = r; n++; }
    d.msgs = m; d.nmsgs = (unsigned)n;
    return ioctl(bus, I2C_RDWR, &d) < 0 ? -1 : 0;
}
static int open_bus(const char *addr, const char *ch) { /* /sys/bus/i2c/devices/<bus>-00<addr>/channel-<ch> is a link to i2c-<n> */
    char pat[128], real[256];
    glob_t g = {0};
    int fd = -1, len;
    /* "75" is any bus's multiplexer at that address, "1-0075" the one on bus 1. A ZCU102 has two at 0x75, and channel 0 of the other holds its supplies' monitors:
       with two that fit, none is taken */
    if (strchr(addr, '-')) snprintf(pat, sizeof pat, "/sys/bus/i2c/devices/%s/channel-%s", addr, ch);
    else snprintf(pat, sizeof pat, "/sys/bus/i2c/devices/*-00%s/channel-%s", addr, ch);
    if (glob(pat, 0, 0, &g) == 0 && g.gl_pathc > 1) {
        size_t k;
        for (k = 0; k < g.gl_pathc; k++) fprintf(stderr, "a multiplexer that fits: %s\n", g.gl_pathv[k]);
        fprintf(stderr, "say which, with its bus: mux 1-0075 0\n");
    } else if (g.gl_pathc == 1 && (len = (int)readlink(g.gl_pathv[0], real, sizeof real - 1)) > 0) {
        char dev[64], *p;
        real[len] = 0;
        p = strstr(real, "i2c-");
        while (p && strstr(p + 1, "i2c-")) p = strstr(p + 1, "i2c-");
        if (p) { snprintf(dev, sizeof dev, "/dev/%.32s", p); fd = open(dev, O_RDWR); }
    }
    globfree(&g);
    return fd;
}
static void on_signal(int s) { (void)s; leaving = 1; }

int main(int argc, char **argv) {
    static char buf[1 << 16];
    struct io_state s = {0};
    struct pollfd p = {0, POLLIN, 0};
    struct timespec t, last;
    size_t have = 0;
    int fd;
    if (argc < 3 || (!strcmp(argv[2], "mux") && argc < 5)) { fprintf(stderr, "usage: clfmc_io BASE pins | mux ADDR CH\n"); return 2; }
    fd = open("/dev/mem", O_RDWR | O_SYNC);
    if (fd < 0) { perror("/dev/mem"); return 1; }
    regs = mmap(0, 0x10000, PROT_READ | PROT_WRITE, MAP_SHARED, fd, (off_t)strtoul(argv[1], 0, 16));
    if (regs == MAP_FAILED) { perror("mmap"); return 1; }
    if (rd(0) != ID) { fprintf(stderr, "register 0 is %08x: this is not the CostasLink-FMC bitstream\n", rd(0)); return 1; }
    if (!strcmp(argv[2], "mux") && (bus = open_bus(argv[3], argv[4])) < 0) { fprintf(stderr, "no I2C bus for channel %s of the multiplexer at %s\n", argv[4], argv[3]); return 1; }
    signal(SIGINT, on_signal); signal(SIGTERM, on_signal); signal(SIGHUP, on_signal); signal(SIGPIPE, on_signal);
    io_leave(&s);
    printf("clfmc_io 1\n"); fflush(stdout);
    clock_gettime(CLOCK_MONOTONIC, &last);
    while (!leaving) {
        int e = poll(&p, 1, 50);
        clock_gettime(CLOCK_MONOTONIC, &t);
        if (e > 0) {
            ssize_t n = read(0, buf + have, sizeof buf - 1 - have);
            char *q;
            if (n <= 0) break;
            have += (size_t)n; buf[have] = 0;
            while ((q = memchr(buf, '\n', have))) {
                size_t len = (size_t)(q - buf) + 1;
                *q = 0;
                io_line(&s, buf, stdout);
                memmove(buf, buf + len, have - len);
                have -= len;
            }
            if (have == sizeof buf - 1) break; /* a line that never ends */
            fflush(stdout);
            last = t;
        }
        if (t.tv_sec - last.tv_sec < 3) io_feed(&s);
    }
    io_leave(&s);
    return 0;
}
#endif
