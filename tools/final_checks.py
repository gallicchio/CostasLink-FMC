#!/usr/bin/env python3
"""Every gate a routed board passes before the order, in one run, summarised.

    python3 tools/final_checks.py [build/trialX/CostasLink-FMC.kicad_pcb]

With a trial's board: it is copied into hardware/ first (the shipped board), with its placement, so that the release
and every check read the same file. Then, in order:
  0. the circuit's own build (build.py: the pin maps, the model's rules in every power state, the rules against
     their wired faults, the schematic read back through KiCad);
  1. DRC with the zones refilled (tools/drc.py; the filled board is saved beside the report); every net whole by
     real copper at every join (tools/thin_joins.py);
  2. the release: gerbers, drill, BOM, CPL, placement checks, the order page line by line, every part's stock of this
     hour (mfg/make_release.py);
  3. the launches and relief windows in the plotted gerbers (tools/launch_check.py);
  4. how far each bypass capacitor, each part of a chip's own small net and each switcher's inductor stands from
     the pin it serves (tools/pin_distance.py), and the latency path's copper (tools/fastpath_lengths.py);
     the rails' DC resistance and drop on the filled board (tools/rail_drop.py), and the narrowest place of each heavy net's way (tools/neck_check.py);
  5. the receive and transmit chains whole on the filled, routed copper (sim/aslaid/cascade.py), and stretch by stretch (chains.py); the receive pair's stability
     through the rail it shares (sim/aslaid/rail_loop.py); each reference
     clock's edge at the buffer through its line as routed (sim/clk_edge.py: 0.75 V/ns at every corner).
  5b. the synthesizers' loop filters' neighbours (tools/loop_pickup.py) and the LO's step at each logic edge beside
      them (sim/loop_filter_pickup.py: 0.5 degree at most);
  6. the parts' temperatures at 2 m/s and more (sim/thermal.py, the README's fan).
It exits 1 when any gate is not met.
Each step's last lines are printed; the run stops at nothing, so one report shows every gate.
The steps that make the board and the release run one after another. The checks that only read them run FINAL_CHECKS_JOBS at a
time (4 by default), printed in the same order.
"""
import concurrent.futures
import contextlib
import hashlib
import os
import shutil
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EM = os.path.expanduser("~/.local/micromamba/envs/em/bin/python")
sys.path.insert(0, os.path.join(ROOT, "gen"))
import board_info as BI                                                 # noqa: E402


NOT_MET = []      # (gate, why): a non-zero exit, or a line of its output that says FAIL, UNREACHED or OVER


JOBS = int(os.environ.get("FINAL_CHECKS_JOBS", "4"))                    # how many of side_by_side()'s gates run at once
WAITING = None    # inside side_by_side(): the steps collected so far


def run(cmd, env=None):
    e = dict(os.environ)
    e.update(env or {})
    t0 = time.time()
    return subprocess.run(cmd, cwd=ROOT, env=e, capture_output=True, text=True), time.time() - t0


def step(name, cmd, env=None, tail=14, after=None):
    """One gate: run it, print the end of what it says, note a failure. Inside side_by_side() it is only put on the list; `after`
    then names the step (its script) whose output it reads."""
    if WAITING is not None:
        WAITING.append((name, cmd, env, tail, after))
        return None
    return report(name, cmd, tail, *run(cmd, env))


@contextlib.contextmanager
def side_by_side():
    """The steps given inside only read the board and the release and each write a report of their own, so they do not wait for one
    another (2026-12-28): JOBS at a time, printed in the order given. The board is hashed before and after: a step that writes to
    it does not belong here, and that is a gate not met."""
    global WAITING
    WAITING = []
    try:
        yield
        todo, WAITING = WAITING, None
        def digest():
            return hashlib.sha256(open(BI.PCB, "rb").read()).hexdigest()
        was = digest()
        with concurrent.futures.ThreadPoolExecutor(JOBS) as pool:
            jobs = []

            def one(cmd, env, first):
                for f in first:
                    f.result()
                return run(cmd, env)
            for name, cmd, env, tail, after in todo:
                first = [f for (_, c, _, _, _), f in zip(todo, jobs) if c[1] == after]
                assert len(first) == (1 if after else 0), (name, after)
                jobs.append(pool.submit(one, cmd, env, first))
            for (name, cmd, env, tail, after), f in zip(todo, jobs):
                report(name, cmd, tail, *f.result())
        if digest() != was:
            NOT_MET.append(("the board left alone by the checks", "a step that runs side by side with others wrote to it"))
    finally:
        WAITING = None


def report(name, cmd, tail, r, seconds):
    print("== %s: %s" % (name, " ".join(os.path.relpath(c, ROOT) if c.startswith(ROOT) else c for c in cmd)), flush=True)
    lines = (r.stdout + r.stderr).strip().splitlines()
    for ln in lines[-tail:]:
        print("   " + ln[:230])
    print("   (exit %d; %.0f s)" % (r.returncode, seconds), flush=True)
    # what the tail may have cut off (2026-11-27: the rails' gate printed "UNREACHED" for 27 pins on lines above its
    # last eight, and the chains' gate prints FAIL and exits 0)
    said = [ln.strip() for ln in lines if any(k in ln for k in ("FAIL", "UNREACHED", "OVER ", "Traceback"))]
    if r.returncode or said:
        NOT_MET.append((name, said[0][:200] if said else "exit %d" % r.returncode))
    return r.returncode


def main():
    if len(sys.argv) > 1:
        src = os.path.abspath(sys.argv[1])
        shutil.copy(src, BI.PCB)
        for f in ("placement.json",):
            p = os.path.join(os.path.dirname(src), f)
            if os.path.exists(p):
                shutil.copy(p, os.path.join(ROOT, "build", f))
        print("final_checks: %s -> %s" % (os.path.relpath(src, ROOT), os.path.relpath(BI.PCB, ROOT)))
    # the circuit's own gates first (2026-11-26: the fault tests had been failing for a day on a reference clash,
    # unseen, because no release run included them)
    # the generator's frame (the board's corner at 0, 0) for every tool that reads the floorplan's coordinates; the
    # board goes back onto its page as the last step (tools/page_fit.py)
    step("the board in the generator's frame", [sys.executable, "tools/page_fit.py", "--undo", BI.PCB], tail=1)
    step("the model, its rules, the fault tests, the schematic read back", [sys.executable, "build.py"], tail=10)
    # the PDF Jason reads: no two words on one another (CLAUDE_PCB.md section 4)
    step("the schematic's PDF: no word over another", [sys.executable, "tools/sch_text_check.py"], tail=6)
    # its comments speak of parts, nets and chips that are there (2026-12-29)
    step("the schematic's comments name what is there", [sys.executable, "tools/sch_words_check.py"], tail=8)
    subprocess.run([sys.executable, os.path.join(ROOT, "gen", "project.py")], cwd=ROOT, capture_output=True)
    # the model's parts, values and what is fitted, as the release and the extraction read them (2026-11-27: a
    # capacitor made a place after the routing was still in the BOM and in the chains' model: this file is written
    # when a board is generated, and none had been since)
    step("the model's parts for the release", [sys.executable, "gen/board.py", "--input"], tail=2)
    step("the loop's zero is there, and the loop is stable", [sys.executable, "sim/lock/analog_loop.py"], tail=1)
    step("the DC jack works over its label's range", [sys.executable, "tools/jack_range.py"], tail=2)
    step("each converter's coil holds the converter's current limit", [sys.executable, "tools/coil_limit.py"], tail=3)
    step("the parts added after the routing", [sys.executable, "tools/add_parts.py", BI.PCB], tail=2)
    step("fix-ups that need no routing", [sys.executable, "tools/post_fixups.py", BI.PCB], tail=3)
    step("the supplies widened into pours on their own layer", [sys.executable, "tools/rail_pours.py", BI.PCB], tail=3)
    # rev A's REVB R1: a track carrying more than its width allows is widened where there is room (rail_drop judges)
    step("narrow tracks under heavy current widened", [sys.executable, "tools/widen_heavy.py", BI.PCB], tail=4)
    # the switch nodes and the DC jack's path: nets rail_drop does not judge, or judges only at their long tracks (2026-12-24)
    step("each ampere's way widened where it is too narrow", [sys.executable, "tools/neck_check.py", "--fix", BI.PCB], tail=1)
    # the stack-up, finish, revision and date in the board file, so that the Gerber job file says what is ordered
    step("ink between the jacks' metal bodies and the tracks under them", [sys.executable, "tools/shell_ink.py", BI.PCB], tail=2)
    step("the board file says what is ordered", [sys.executable, "tools/board_facts.py", BI.PCB], tail=1)
    step("DRC", [sys.executable, "tools/drc.py", BI.PCB], tail=24)
    filled = os.path.join(ROOT, "build", "drc", BI.NAME + ".kicad_pcb")
    if os.path.exists(filled):
        shutil.copy(filled, BI.PCB)               # ship the board as DRC refilled and checked it (CLAUDE_PCB.md section 5)
        rep = os.path.join(ROOT, "build", "drc", "drc.json")
        if os.path.exists(rep):
            shutil.copy(rep, os.path.join(BI.CHECKS, "drc.json"))        # and its report beside the other checks
    with side_by_side():
        step("no net held together by two shapes' edges", [sys.executable, "tools/thin_joins.py", BI.PCB], tail=8)
        step("no neck in a way that carries an ampere", [sys.executable, "tools/neck_check.py", BI.PCB], tail=1)
        # the board against the redrawn schematic, part for part and pad for pad (KiCad's own parity)
        step("the board carries what the schematic draws", [sys.executable, "tools/parity_check.py", BI.PCB], tail=12)
        step("no RF net detoured", [sys.executable, "tools/detour_check.py", BI.PCB], tail=3)
        step("every 50 ohm line at its width on the top", [sys.executable, "tools/rf_width.py", BI.PCB], tail=3)
        step("ground under every chain line", [sys.executable, "tools/ref_plane.py", BI.PCB], tail=3)
        # rev A's REVB row 5: the reference clocks kept 0.5 mm from the transmit baseband
        step("the references clear of the transmit baseband", [sys.executable, "tools/ref_clear.py", BI.PCB], tail=4)
        step("the ground's own copper: joined, beside the lines, at the antenna jacks", [EM, "tools/ground_check.py", BI.PCB], tail=8)
        step("no joint that holds by a touch, no two nets that do", [EM, "tools/etch_check.py", BI.PCB], tail=8)
        step("the serial clock's edge passes each chip's threshold once", [EM, "sim/slow_lines.py", BI.PCB], tail=2)
    step("release", [sys.executable, "mfg/make_release.py"], tail=6)
    with side_by_side():
        # the owner's pass criterion of 2026-12-26 (Prompt 133): the maker's outline where JLCPCB has drawn nothing
        step("every footprint compared with its part", [sys.executable, "tools/check_lands.py", BI.PCB, "gen/lands.json", "--report", os.path.join(BI.RELEASE, "FOOTPRINT_CHECK.txt")], tail=4)
        step("every edge jack at the board's edge, its legs on their own faces", [sys.executable, "tools/jack_lands.py", BI.PCB], tail=4)
        step("launches in the gerbers", [EM, "tools/launch_check.py"], tail=12)
        step("every bypass, feedback and switch-node part, and every part placed by its pin, at that pin", [sys.executable, "tools/pin_distance.py", BI.PCB], tail=12)
        step("every part of a hand-placed cell the way round its cell says", [sys.executable, "tools/cell_pads.py", BI.PCB], tail=6)
        step("the fast path is rev B's, copper and parts", [sys.executable, "tools/fastpath_same.py", BI.PCB], tail=6)
        step("the latency path's copper", [sys.executable, "tools/fastpath_lengths.py", BI.PCB], tail=12)
        # every pair laid as a pair: one layer set, equal vias, legs within 0.10 mm, no crossing, most of it coupled
        # (tools/pair_skew.py, which allowed 30 and 40 ps between a pair's legs, is gone with the copper it measured)
        step("every differential pair laid as a pair", [sys.executable, "tools/pair_check.py", BI.PCB], tail=36)
        step("every pair's legs on the right chip pins, connector to chip", [sys.executable, "tools/pair_polarity.py"], tail=3)
        step("vias standing in pads (for the order's via covering)", [sys.executable, "tools/via_in_pad.py", BI.PCB], tail=4)
        step("a solder-mask dam JLCPCB can make between every two nets' pads", [sys.executable, "tools/mask_dams.py", BI.PCB], tail=6)
        zipped = os.path.join(BI.RELEASE, "%s_rev%s_gerbers.zip" % (BI.NAME, BI.REV))
        step("the plotted mask: webs of 0.10 mm, 0.09 mm from an opening to other copper", [sys.executable, "tools/mask_plotted.py", zipped], tail=8)
        step("the plotted mask's check finds six planted faults", [sys.executable, "tools/mask_plotted.py", zipped, "--planted"], tail=7)
        # the plotted copper as a tester's needles see it: neither KiCad nor the board file in between
        step("the plotted copper joins what the circuit joins", [sys.executable, "tools/net_plotted.py", zipped], tail=8)
        step("that check finds three planted faults", [sys.executable, "tools/net_plotted.py", zipped, "--planted"], tail=5)
        # every part that fits its pads turned round has a pin-1 (cathode) mark left on the silkscreen, nothing printed
        # over it (2026-11-27: 67 of 80 library marks had a reference designator across them)
        step("which way round each part goes, on the silkscreen", [sys.executable, "tools/silk_marks.py", BI.PCB], tail=8)
        step("copper in every fiducial, every silkscreen text on the board and uncut, the right revision and date, and six planted faults found", [sys.executable, "tools/marks_check.py", BI.PCB, "--planted"], tail=7)
        step("rails", [EM, "tools/rail_drop.py", filled], tail=8)
        # the temperatures with the fan the README asks for (2 m/s and more), on the board's own outline (design review
        # round 1, 2026-12-16: the model was a 120 mm plate, the PA off it, its temperature NaN, and no gate ran it)
        step("temperatures at 2 m/s and more", [EM, "sim/thermal.py", "--pcb", BI.PCB], tail=4)
        step("the same from 15 V at the DC jack, both mast feeds loaded", [EM, "sim/thermal.py", "--jack", "15", "--pcb", BI.PCB], tail=4)
        # each stretch between two devices by itself, against its maker's circuit and in 50 ohm; the two antenna jacks' stretches make an echo in the
        # antenna's cable (2026-12-29: 10 to 13 dB of return at both, seen by no gate, the whole chain's gain within its limit all the same)
        step("each stretch of the chains, and both antenna jacks matched", [EM, "sim/aslaid/chains.py"], env={"ASLAID_PCB": filled}, tail=4)
        step("chains whole", [EM, "sim/aslaid/cascade.py"], env={"ASLAID_PCB": filled}, tail=16)
        # each amplifier is stable alone; the receive pair shares a rail, and its bias strips as routed are part of a loop (2026-12-29)
        step("the receive pair stable through its shared rail", [EM, "sim/aslaid/rail_loop.py"], env={"ASLAID_PCB": filled}, tail=8)
        # the reference clocks' edges at the buffer through the lines as routed (2026-12-10: the lines had been typed in
        # from the fan header's route and carried through two routes from scratch)
        step("each reference clock's edge at the buffer", [EM, "sim/clk_edge.py"], tail=2)
        # the synthesizers' loop filters against the logic lines beside them, measured on this board and simulated with
        # the loop closed (2026-12-09: the simulation had carried the board of 2026-11-27's couplings by hand, and the
        # route of that day had MISO_M beside CP_TX: 2.2 degrees of the transmit LO at each edge)
        step("the loop filters' neighbours", [sys.executable, "tools/loop_pickup.py", BI.PCB], tail=1)
        step("no logic edge moves a synthesizer's LO", [EM, "sim/loop_filter_pickup.py"], tail=3, after="tools/loop_pickup.py")
    # what KiCad's 3D viewer shows: a model for every part (KiCad's own of the same package, or this project's plain
    # body), then the board onto its page with its title block (the release above plotted against the board's own
    # origin, so its files do not change)
    step("a 3D model for every part", [sys.executable, "tools/models3d.py", BI.PCB], tail=3)
    step("every 3D model resolves", [sys.executable, "tools/models3d.py", "--check", BI.PCB], tail=3)
    step("the board on its page", [sys.executable, "tools/page_fit.py", BI.PCB], tail=1)
    print("== final_checks: %s" % ("every gate met" if not NOT_MET else "%d gates not met:" % len(NOT_MET)))
    for name, why in NOT_MET:
        print("   %s: %s" % (name, why))
    # a non-zero exit when any gate is not met, so that a script or a person reading only the status sees it (design
    # review round 1: Kimi K3.1 Pro's E6-1). C5 is knowingly not met (docs/DESIGN_NOTES.md 19.1), so this is 1 today.
    return 1 if NOT_MET else 0


if __name__ == "__main__":
    sys.exit(main())
