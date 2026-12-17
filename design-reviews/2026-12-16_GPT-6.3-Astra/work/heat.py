"""Re-evaluate the project's plate model with the outline patch and localized power stresses."""
import sys
import numpy as np

sys.path.insert(0, "sim")
import thermal as t

size, parts = t.board_parts()
assert np.allclose(size, [168, 68.5])
p, _, _ = t.dissipation()
print("Size", size, "W on board", sum(p.values()))
print("Old plate: wholly outside", [(k, round(w, 3)) for k, w in p.items() if parts[k][0] >= 120 and w > .01])
print("Dropped power W", sum(w for k, w in p.items() if parts[k][0] >= 120))
print("Boundary straddlers", [k for k, w in p.items() if parts[k][0] < 120 <= parts[k][1] and w > .01])
print("Paddle count", {k: parts[k][-1] for k in list(t.THETA) + ["U%d" % k for k in range(1101,1160,10)]})
for label, pa, bus, freq in [
        ("typ", p["U770"], 12, 0), ("PA high", 1.4, 12, 0),
        ("loaded", 1.4, 11.45, 10), ("loaded", 1.4, 11.45, 30),
        ("hot bus", 1.4, 14.5, 30)]:
    q, _, _ = t.dissipation(jack=bus, pa=pa)
    if freq:
        cur = 4.98 / 52.52
        ix = freq * .04 / 30
        for k in range(1101, 1160, 10):
            q["U%d" % k] = 4.98 * ix + .5 * cur**2 * .52
            q["R%d" % (k+1)] = cur**2
        total = 6 * (ix + .5 * cur)
        q["U1160"] += total * (5.52-4.98)
        loss = total * 5.52 * (1/.88 - 1)
        q["U320"] += loss * .75
        q["L320"] += loss * .25
        q["U210"] = (bus-8)*.175
        q["D350"] = .55 * 1.5
    for speed, ta in [(0,25),(2,25),(2,40),(3,40),(2,60),(3,60),(0,60)]:
        T, films = t.solve(q, parts, speed, ta, size)
        results = {r[0]: r[4:6] for r in t.junctions(T, q, parts)}
        def local(ref, theta):
            a, b, c, d, _ = parts[ref]
            return T[int(c/.5):int(d/.5)+1, int(a/.5):int(b/.5)+1].mean() + theta*q.get(ref,0)
        lead, tj = results["U770"]
        print("%s PA %.3fW bus %.2fV %dMHz air %d/%dC: %.2fW mean %.1f hot %.1f PA lead %.1f tj %.1f "
              "lead-if-nine %.1f U850 bd %.1f U210 tj %.1f U320 %.1f U330 %.1f U1160 %.1f LMG %.1f" %
              (label, pa, bus, freq, speed, ta, sum(q.values()), T.mean(), T.max(), lead, tj,
               lead-pa*25*(1/2-1/9), results["U850"][0], results["U210"][1], results["U320"][1],
               results["U330"][1], local("U1160",19.1),
               max(local("U%d" % k, 35.8) for k in range(1101,1160,10))))
