#!/usr/bin/env python3
"""test_io.py - the carrier's program sw/clfmc_io.c as it will run there: two processes, a lock, signals, a pipe that nobody reads; and sw/clfmc.py's side of the line: Ctrl-C and the Enter key.

    python3 gateware/bringup/tb/test_io.py [names]        some 15 s; builds build/io_double with gcc first. The board is two files (io_double.c)

tb/test_board.py has the program's commands compiled into the simulator, but not its main(): what is here is what a broken ssh, a kill or a second terminal meets."""
import concurrent.futures
import os
import pty
import signal
import struct
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
OUT = os.path.join(ROOT, "build", "io_double")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "sw"))
import clfmc                                                                      # noqa: E402

CMD = [os.path.join(OUT, "io"), "0", "mux", "74", "0"]


class Board:
    """A folder with the registers and the expanders."""
    def __init__(self):
        self.d = tempfile.mkdtemp(dir=OUT)
        open(self.p("mem.bin"), "wb").write(struct.pack("<I", 0x434C464D) + bytes(65532))
        open(self.p("exp.bin"), "wb").write(bytes(4096))

    def p(self, n):
        return os.path.join(self.d, n)

    def state(self):
        """(the mast feeds, the PA, the 50 ohm, the control register)"""
        e, m = open(self.p("exp.bin"), "rb").read(), open(self.p("mem.bin"), "rb").read()
        return e[17] & 3, e[1] & 8, e[34] & 0x7F, struct.unpack_from("<I", m, 0x14)[0] & 0x13

    def bus(self, how):
        with open(self.p("exp.bin"), "r+b") as f:
            f.seek(1024), f.write(bytes([how]))

    def off(self):
        assert self.state() == (0, 0, 0x7F, 0), self.state()


class Helper:
    def __init__(self, board, lease=0, hello=True):
        self.b = board
        self.p = subprocess.Popen(CMD, cwd=board.d, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if hello:
            assert self.p.stdout.readline() == "clfmc_io 2\n"
            self.kid = int(open("/proc/%d/task/%d/children" % (self.p.pid, self.p.pid)).read().split()[0])
            for s in ("i 21 0 1 2", "i 20 0 1 8", "i 22 0 2 7e c7", "a 500", "w 14 33", "l %d" % lease):       # a feed, the PA, one input without its 50 ohm, the transmitter
                assert self.ask(s) == "ok", s
            assert board.state() == (2, 8, 0x7E, 0x13)

    def ask(self, s):
        self.p.stdin.write(s + "\n"), self.p.stdin.flush()
        return self.p.stdout.readline().strip()

    def end(self, within, code):
        t = time.time()
        assert self.p.wait(within) == code, self.p.returncode
        return time.time() - t


def t_end_of_input():
    b = Board()
    h = Helper(b)
    h.p.stdin.close()
    h.end(2, 0), b.off()


def t_lease():
    b = Board()
    h = Helper(b, 1000)
    for _ in range(3):
        time.sleep(0.6)
        assert h.ask("k") == "ok" and b.state()[0] == 2
    assert 0.8 < h.end(3, 0) < 1.5
    b.off()


def t_signals():
    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        b = Board()
        h = Helper(b)
        h.p.send_signal(s)
        h.end(2, 0), b.off()


def t_child_killed():
    b = Board()
    h = Helper(b)
    os.kill(h.kid, signal.SIGKILL)
    h.end(2, 1), b.off()


def t_parent_killed():
    b = Board()
    h = Helper(b, 1000)
    h.p.kill(), h.p.wait()
    time.sleep(1.8)
    b.off()


def t_nobody_reads():
    """More answers than the pipe holds, and nobody takes them: a signal ends it, and so does the lease."""
    for how in ("signal", "lease"):
        b = Board()
        h = Helper(b, 1000 if how == "lease" else 0)
        h.p.stdin.write("R 98 200000\n"), h.p.stdin.flush()
        time.sleep(0.5)
        assert h.p.poll() is None
        if how == "signal":
            h.p.terminate()
        h.end(3, 0), b.off()


def t_long_answer():
    """An answer much longer than the pipe, read slowly, comes whole."""
    b = Board()
    h = Helper(b, 1000)
    h.p.stdin.write("R 0 60000\n"), h.p.stdin.flush()
    time.sleep(0.4)
    assert h.p.stdout.readline().split() == ["434c464d"] * 60000
    assert h.ask("r 0") == "434c464d"
    h.p.stdin.close(), h.end(2, 0), b.off()


def t_signal_in_a_wait():
    b = Board()
    h = Helper(b)
    h.p.stdin.write("s 8000000\n"), h.p.stdin.flush()
    time.sleep(0.3)
    h.p.terminate()
    assert h.end(2, 0) < 0.5
    b.off()


def t_dead_bus():
    b = Board()
    h = Helper(b)
    b.bus(1)
    h.p.stdin.close()
    h.end(3, 3)
    e = h.p.stderr.read()
    assert "NOT SWITCHED OFF: the 12 V of a mast feed" in e and "the power amplifier's supply" in e and "by hand" in e, e


def t_two_helpers():
    """A second one waits until the first has left, and does not touch what it has on; then it has the board alone, and nobody switches its things off."""
    b = Board()
    h = Helper(b, 1500)
    g = Helper(b, hello=False)
    time.sleep(1)
    assert b.state()[0] == 2
    assert g.p.stdout.readline() == "clfmc_io 2\n"
    b.off()
    assert h.p.wait(1) == 0
    for s in ("i 21 0 1 2", "l 20000"):
        assert g.ask(s) == "ok"
    time.sleep(1)
    assert b.state()[0] == 2
    g.p.stdin.close(), g.end(2, 0), b.off()
    assert "another clfmc_io" in g.p.stderr.read()


SCRIPT = """
import os, signal, sys, time
sys.path.insert(0, %r)
import clfmc
link = clfmc.Link(%r)
%s
"""


def script(b, text, **k):
    return subprocess.Popen([sys.executable, "-c", SCRIPT % (os.path.join(os.path.dirname(HERE), "sw"), CMD, text)], cwd=b.d, text=True, **k)


def t_ctrl_c():
    """Ctrl-C goes to the whole group of processes. The helper lives on, the next answers are its own, and what was half done is put back over the line."""
    b = Board()
    p = script(b, """
link.ask("i 22 0 2 7e c7")
try:
    try:
        print("go", flush=True)
        link.ask("s 1000000")
    finally:
        assert link.ask("r 0") == "434c464d" and link.ask("i 22 0 2 7f c7") == "ok"
except KeyboardInterrupt:
    print("stopped", open("exp.bin", "rb").read()[34], link.close())
""", stdout=subprocess.PIPE, start_new_session=True)
    assert p.stdout.readline() == "go\n"
    time.sleep(0.3)
    os.killpg(p.pid, signal.SIGINT)
    assert p.communicate()[0] == "stopped 127 True\n"
    b.off()


def t_enter():
    """An Enter typed before the question does not answer it; one typed afterwards does; no keyboard at all ends the run."""
    b = Board()
    a, z = pty.openpty()
    p = script(b, """
link.person("one")
time.sleep(0.5)
t = time.time()
link.person("two")
print("two after %.1f" % (time.time() - t), flush=True)
link.close()
""", stdin=z, stdout=subprocess.PIPE)
    text = ""
    while "one" not in text:
        text += p.stdout.read(1)
    time.sleep(0.2)
    os.write(a, b"\n\n\n")
    while "two" not in text:
        text += p.stdout.read(1)
    time.sleep(1.2)
    os.write(a, b"\n")
    after = float(p.communicate()[0].split("after")[1])
    assert 1.0 < after < 1.8, after
    b = Board()
    p = script(b, "link.person('one')", stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert "nobody is at the keyboard" in p.communicate()[1]
    b.off()


def one(name):
    try:
        globals()[name]()
    except Exception as e:
        return name, "%s: %s" % (type(e).__name__, e)
    return name, ""


def main():
    os.makedirs(OUT, exist_ok=True)
    subprocess.run(["gcc", "-O2", "-Wall", "-Wextra", "-o", CMD[0], os.path.join(HERE, "io_double.c")], check=True)
    want = sys.argv[1:] or sorted(n[2:] for n in globals() if n.startswith("t_"))
    bad = 0
    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        for name, what in ex.map(one, ["t_" + n for n in want]):
            bad += bool(what)
            print("%-22s %s" % (name[2:], "ok" if not what else "FAILED " + what))
    print("test_io: %d of %d passed" % (len(want) - bad, len(want)))
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
