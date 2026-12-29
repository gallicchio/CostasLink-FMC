"""photons.py: the link's levels counted in photons, for people who come from a quantum optics lab or a radio telescope.

    OMP_NUM_THREADS=1 python3 sim/concept/photons.py        writes photons.json (a second)

A receiver that gives I and Q measures both quadratures of a mode at once. The mode here is what one look of the baseband arm takes in: 1/(2 ENBW) long,
ENBW the arm's one-sided noise bandwidth (model.py). In units where I^2 + Q^2 counts photons,
    a signal of power P stands at a distance sqrt(P tau / hf) from the middle,
    warmth of temperature T spreads each axis by sqrt(n/2), n = 1/(exp(hf/kT) - 1),
    empty space spreads each axis by 1/2 (half a photon in the two together); and whoever measures both axes at once pays another half photon.
The level is the 1 km link's of the clip `budget`: 100 mW, two 24 dBi dishes, 4 dB of allowance, a noise figure of 3 dB."""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import model as M                                                       # noqa: E402

h, k, c = 6.62607015e-34, 1.380649e-23, 299792458.0
F = 5.8e9
hf = h * F


def occupancy(f, T):
    """photons that warmth puts into one mode"""
    return 1 / math.expm1(h * f / (k * T))


def main():
    tau = 1 / (2 * M.ENBW)
    fspl = 20 * math.log10(4 * math.pi * 1000.0 * F / c)
    p_dbm = 20 + 24 - fspl + 24 - 4
    p = 1e-3 * 10 ** (p_dbm / 10)
    warm = occupancy(F, 290.0)
    receiver = warm * (10 ** 0.3 - 1)
    idle = p / 5 * tau / hf                                             # p is the transmitter's peak, the 3 x 3 grid's farthest point, sqrt(2^2 + 1) steps out. Until 2026-12-29 it stood here as the idle's: five times too many
    step = idle / M.A ** 2
    sigma = math.sqrt((warm + receiver + 0.5) / 2)
    snr = p / (k * 290.0 * 10 ** 0.3 * M.B_REF)
    own = float(M.sigma(10 * math.log10(snr / 5)))                        # the same spread by the decision's own model, in steps
    assert abs(own - sigma / math.sqrt(step)) < 0.01 * own, (own, sigma / math.sqrt(step))
    dish = 0.7 * math.pi * 12.5 ** 2                                    # a 25 m telescope, 70 % of its area at work
    star, cold = 1e-26 * dish / 2 / hf, occupancy(F, 25.0)
    looks = (5 * (cold + star) / star) ** 2                             # for five sigma, each look being one sample of the power
    res = dict(
        carrier_ghz=F / 1e9, one_look_ns=round(tau * 1e9, 2), received_dbm=round(p_dbm, 1), snr_db=round(10 * math.log10(snr), 1),
        photons_in_one_step=round(step), photons_of_the_surroundings=round(warm), photons_of_the_receiver=round(receiver),
        spread_per_axis=round(sigma, 2), step=round(math.sqrt(step), 1), step_over_spread=round(math.sqrt(step) / sigma, 1),
        photon_energy_as_a_temperature_mK=round(1e3 * hf / k), light_1550nm_photons_of_the_surroundings=occupancy(c / 1550e-9, 290.0),
        one_jansky_in_a_25m_dish_photons=round(star, 2), a_telescope_of_25K_photons=round(cold),
        looks_for_five_sigma_1Jy=round(looks), seconds_1Jy=looks * tau, minutes_1mJy=round((5 * cold / (star / 1000)) ** 2 * tau / 60))
    json.dump(res, open(os.path.join(HERE, "photons.json"), "w"), indent=1)
    for a, b in res.items():
        print("%-45s %s" % (a, b))


if __name__ == "__main__":
    main()
