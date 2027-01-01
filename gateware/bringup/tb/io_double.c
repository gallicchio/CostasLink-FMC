/* io_double.c - sw/clfmc_io.c whole, with its own main(), lock, signals and second process, on a PC: /dev/mem is the file mem.bin, and the kernel's I2C bus has five expanders in the file exp.bin,
 * 16 bytes each from 0x20 on. Byte 1024 of it: 1, nobody answers; 2, nobody answers and every try takes a second. For tb/test_io.py */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <glob.h>
#include <linux/i2c-dev.h>
#include <linux/i2c.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>
static int d_open(const char *p, int f) { return open(strcmp(p, "/dev/mem") ? "/dev/null" : "mem.bin", f & ~O_SYNC); }
static int d_ioctl(int fd, unsigned long rq, struct i2c_rdwr_ioctl_data *d) {
    static uint8_t *exp_;
    int a = d->msgs[0].addr, r, k, n;
    uint8_t *x;
    (void)fd; (void)rq;
    if (!exp_) exp_ = mmap(0, 4096, PROT_READ | PROT_WRITE, MAP_SHARED, open("exp.bin", O_RDWR), 0);
    if (exp_[1024] == 2) sleep(1);
    if (exp_[1024] || a < 0x20 || a > 0x24 || d->msgs[0].flags & I2C_M_RD) { errno = ENXIO; return -1; }
    x = exp_ + 16 * (a - 0x20); n = a >= 0x22 ? 2 : 1; r = d->msgs[0].buf[0];
    for (k = 1; k < d->msgs[0].len; k++) x[r + k - 1] = d->msgs[0].buf[k];
    if (d->nmsgs > 1) for (k = 0; k < d->msgs[1].len; k++) d->msgs[1].buf[k] = x[r + k < n ? r + k + n : r + k]; /* the pins follow the output registers */
    return 0;
}
static int d_glob(const char *p, int f, void *e, glob_t *g) { static char *v[1] = {(char *)"chan"}; (void)p; (void)f; (void)e; g->gl_pathc = 1; g->gl_pathv = v; return 0; }
static ssize_t d_readlink(const char *p, char *b, size_t n) { (void)p; (void)n; strcpy(b, "i2c-3"); return 5; }
#define open(p, f) d_open(p, f)
#define ioctl(a, b, c) d_ioctl(a, b, c)
#define glob(a, b, c, d) d_glob(a, b, c, d)
#define globfree(g) (void)(g)
#define readlink(a, b, c) d_readlink(a, b, c)
#include "../sw/clfmc_io.c"
