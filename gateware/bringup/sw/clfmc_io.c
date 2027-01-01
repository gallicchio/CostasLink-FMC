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
 *   l MS                   the lease: when no word comes for MS milliseconds, leave as if the input had ended. 0, as it starts: wait for ever
 *   k                      a word and nothing else: it renews the lease and does not feed the watchdog (a person is plugging a cable: nothing is to be sent)
 *
 * It leaves when the input ends, on a signal, or when the lease runs out. Then it withdraws the transmitter's permission, puts the T/R switch to receive, opens the calibration tone's
 * switch, stops the carrier loop, and switches off over I2C: both antenna feeds, PA_EN, the tone's supply, the arming of the switches. It looks at the pins afterwards, tries again
 * if they are not low, and says so and ends with 3 if they stay up; and the seven inputs get their 50 ohm back. It also leaves when nobody has read its answers for as long as the lease.
 * A parent process does the same should this one be killed. The watchdog in the gateware does what hangs on the FPGA's own pins by itself. What nothing does: switch the feeds and the PA
 * off when the whole carrier stands still and the DC jack goes on, or when both processes are killed with -9 at once (pkill -9 clfmc_io).
 * One at a time: a second one waits until the first has left, 30 s at most, and then gives up; two would switch each other's supplies off.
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
#define U1202 0x22
#define U1203 0x23
#define U1204 0x24

static volatile int leaving; /* a signal has come */

/* the platform */
uint32_t rd(uint32_t off);
void wr(uint32_t off, uint32_t val);
void wait_us(unsigned us);
int i2c_dev(int addr, const uint8_t *w, int nw, uint8_t *r, int nr); /* -2: use the gateware's pins */

struct io_state { unsigned feed_ms, lease_ms; int kept; uint8_t on[4][2]; }; /* kept: the last word was a k; on: of what io_leave() switches off, the bits that were switched on through here */

/* what io_leave() switches off: the expander, the bytes of its port, the bits. 12 V on an antenna's jack comes first */
static const struct { int addr, n; uint8_t off[2]; const char *name; } REST[4] = {
    {U1201, 1, {0x03, 0}, "the 12 V of a mast feed (MAST_TX_EN, MAST_RX_EN)"},
    {U1200, 1, {0x08, 0}, "the power amplifier's supply (PA_EN)"},
    {U1203, 2, {0x02, 0x10}, "the tone's supply or the T/R switch's arming (TONE_EN, TR_ARM)"},
    {U1204, 2, {0x03, 0}, "the tone's way (CAL_ANT_ARM, CAL_RX_ARM)"},
};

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

/* ---- leaving */
static int drop(int addr, int n, const uint8_t *off) { /* bits of an expander's output register to 0, and a look at the pins: 0 if they are low. Four tries: one lost byte must not leave 12 V on */
    uint8_t out = (uint8_t)n, in = 0, v[2], b[3], p[2]; /* the output register is 1 on a TCA6408A with its one byte, 2 on a TCA9555 with its two */
    int go, k, high;
    for (go = 0; go < 4; go++) {
        if (go) wait_us(1000);
        if (i2c(addr, &out, 1, v, n)) continue;
        for (b[0] = out, k = 0; k < n; k++) b[k + 1] = (uint8_t)(v[k] & ~off[k]);
        if (i2c(addr, b, n + 1, 0, 0) || i2c(addr, &in, 1, p, n)) continue;
        for (high = k = 0; k < n; k++) high |= p[k] & off[k];
        if (!high) return 0;
    }
    return -1;
}
static void fifty(void) { /* the inputs' 50 ohm, as U1202 wakes: 5 V may hang on a jack, and without them an input takes 2.5. Tried twice; nothing is said, for no harm is done yet */
    uint8_t out = 2, v[2], b[3];
    int go;
    for (go = 0; go < 2; go++) {
        if (i2c(U1202, &out, 1, v, 2)) continue;
        if ((v[0] & 0x7F) == 0x7F) return;
        b[0] = out; b[1] = v[0] | 0x7F; b[2] = v[1];
        if (!i2c(U1202, b, 3, 0, 0)) return;
    }
}
/* The modulator first, then the T/R switch and the tone's switch, the loop off the bus, then what hangs on the expanders. Returns a bit for each row of REST that had been switched on
   and is not known to be off; a row that nobody switched on is no news if it does not answer (no 12 V, no card, or a rev B, which has neither U1203 nor U1204) */
int io_leave(struct io_state *s) {
    int k, bad = 0;
    uint32_t c = rd(CONTROL);
    s->feed_ms = 0;
    wr(CONTROL, c & ~1u);
    wr(CONTROL, c & ~0x13u);
    wr(WATCHDOG, 0);
    wr(LOOP, 0);
    for (k = 0; k < 4; k++)
        if (drop(REST[k].addr, REST[k].n, REST[k].off) && (s->on[k][0] | s->on[k][1])) bad |= 1 << k;
        else s->on[k][0] = s->on[k][1] = 0;
    fifty();
    return bad;
}
void io_feed(struct io_state *s) { if (s->feed_ms) wr(WATCHDOG, s->feed_ms); }
int io_idle(struct io_state *s, unsigned word_ms, unsigned command_ms) { /* no line has come for so long, no command that is more than a k for so long: 1 when it is time to leave */
    if (s->lease_ms && word_ms >= s->lease_ms) return 1;
    if (command_ms < 3000) io_feed(s);
    return 0;
}
static int i2c_noted(struct io_state *s, int addr, const uint8_t *w, int nw, uint8_t *r, int nr) { /* and remembers what was switched on */
    int k, j, e = i2c(addr, w, nw, r, nr);
    for (k = 0; k < 4; k++)
        if (addr == REST[k].addr && nw > 1 && w[0] == REST[k].n)
            for (j = 0; j < REST[k].n && j < nw - 1; j++) s->on[k][j] = (uint8_t)((w[j + 1] & REST[k].off[j]) | (e ? s->on[k][j] : 0)); /* not acknowledged: it may have been taken all the same */
    return e;
}

/* ---- one command */
void io_line(struct io_state *s, char *line, FILE *out) {
    char *save = 0, *op = strtok_r(line, " \r\n", &save), *t;
    unsigned long v[3] = {0, 0, 0};
    unsigned n = 0, k;
    s->kept = op && op[0] == 'k';
    if (!s->kept) io_feed(s);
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
        if (i2c_noted(s, (int)v[1], b, (int)n, q, (int)v[2])) { fprintf(out, "nak\n"); return; }
        fprintf(out, "ok");
        for (k = 0; k < v[2]; k++) fprintf(out, " %02x", q[k]);
        fprintf(out, "\n");
        return;
    }
    case 's': /* in slices: until 2026-12-31 a wait of 600 ms or 1 s outlasted a watchdog of 500 ms, and the transmitter was off when the measurement began */
        for (v[0] = DEC(0); v[0] > 50000 && !leaving; v[0] -= 50000) { wait_us(50000); io_feed(s); }
        if (leaving) break;
        wait_us((unsigned)v[0]);
        io_feed(s);
        break;
    case 'l': s->lease_ms = (unsigned)DEC(0); break;
    case 'k': break;
    case 'a': s->feed_ms = (unsigned)DEC(0); if (!s->feed_ms) wr(WATCHDOG, 0); io_feed(s); break;
    default: fprintf(out, "bad\n"); return;
    }
    fprintf(out, "ok\n");
}

#ifndef SIMULATED
#include <errno.h>
#include <fcntl.h>
#include <glob.h>
#include <linux/i2c-dev.h>
#include <linux/i2c.h>
#include <poll.h>
#include <signal.h>
#include <sys/file.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static volatile uint32_t *regs;
static int bus = -1;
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
static pid_t child;
static void on_signal(int s) { leaving = 1; if (child > 0) kill(child, s); }
static unsigned since(const struct timespec *a) { struct timespec b; clock_gettime(CLOCK_MONOTONIC, &b); return (unsigned)((b.tv_sec - a->tv_sec) * 1000 + (b.tv_nsec - a->tv_nsec) / 1000000); }
static int answer(const char *q, size_t n, unsigned most_ms) { /* to the PC, in pieces that a pipe takes whole once it says that there is room. -1: a signal, or nobody has read for so long (0: no limit) */
    struct pollfd o = {1, POLLOUT, 0};
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    while (n) {
        ssize_t k;
        if (leaving || (most_ms && since(&t) >= most_ms)) return -1;
        if (poll(&o, 1, 50) <= 0) continue;
        k = write(1, q, n < 4096 ? n : 4096);
        if (k < 0 && errno != EINTR) return -1;
        if (k > 0) { q += k; n -= (size_t)k; clock_gettime(CLOCK_MONOTONIC, &t); }
    }
    return 0;
}
static int leave(struct io_state *s) { /* 0, or 3 with a word on the screen */
    int k, bad = io_leave(s);
    for (k = 0; k < 4; k++) if (bad >> k & 1) fprintf(stderr, "NOT SWITCHED OFF: %s\n", REST[k].name);
    if (bad) fprintf(stderr, "Take the 12 V away by hand, at the DC jack and at the carrier, and measure before you touch an antenna's cable.\n");
    return bad ? 3 : 0;
}

int main(int argc, char **argv) {
    static char buf[1 << 16];
    struct io_state s = {0};
    struct pollfd p = {0, POLLIN, 0};
    struct timespec word, command;
    struct sigaction sig = {0}, was;
    size_t have = 0;
    int fd, tries, gone = 0;
    if (argc < 3 || (!strcmp(argv[2], "mux") && argc < 5)) { fprintf(stderr, "usage: clfmc_io BASE pins | mux ADDR CH\n"); return 2; }
    fd = open("/dev/mem", O_RDWR | O_SYNC);
    if (fd < 0) { perror("/dev/mem"); return 1; }
    regs = mmap(0, 0x10000, PROT_READ | PROT_WRITE, MAP_SHARED, fd, (off_t)strtoul(argv[1], 0, 16));
    if (regs == MAP_FAILED) { perror("mmap"); return 1; }
    if (rd(0) != ID) { fprintf(stderr, "register 0 is %08x: this is not the CostasLink-FMC bitstream\n", rd(0)); return 1; }
    if (!strcmp(argv[2], "mux") && (bus = open_bus(argv[3], argv[4])) < 0) { fprintf(stderr, "no I2C bus for channel %s of the multiplexer at %s\n", argv[4], argv[3]); return 1; }
    for (tries = 0; flock(fd, LOCK_EX | LOCK_NB); tries++) { /* held by both processes, so until the last of them has switched everything off */
        if (!tries) fprintf(stderr, "another clfmc_io is at work on this carrier; waiting until it has left\n");
        if (tries == 300) { fprintf(stderr, "it is still there: end it first\n"); return 4; }
        wait_us(100000);
    }
    sig.sa_handler = on_signal; /* without SA_RESTART: a signal also ends a write that nobody reads */
    sigaction(SIGINT, 0, &was); if (was.sa_handler != SIG_IGN) sigaction(SIGINT, &sig, 0); /* who started this may keep Ctrl-C for itself, as sw/clfmc.py does */
    sigaction(SIGTERM, &sig, 0); sigaction(SIGHUP, &sig, 0); sigaction(SIGPIPE, &sig, 0);
    if ((child = fork()) < 0) { perror("fork"); return 1; }
    if (child) { /* the parent only waits. Should the child be killed, it switches off: everything that there is, for it does not know what was on */
        int st = 0;
        while (waitpid(child, &st, 0) < 0 && errno == EINTR) {}
        if (WIFEXITED(st)) return WEXITSTATUS(st);
        for (have = 0; have < 4; have++) memcpy(s.on[have], REST[have].off, 2);
        return leave(&s) ? 3 : 1;
    }
    io_leave(&s);
    printf("clfmc_io 2\n"); fflush(stdout);
    clock_gettime(CLOCK_MONOTONIC, &word); command = word;
    while (!leaving && !gone) {
        int e = poll(&p, 1, 50);
        if (e > 0) {
            ssize_t n = read(0, buf + have, sizeof buf - 1 - have);
            char *q, *text = 0;
            size_t size = 0;
            FILE *out;
            if (n < 0 && errno == EINTR) continue;
            if (n <= 0) break;
            if (!(out = open_memstream(&text, &size))) break;
            have += (size_t)n; buf[have] = 0;
            while ((q = memchr(buf, '\n', have))) {
                size_t len = (size_t)(q - buf) + 1;
                *q = 0;
                io_line(&s, buf, out);
                memmove(buf, buf + len, have - len);
                have -= len;
            }
            fclose(out);
            gone = answer(text, size, s.lease_ms);
            free(text);
            if (gone && !leaving) fprintf(stderr, "nobody reads the answers: everything goes off\n");
            if (have == sizeof buf - 1) break; /* a line that never ends */
            clock_gettime(CLOCK_MONOTONIC, &word);
            if (!s.kept) command = word;
        }
        if (io_idle(&s, since(&word), since(&command))) { fprintf(stderr, "no word from the PC for %u s: everything goes off\n", s.lease_ms / 1000); break; }
    }
    return leave(&s);
}
#endif
