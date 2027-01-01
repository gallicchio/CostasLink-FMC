/* timing_io.c - the small program on the board, for the timing core's registers. One command a line on standard input, one line back. Addresses and values hexadecimal, counts decimal.
 *   r OFF [N]   read N registers from OFF on      R OFF N   the same register N times      w OFF VAL   write      s US   wait
 *   f N         up to N stamps from the memory, three words each (oldest first; it ends where the memory is empty)
 *   h K N       K = {input, table or histogram}: N entries of the calibration's memory
 *   z           let go: every output low, its queue empty, and the pads given back. Done at the end of the input too, at a signal, and when nobody reads
 * A line whose last word is "lost": the station's clock was not there for some of its registers. A write so answered is as a rule not done, also not later (rtl/bus_cross.v has the two narrow
 *             exceptions): write it again. The values of a read are then no values.
 *   timing_io BASE       It ends when its input ends. The simulator (tb/tsim.cpp) compiles the commands in. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define LOST 0x7FFC
uint32_t rd(uint32_t off);
void wr(uint32_t off, uint32_t val);
void wait_us(unsigned us);

/* Which register gives the pads back depends on the top: with a card 804 gives the outputs back to the bring-up core; without one 818 stops driving the pads, and 804 is a divider. */
void io_rest(void) {
    uint32_t k, n = rd(0x0C) >> 24 & 15, top = rd(0x87C);
    for (k = 0; k < n; k++) { wr(0x100 + 0x40 * k, 0); wr(0x12C + 0x40 * k, 0); }
    if (top == 0x43415244u) wr(0x804, 0);
    if (top == 0x4E4F4344u) wr(0x818, 0);
}

void io_line(char *line, FILE *out) {
    char *save = 0, *op = strtok_r(line, " \r\n", &save), *t;
    unsigned long a, n, k, have; uint32_t lost = rd(LOST);      /* a bitstream from before 2026-12-31 has no such register: DEAD both times */
    if (lost >> 16 == 0xFFFF || (lost & 0xFFFF) == 0xFFFF) { wr(LOST, 0); lost = rd(LOST); }      /* a counter that stands at its end counts nothing more */
    if (!op) { fprintf(out, "ok\n"); return; }
#define HEX ((t = strtok_r(0, " \r\n", &save)) ? strtoul(t, 0, 16) : 0)
#define DEC(d) ((t = strtok_r(0, " \r\n", &save)) ? strtoul(t, 0, 10) : (d))
    switch (op[0]) {
    case 'r': case 'R':
        a = HEX; n = DEC(1);
        for (k = 0; k < n; k++) fprintf(out, k ? " %x" : "%x", rd((uint32_t)(a + (op[0] == 'r' ? 4 * k : 0))));
        break;
    case 'w': a = HEX; n = HEX; wr((uint32_t)a, (uint32_t)n); fprintf(out, "ok"); break;
    case 'z': io_rest(); fprintf(out, "ok"); break;
    case 's': wait_us((unsigned)DEC(0)); fprintf(out, "ok"); break;
    case 'f':
        n = DEC(1); have = rd(0x60);
        if (rd(LOST) != lost) break;                                /* not a count: DEAD0060 */
        if (n > have) n = have;
        for (k = 0; k < n; k++) { uint32_t x = rd(0x68), y = rd(0x6C), z = rd(0x70); fprintf(out, "%x %x %x ", x, y, z); }
        break;
    case 'h':
        a = HEX; n = DEC(1);
        for (k = 0; k < n; k++) { wr(0x4C, (uint32_t)(a << 10 | k)); (void)rd(0x50); fprintf(out, "%x ", rd(0x50)); }
        break;
    default: fprintf(out, "bad");
    }
    fprintf(out, rd(LOST) == lost ? "\n" : " lost\n");
}

#ifndef SIMULATED
#include <fcntl.h>
#include <signal.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>
static volatile uint32_t *regs;
uint32_t rd(uint32_t off) { return regs[(off & 0xFFFF) >> 2]; }
void wr(uint32_t off, uint32_t val) { regs[(off & 0xFFFF) >> 2] = val; __sync_synchronize(); }
void wait_us(unsigned us) { struct timespec a; a.tv_sec = us / 1000000; a.tv_nsec = (long)(us % 1000000) * 1000; nanosleep(&a, 0); }
static volatile sig_atomic_t leaving;
static void on_signal(int s) { (void)s; leaving = 1; }
int main(int argc, char **argv) {
    static char buf[1 << 16];
    struct sigaction sig = {0}, was;
    int fd;
    if (argc < 2) { fprintf(stderr, "usage: timing_io BASE\n"); return 2; }
    fd = open("/dev/mem", O_RDWR | O_SYNC);
    if (fd < 0) { perror("/dev/mem"); return 1; }
    regs = mmap(0, 0x10000, PROT_READ | PROT_WRITE, MAP_SHARED, fd, (off_t)strtoul(argv[1], 0, 16));
    if (regs == MAP_FAILED) { perror("mmap"); return 1; }
    if (rd(0) != 0x54494D45u) { fprintf(stderr, "register 0 is %08x: this is not the timing bitstream\n", rd(0)); return 1; }
    sig.sa_handler = on_signal;                                 /* without SA_RESTART: a signal ends a read, a wait and a blocked answer too, and then the outputs go to rest */
    sigaction(SIGINT, 0, &was); if (was.sa_handler != SIG_IGN) sigaction(SIGINT, &sig, 0);
    sigaction(SIGTERM, &sig, 0); sigaction(SIGHUP, &sig, 0); sigaction(SIGPIPE, &sig, 0);
    printf("timing_io 1\n"); fflush(stdout);
    while (!leaving && fgets(buf, sizeof buf, stdin)) { io_line(buf, stdout); fflush(stdout); }
    io_rest();
    return 0;
}
#endif
