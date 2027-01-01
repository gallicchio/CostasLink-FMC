#!/usr/bin/env python3
"""Do the README, the tutorials, the hand-off and the clips still say what the simulations gave?

    python3 docs/tutorials/check_numbers.py            every sentence below against the JSON file its number came from (a second); exit 1 on a difference
    python3 docs/tutorials/check_numbers.py prove      change each number in turn, in memory, and see that the check notices

The numbers are typed into sentences by hand. On 2026-12-29 one capacitor changed and about sixty of them went stale. Run this after
any simulation has been run again. A row: the file, a pattern with one group for each number, and the values. A number may differ from its value by six
tenths of its last printed digit, or by the third entry where the text says "about". A pattern that is not found is a fault too: the
sentence was changed and its row must follow."""
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
N = r"([\d.]+)"
T1, T2, T3 = ("docs/tutorials/" + n for n in ("1_a_radio_that_answers_in_twelve_nanoseconds.md", "2_sharing_time_across_the_link.md", "3_from_concept_to_copper.md"))
ANIMS, NOTES = "docs/tutorials/anims.py", "sim/concept/NOTES.md"


def load(p):
    return json.load(open(os.path.join(ROOT, p)))


def pulse(w):
    """how long the wrong answer lasts on the chip, in ns: its edges at half height"""
    t, y = w["t_ps"], w["stays_0"]
    a, b = [t[i] + (0.5 - y[i]) / (y[i + 1] - y[i]) * (t[i + 1] - t[i]) for i in range(len(t) - 1) if (y[i] - 0.5) * (y[i + 1] - 0.5) < 0]
    return (b - a) / 1000


def rows():
    chip = load("gateware/fastpath/chip/measured.json")
    slow = {q["net"]: q["ratio"] for q in chip["against_vivado"]}
    part = [min(slow["ruler, mostly wire"], slow["a0, out of a pin and in"]), slow["one gate of the chain"]]
    answer = next(t for t, y in zip(chip["waves"]["t_ps"], chip["waves"]["answers_12"]) if y > 0.5) / 1000
    lat, snr, edge, bb = load("sim/concept/latency.json"), load("sim/concept/snr_needed.json"), load("sim/concept/edge.json"), load("sim/baseband.json")
    audit, sens = load("sim/twtt/revc/audit.json"), load("sim/field/chain_sens.json")
    lo, typ, hi = lat["total_ns"]
    q = load("gateware/fastpath/wires/measured.json")["wires"]
    one = [v["one_way_ns"] for v in q.values()]
    wires = dict(mean=sum(one) / len(one), n=len(one), spread=max(one) - min(one), out_p=q["out_p"]["one_way_ns"])
    g3, g5 = snr["grids"]["3x3"], snr["grids"]["5x5"]
    n3, n5 = g3["need_corner_db"], g5["need_corner_db"]
    d3, d5 = 32.1, 36.2                                                 # the documents' needs (sim/concept/NOTES.md, section 1), kept on purpose: between 1 ns of waiting and none
    assert n3["strobe_1_ns"] < d3 < n3["plain"] and n5["strobe_1_ns"] < d5 < n5["plain"], "the documents' needs do not hold any more"
    last = {g: [v[1] for v in q["noiseless_first_and_last_crossing_ns"].values()] for g, q in (("3x3", g3), ("5x5", g5))}
    l3, l5 = (min(last["3x3"]), max(last["3x3"])), (min(last["5x5"]), max(last["5x5"]))
    wrong = g5["longest_wrong_pattern_ns"]
    built, empty = edge["rev_c"]["as built"], edge["rev_c"]["with the four places empty"]
    mark, sw = audit["marks"][0]["with_stamps_ps"], audit["marks"][1]["with_stamps_ps"]
    rx, tx = sens["times"]["0"]["rx"]["gain_db"]["5.80"], sens["times"]["0"]["tx"]["gain_db"]["5.80"]
    # the range: +20 dBm, 24 dBi each side, 4 dB allowed, a 3 dB noise figure in 200 MHz, 6 dB held back
    sn_1km = 20 + 48 - 4 - (20 * math.log10(1e3) + 20 * math.log10(5.8e9) - 147.55) - (-174 + 3 + 10 * math.log10(200e6))
    km = [10 ** ((sn_1km + pa - 6 - d) / 20) for pa in (0, 7) for d in (d3, d5)]
    air, quiet = load("sim/concept/over_the_air.json"), load("gateware/fastpath/settle_check.json")["quiet"]
    pts = load("sim/concept/points.json")["grids"]
    own = load("sim/concept/own_transmitter.json")
    ph = load("sim/concept/photons.json")
    occ = load("sim/concept/occupied.json")["grids"]["3x3"]
    lab = load("sim/concept/measured_air.json")
    flt = load("gateware/bringup/tb/faults_revC.json")
    assert flt["unknown"] == 0, "a planted fault that nothing notices has no written reason"
    tests = sum(ln.startswith("def t_") for ln in open(os.path.join(ROOT, "gateware/bringup/tb/test_board.py")))
    model = [int(v) for v in re.search(r"(\d+) parts, (\d+) nets", open(os.path.join(ROOT, "docs/MODEL_CHECKS.md")).read()).groups()]
    every = {(q["grid"], q["copy_db"], q["settled_for_ns"]): q["messages"] - q["right"] for q in load("sim/concept/everything.json")["rows"]}
    assert every["3x3", "5.25 GHz", 1.2] == every["3x3", "5.75 GHz", 1.2] == 0, "Tutorial 1 says that all 14 400 came right"
    iso = [own["isolation"]["%s, %d m, 500 MHz" % k][0] for k in (("3x3", 300), ("5x5", 1000))]
    horn, dish_ = air["rooms"]["horns 15 dBi"], air["rooms"]["dishes 24 dBi"]
    pc = lambda q: [100 * q["rooms_that_work"][g] for g in ("3x3", "5x5")]  # noqa: E731
    up = {q["d"]: q["h"] for q in reversed(air["outdoors"])}             # the first height of each distance: one Fresnel radius
    wifi = air["others"]["cases"]
    assert all(v == 1.0 for q in (horn, dish_) for v in q["rooms_that_work_with_both_cures"].values()), "the texts say that both cures rescue every room"
    m1, m0 = (bb["check"]["margins by the sheet's curves: phase (degrees), gain (dB), at MHz"]["this board, " + k] for k in ("1 pF", "0.5 pF fitted"))
    table = [
        ("README.md", r"The sum is \*\*%s ns typical\*\*, and about 13 ns once" % N, [typ]),
        ("README.md", r"on either side of it gave %s and %s ns; they show" % (N, N), [lo, hi]),
        ("README.md", r"\*\*%s ns typical\*\* \(%s and %s in two cases" % (N, N, N), [typ, lo, hi]),
        ("README.md", r"comparators, 10 to 90 %% \| %s ns, with 10 to %s %%" % (N, N), [lat["edge_10_90_ns"]["at_comparators"], built["over"]]),
        ("README.md", r"\| %s dB for the 3 x 3 grid, %s dB for the 5 x 5: one false" % (N, N), [d3, d5]),
        ("README.md", r"%s dB at the peak and the 5 x 5 %s \(one" % (N, N), [d3, d5]),
        ("README.md", r"\(%s at 5\.8\), as laid, a 3 dB pad" % N, [rx]),
        ("README.md", r"\(%s at 5\.8\), as laid \|" % N, [tx]),
        ("README.md", r"one way \| %s ps rms at 38 dB of signal to noise, %s ps through" % (N, N), [mark, sw]),
        ("README.md", r"no amplifiers \| \*\*%s km\*\* \| %s km \|" % (N, N), km[:2]),
        ("README.md", r"\+27 dBm PA and an LNA at each dish \| \*\*%s km\*\* \| %s km" % (N, N), km[2:]),
        ("README.md", r"%s dB of\s+signal to noise at 1 km" % N, [sn_1km]),
        ("README.md", r"are decided %s to %s ns after the edge reaches the far modulator, the 5 x 5 grid's in\s+%s to %s ns" % (N, N, N, N), [l3[0], l3[1], l5[0], l5[1]]),
        ("HANDOFF.md", r"\*\*The grids need %s dB \(3 x 3\) and %s dB \(5 x 5\)\*\*" % (N, N), [d3, d5]),
        ("HANDOFF.md", r"with 1 ns %s and %s, with none %s and %s\)" % (N, N, N, N), [n3["strobe_1_ns"], n5["strobe_1_ns"], n3["plain"], n5["plain"]]),
        ("README.md", r"receiver: %s to %s dB in all, by grid and distance" % (N, N), [iso[0] + own["edges"]["500"]["3x3"]["sending"], iso[1] + own["edges"]["500"]["5x5"]["sending"]]),
        ("README.md", r"ahead of the receive jack must, and it adds %s to %s ns" % (N, N), [own["least"][k]["adds_ns"] for k in ("900 MHz, 10 dB", "500 MHz, 25 dB")]),
        ("sim/concept/NOTES.md", r"the width that holds 99 %% of what they add \| \*\*%s MHz" % N, [occ["width_99_percent_MHz"]]),
        ("sim/concept/NOTES.md", r"only under about %s 000 messages a second" % N, [occ["messages_a_second_for_minus27_at_137_MHz"] / 1000]),
        ("README.md", r"no wrong answer in %s 200 simulated messages of the 3 x 3 grid" % N, [-0.2 + sum(r["messages"] for r in load("sim/concept/everything.json")["rows"] if r["grid"] == "3x3" and r["must"] == 1.0 and r["right"] == r["messages"]) / 1000]),
        ("README.md", r"spends %s ns between the mirror and the plug \(measured\), %s ns for the way in" % (N, N), [lab["passing"]["one_pass_ns"], 2 * lab["passing"]["one_pass_ns"]]),
        ("README.md", r"measured 19 to 22 each, which makes %s to 1\.9 km of\s+the 2\.0" % N, [km[0] * min(v["range_times"] for k, v in lab["gain"].items() if k != "5.50")]),
        ("docs/tutorials/1_a_radio_that_answers_in_twelve_nanoseconds.md", r"One pass through a dish takes %s ns" % N, [lab["passing"]["one_pass_ns"]]),
        ("docs/tutorials/1_a_radio_that_answers_in_twelve_nanoseconds.md", r"so %s ns come on top of the card's %s\." % (N, N), [2 * lab["passing"]["one_pass_ns"], typ]),
        ("docs/tutorials/1_a_radio_that_answers_in_twelve_nanoseconds.md", r"1\.65 ns in place of 1\.2 \(13\.5 ns for the answer\)\. Then %s of 7200" % N, [every["5x5", "5.75 GHz", 1.65]]),
        ("sim/concept/NOTES.md", r"\*\*They make a copy of their own: -%s dB, %s ns late" % (N, N), [-min(c["db"] for c in lab["copies"]["as measured"]), max(c["late_ns"] for c in lab["copies"]["as measured"])]),
        ("sim/concept/NOTES.md", r"at least %s and %s are left\*\*" % (N, N), [min(r[g]["cured"] for r in lab["rows"]) for g in ("3x3", "5x5")]),
        ("README.md", r"its quick edges make it %s MHz wide" % N, [round(occ["width_99_percent_MHz"], -1)]),
        (T1, r"one step of the grid is %s million photons" % N, [ph["photons_in_one_step"] / 1e6]),
        (T1, r"with 25 K of noise in all, adds %s\. So a telescope averages:\s+over a million looks for that source, which is %s ms" % (N, N), [round(ph["a_telescope_of_25K_photons"], -1), 1000 * ph["seconds_1Jy"]]),
        (T1, r"adds %s ns to the answer \(computed\)" % N, [own["least"]["500 MHz, 25 dB"]["adds_ns"]]),
        ("HANDOFF.md", r"needs %s to %s dB between TX and RX \(61 to 88 with the edges of its own answers counted\), and a filter ahead of RX adds %s to %s ns" % (N, N, N, N), iso + [own["least"][k]["adds_ns"] for k in ("900 MHz, 10 dB", "500 MHz, 25 dB")]),
        ("HANDOFF.md", r"ranges are %s and %s km bare, %s and %s km with" % (N, N, N, N), km),
        ("HANDOFF.md", r"\*\*The turnaround is %s ns typical \(%s to %s\)" % (N, N, N), [typ, lo, hi]),
        (T1, r"They add up to %s ns \(estimated; %s to %s ns" % (N, N, N), [typ, lo, hi]),
        (T1, r"In that time light goes %s m" % N, [0.2998 * typ]),
        (T1, r"time: %s ns there and back, %s ns one way \(measured on a ZCU102, on %s pins, all alike to %s ns" % (N, N, N, N), [2 * wires["mean"], wires["mean"], wires["n"], wires["spread"]]),
        (T1, r"in from the plug and out to it: 3\.1 ns of the %s, with" % N, [typ]),
        (ANIMS, r"There and back in %s ns: so the wire is %s ns long" % (N, N), [2 * wires["out_p"], wires["out_p"]]),
        (T1, r"3 x 3 grid needs %s dB, and the 5 x 5 grid %s dB" % (N, N), [d3, d5]),
        (T1, r"crosses two thresholds, and for %s ns between" % N, [wrong]),
        (T1, r"%s km and the 5 x 5 grid %s km\. A \+27 dBm amplifier and a low-noise amplifier at each dish take that to %s and\s+%s km" % (N, N, N, N), km),
        (T1, r"is %s ns after the edge reaches the far modulator" % N, [sum(l3) / 2]),
        (T1, r"the 5 x 5 grid keeps %s of its half step of 0\.50, before noise and trembling, in 99 boards of 100, even 10 °C away from\s+where the leak was trimmed; the 3 x 3 grid keeps %s \(" % (N, N), [pts[g]["all"]["messages, 10 C"]["left_1pct"] for g in ("5x5", "3x3")]),
        ("docs/SIMULATION_PLAN.md", r"the 3 x 3 grid keeps %s of its half step or more, 20 C after the leak was trimmed\. The 5 x 5 keeps %s within 10 C" % (N, N), [pts["3x3"]["all"]["messages, 20 C"]["left_1pct"], pts["5x5"]["all"]["messages, 10 C"]["left_1pct"]]),
        (T1, r"else above: %s ns typical \(about 13 with a settling delay\), %s and %s dB, %s km" % (N, N, N, N), [typ, d3, d5, km[0]]),
        (T2, r"a link with %s ps of noise on each mark" % N, [mark]),
        (T2, r"One mark is good to %s ps across a room" % N, [mark]),
        (T3, r"receive chain has %s dB at 5\.8 GHz and the transmit chain %s dB" % (N, N), [rx, tx]),
        (T3, r"with 1 pF only %s dB" % N, [m1[1]], 0.15),
        (T3, r"loop %s dB too weak to keep itself going" % N, [m0[1]]),
        (NOTES, r"\| \*\*total\*\* \| \*\*%s\*\* \| \*\*%s\*\* \| \*\*%s\*\* \|" % (N, N, N), [lo, typ, hi]),
        (NOTES, r"the plain table\) \| %s dB \| %s \| %s \|" % (N, N, N), [snr["need_idle_db"]["plain"], n3["plain"], n5["plain"]]),
        (NOTES, r"it waits 1 ns \| %s \| %s \| %s \|" % (N, N, N), [snr["need_idle_db"]["strobe_1_ns"], n3["strobe_1_ns"], n5["strobe_1_ns"]]),
        (NOTES, r"0\.5 pF in them \(the board now\)\*\* \| %s %%, [\d.]+ step \| %s MHz" % (N, N), [built["over"], bb["paths"]["receive path alone, as built"]["noise_MHz"]]),
        ("docs/TIME_TRANSFER.md", r"33 ps rms at 30 dB, %s at 38 \(across the lab\)" % N, [mark]),
        (ANIMS, r"each read to %s ps\. Their mean improves" % N, [mark]),
        (ANIMS, r"right in the end, but wrong for %s ns: long enough" % N, [wrong]),
        (ANIMS, r"The comparator has answered: %s ns after the step\." % N, [lat["modelled_legs_ns"]["rx_edge"] + lat["modelled_legs_ns"]["comparator"]]),
        (ANIMS, r"At %s dB: once an hour" % N, [d3]),
        ("sim/concept/NOTES.md", r"with nothing across the 402 ohm it would be %s MHz" % N, [bb["paths"]["with those four places empty"]["noise_MHz"]]),
        (T3, r"brings the\s+%s of a step down to %s\." % (N, N), [2 * empty["over"] / 100, 2 * built["over"] / 100], 0.05),
        (T1, r"send back a copy %s dB down, a twentieth of the power; dishes make it %s dB" % (N, N), [-horn["strongest_echo_db"][1], -dish_["strongest_echo_db"][1]]),
        (T1, r"For dishes 1 km apart that is %s m above" % N, [up[1000.0]]),
        (NOTES, r"horns, 15 dBi \| -%s dB \| %s %% / %s %%" % (N, N, N), [-horn["strongest_echo_db"][1]] + pc(horn)),
        (NOTES, r"dishes, 24 dBi \| -%s dB \| all / %s %%" % (N, N), [-dish_["strongest_echo_db"][1], pc(dish_)[1]]),
        (NOTES, r"mean allowed at the jack -%s dBm\) \| %s km /" % (N, N), [-wifi[0]["allowed_mean_dBm"], wifi[0]["keep_away_m"]["in the beam"] / 1000]),
        (NOTES, r"mean allowed at the jack -67 dBm\) \| [\d.]+ km / %s m \|" % N, [wifi[0]["keep_away_m"]["beside it"]], 5),
        ("docs/ROOF_AND_LAB.md", r"%s m at 300 m, %s m at 1 km, %s m at 2 km" % (N, N, N), [up[300.0], up[1000.0], up[2000.0]]),
        ("docs/EXPERIMENT_SETUP.md", r"may be -67 dBm at the jack: an outdoor access point %s m to the side" % N, [wifi[0]["keep_away_m"]["beside it"]], 5),
        ("docs/research/FASTPATH_TIMING.md", r"cuts the answer %s to %s ns after it began" % (N, N), quiet["answer_lasts_ns"]),
        ("README.md", r"held back a wrong answer that lasted %s ns without them" % N, [pulse(chip["waves"])]),
        ("docs/research/FASTPATH_TIMING.md", r"say the wrong thing for %s ns through the plain table" % N, [pulse(chip["waves"])]),
        ("docs/research/FASTPATH_TIMING.md", r"fast corner and takes %s to %s of its slow one" % (N, N), part),
        ("docs/research/FASTPATH_TIMING.md", r"the chain, 2, 12 and 24 gates \| %s, %s, %s \| %s, %s, %s \| %s, %s, %s \|" % ((N,) * 9), [chip["chain"][k][n - 1] / 1000 for k in ("go_ps", "vivado_slow_ps", "vivado_fast_ps") for n in (2, 12, 24)]),
        ("docs/research/FASTPATH_TIMING.md", r"a lone peak of noise %s, %s and %s ns" % (N, N, N), [chip["peak_let_through_ps"][k] / 1000 for k in ("4", "8", "12")]),
        ("HANDOFF.md", r"pins take %s to %s of Vivado's slow corner" % (N, N), part),
        (T1, r"gates and wires take %s to %s of the slow\s+chip's time" % (N, N), part),
        (T1, r"does so %s ns after the first comparator" % N, [answer]),
        # what is counted: the planted faults, the simulated board's tests, the model's parts and nets
        ("README.md", r"stops on (\d+) of (\d+) faults planted", [flt["stopped"], flt["faults"]]),
        ("README.md", r"\((\d+) parts, (\d+) nets\)", model),
        ("README.md", r"8 layers, (\d+) parts", model[:1]),
        (T3, r"model in Python: (\d+) parts and (\d+) nets", model),
        (T3, r"board: (\d+) tests; it stops on (\d+) of (\d+) planted", [tests, flt["stopped"], flt["faults"]]),
        (T3, r"named fault on (\d+) of them. For (\d+) only the simulator complains. (\d+) go unseen", [flt["stopped"], flt["model_only"], flt["known"]]),
        ("gateware/bringup/README.md", r"stops on (\d+) of (\d+) planted faults of rev C", [flt["stopped"], flt["faults"]]),
        ("gateware/bringup/README.md", r"In (\d+) more only the simulator complains. (\d+) have a written reason", [flt["model_only"], flt["known"]]),
        ("HANDOFF.md", r"passes its (\d+) tests with rev C's program, and its acceptance run stops on (\d+) of (\d+) planted", [tests, flt["stopped"], flt["faults"]]),
        ("docs/SIMULATION_PLAN.md", r"passes its (\d+) tests; the acceptance run stops on (\d+) of (\d+) planted", [tests, flt["stopped"], flt["faults"]]),
        ("docs/tutorials/figs_board.py", r"(\d+) parts, (\d+) nets", model),
    ]
    return [(q[0], q[1].replace(" ", r"\s+")) + tuple(q[2:]) for q in table]              # a sentence may break its line anywhere


def room(txt):
    return 0.6 * 10.0 ** -(len(txt.split(".")[1]) if "." in txt else 0)


def check(table, texts):
    bad = []
    for r in table:
        p, pat, want = r[:3]
        m = re.search(pat, texts[p])
        if not m:
            bad.append((p, "no sentence like: " + pat))
            continue
        for i, (got, w) in enumerate(zip(m.groups(), want)):
            if abs(float(got) - w) > (r[3] if len(r) > 3 else room(got)):
                bad.append((p, "line %d says %s, the simulation %.4g: %s" % (texts[p][:m.start(i + 1)].count("\n") + 1, got, w, " ".join(m.group(0).split())[:90])))
    return bad


def main():
    table = rows()
    texts = {p: open(os.path.join(ROOT, p)).read() for p in {r[0] for r in table}}
    bad = check(table, texts)
    sys.path.insert(0, os.path.join(ROOT, "docs"))
    import readme_figures
    if open(os.path.join(ROOT, "docs", "images", "readme_render.sha256")).read().strip() != readme_figures.board_shown():
        bad.append(("docs/images/readme_render_*.png", "pictures of an earlier board: readme_figures.py's renders(), then figs_board.py t1_07_board, t3_00_board, t1_09_copper"))
    for p, what in bad:
        print("DIFFERS  %s: %s" % (p, what))
    print("check_numbers: %d sentences, %d numbers, %d differ" % (len(table), sum(len(r[2]) for r in table), len(bad)))
    if sys.argv[1:] == ["prove"] and not bad:
        missed = 0
        for r in table:
            m = re.search(r[1], texts[r[0]])
            for i in range(len(r[2])):
                a, b = m.span(i + 1)
                other = dict(texts, **{r[0]: texts[r[0]][:a] + "%g" % (float(m.group(i + 1)) * 1.15 + 0.1) + texts[r[0]][b:]})
                missed += not check([r], other)
        print("prove: every number changed by a seventh, %d not noticed" % missed)
        bad = bad or missed
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
