"""The board's net classes by name, for the router (gen/copper.py) and the rules (gen/project.py)."""
RF_W = 0.30                 # 50 ohm CPWG on F.Cu over In1, 0.25 mm gap: 49.8 ohm by the field solve with the mask (sim/xsec.py)
RF_GAP = 0.25

# the 50 ohm nets: the two chains, their taps, the LOs, the balun's legs (the mast feeds' chokes start on the line)
RF_NETS = {"TX_MOD", "TX_A1", "TX_A2", "TX_D_IN", "TX_D_OUT", "TX_P_IN", "TX_P_OUT", "TX_OUT", "TX_ANT", "TX_TAP",
           "TX_TAP_B", "TXDET_SW", "TXDET_IN", "ST_SW", "ST_LINE", "RX_ANT", "RX_IN", "RX_L_OUT", "RX_A1", "RX_A2",
           "RX_G_IN", "RX_G_OUT", "RX_G_PAD", "RX_DEM", "RXDET_TAP", "RXDET_IN", "BAL_1", "BAL_2", "DEM_RFP", "DEM_RFN",
           "LO_TX_P", "LO_TX_N", "LO_RX_P", "LO_RX_N", "RFA_P_RX", "RFA_N_RX", "RFA_P_TX", "RFA_N_TX",
           "U790_HI", "U840_HI", "REFIN_JACK", "REFIN_TAP", "REFOUT_JACK"} | \
          {"IN%d_%s" % (k, s) for k in range(7) for s in ("JACK", "TAP")} | {"OUT%d_JACK" % k for k in range(6)}

# Of those, the lines that carry pulses and references, not 5 to 6 GHz: the jacks' 50 ohm lines for the inputs, the
# outputs and the references (D+2, Prompt 83; the detectors, triggers and 1 pps before). They are laid as 50 ohm lines on the top like the rest but get no via fence
# (gen/copper.fences): a fence every 1.2 mm is for 5.8 GHz, and across the board's middle it walls every layer.
PULSE_NETS = {"REFIN_JACK", "REFIN_TAP", "REFOUT_JACK"} | {"IN%d_%s" % (k, s) for k in range(7) for s in ("JACK", "TAP")} | \
             {"OUT%d_JACK" % k for k in range(6)}

# The transmit/receive switch's three 5.8 GHz lines (rev C: tools/revc_eco.py lays them, not the router, so they are
# not in RF_NETS and its rules for the router). What a 50 ohm line's parts get all the same: a relief window in In1
# under each pad of a two-pad part (tools/post_fixups.py step 3c; tools/launch_check.py measures it in the gerbers).
TR_LINES = {"TR_C", "TR_T", "TR_R", "TR_ANT_JACK", "TR_TX_JACK", "TR_RX_JACK"}

# The latency legs' nets (docs/research/LATENCY_ESTIMATE.md): the demodulator to the baseband amplifiers to the window
# comparators to the FMC, the detectors to theirs, the FMC to the trigger drivers and jacks, the FMC's transmit pairs
# through the drive network into the modulator. Placed close (gen/chip_place.py weighs them like the 50 ohm nets) and
# routed first (gen/copper.py), because every millimetre is 6-7 ps of the turnaround (tools/fastpath_lengths.py).
import re as _re
# 50 ohm nets whose top runs are not RF_W (tools/rf_width.py, the gate; gen/copper.py widen_rf): those laid as coupled
# pairs at the pair's geometry (tools/pair_check.py judges them: the LOs, the balun's legs, the demodulator's inputs,
# the synthesizers' outputs), and by design narrower: a detector's input behind its pick-off (1 kohm) or its 47 nF;
# the detector reads a level, and the line's match is not in the chain's
RF_PAIRED = _re.compile(r"(_[PN]$|^DEM_RF[PN]$|^BAL_\d$|^RFA_[PN]_)")
RF_NARROW = {"RXDET_IN", "TX_TAP_B", "U790_HI", "U840_HI"}
FAST_PATTERNS = [r"^DEM_[IQ](HI|LO)$", r"^[IQ]_(IN|OUT|AMP)[PN]$", r"^[IQ]W\d_[PN]$", r"^SGN_I_[PN]$",
                 # (the detectors' inputs, not their thresholds: DETx_HI_D, _LO_D, _HI_DIV and _LO_DIV are a DAC's
                 # levels through 10k and 15k to an amplifier, DC, and were in this list until 2026-11-27: laid first
                 # and frozen with the latency nets, they walled in a divider resistor's -2.5 V pad)
                 # (D+2: the two inputs and four outputs on every site that are in the latency path, in the
                 # leg's banks: IN0 and IN1 on LA17 and LA18, OUT0 to OUT3 on LA06 and LA10)
                 r"^IN[01]_[PN]$", r"^IN[01]_(IN|TAP|JACK)$",
                 r"^OUT[0-3](_3V3|_DRV|_JACK)?$", r"^TX[IQ]\d_[PN]$", r"^BB[IQ][PN]$", r"^TX[IQ]_J[PN]$"]


def is_fast(net):
    return any(_re.match(p, net or "") for p in FAST_PATTERNS)


# The reference clocks' single-ended nets (the TCXO, the selected reference to each synthesizer, the 80 MHz and VCXO
# buffers, REF IN's squarer and REF OUT's driver) and the transmit baseband they must keep away from (rev A's REVB row
# 5: +-25 MHz sidebands on the carrier from a reference trace 0.14 mm from a drive-ladder net; rev B's first routed
# board had REF_TX 2.6 mm within 0.5 mm of TXQ_JP on In5). The router keeps the references off the baseband's layers
# (gen/copper.py sig_spec); tools/ref_clear.py measures the routed board.
REF_NETS = {"TCXO_OUT", "REF_TX_SRC", "REF_TX", "REFIN_TX", "CLK0_DRV", "CLK1_DRV", "VCXO_OUT", "REF_RX",
            "REFIN_SQ", "REFIN_AC", "REFOUT_DRV"}
# (not the carrier-null trims, TRIM_*: a DAC's DC through 909 ohm into the drive's node of about 40 ohm, so what couples
# onto them reaches the modulator some 27 dB down; in this class until build/routeB13 they walled REF_TX into a
# 38 mm detour and were themselves walled in)
TXBB_PATTERNS = [r"^TX[IQ]\d_[PN]$", r"^TX[IQ]_J[PN]$", r"^BB[IQ][PN]$"]
REF_FROM_TXBB = 0.5         # mm, copper edge to copper edge, on one layer or across In4 and In5 (no plane between)


def is_txbb(net):
    return any(_re.match(p, net or "") for p in TXBB_PATTERNS)


# The accurate analog nets: ground, never a supply, beside them (~/OpticsPCBs/CLAUDE_PCB.md, "Ground"; DESIGN_NOTES.md
# 19.2 row 6). On In5 a line has In6's ground on one side and In4, the supplies' layer, on the other, each 0.2 mm away:
# where In4 is a rail's pour, half the line's return current runs on the rail. Named for that measurement; keeping the
# pours QUIET_BAND mm off them was tried in tools/rail_pours.py and reverted (the cuts left pieces KiCad's island
# removal takes at the next refill: DESIGN_NOTES.md 19.2 row 6).
QUIET_PATTERNS = [r"^ADC_[AB][PN]$", r"^ADC_(VREF|VCM)$", r"^VCXO_VC$", r"^VC_(ANA|DAC|SW)$", r"^VREF_VC$",
                  r"^INT_(SUM|REF)$", r"^VMID(_DIV|_DRV)?$", r"^[IQ]_(IN[NP]|VOCM)$", r"^TH_\w+$",
                  r"^DET[AB]_(JACK|DIV|IN)$", r"^DET[AB]_(LO|HI)_(D|DIV|TH|TH_F)$", r"^DAC_REF\d$", r"^TEL_(REF|MUX)$"]
QUIET_BAND = 0.4


def is_quiet(net):
    return any(_re.match(p, net or "") for p in QUIET_PATTERNS)


# The synthesizers' loop-filter nodes (each MAX2871's charge pump, filter and tuning nets) and every signal net with
# edges keep LOOP_FROM_LOGIC apart, edge to edge, on one layer or across In4 and In5 (the router's halo, both ways).
# 2026-12-09, build/capF3: MISO_M ran 5.8 mm beside CP_TX at 0.30 mm on In2, about 0.033 pF by the stack's field
# solve, and stepped the transmit LO 2.2 degrees at each of its edges (sim/loop_filter_pickup.py, now a release gate
# at 0.5 degree). At 1.0 mm two tracks between In2's planes share 0.00003 pF/mm, on the top 0.0006: a 6 mm run 0.2
# degree at most. The synthesizer's own quiet nodes and rail, the named quiet analog nets and a DAC's held levels
# (below) may stand nearer.
LOOP_NODE = _re.compile(r"^(CP|LF|TUNE)_(TX|RX)$")
LOOP_OWN = _re.compile(r"^(NF|BF|CP|LF|TUNE|RSET|REG)_(TX|RX)$|^3V3_PLL_(TX|RX)$")
LOOP_FROM_LOGIC = 1.0       # mm


# A DAC's held levels: the modulator's carrier trims (DAC60508, a code 1.2 mV), which move only when the DAC is
# written and then by the codes written, never with a bus's 3.3 V edges. Beside a loop node like the quiet nets
# (2026-12-10, build/capF6: classed as edges, the trims' four 30 mm runs had to cross the transmit synthesizer's filter
# 1 mm clear, and TRIM_QP was walled in at its resistor by CP_TX's track).
HELD_PATTERNS = [r"^TRIM_[IQ][PN]$"]


def is_held(net):
    return any(_re.match(p, net or "") for p in HELD_PATTERNS)


def is_loop_node(net):
    return bool(LOOP_NODE.match(net or ""))


def near_loop_ok(net):
    """A signal net that may run beside a loop-filter node: the synthesizer's own, a quiet analog net or a DAC's held
    level."""
    return bool(LOOP_OWN.match(net or "")) or is_quiet(net) or is_held(net)
