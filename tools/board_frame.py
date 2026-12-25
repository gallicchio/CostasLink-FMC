"""The board file read in the generator's frame (gen/floorplan.py: x = 0 and y = 0 at the outline's top left corner, y down),
wherever tools/page_fit.py has put the board on its page. sim/em_lib/board_geom.py reads every board through here.
After BenchRF's tools/board_frame.py."""
import re

COORD = ("at", "start", "end", "mid", "center", "xy")


def shift(path):
    """Where the outline's top left corner is on the page: (0, 0) or page_fit's margin."""
    txt = open(path, encoding="utf-8").read()
    xs, ys = [], []
    for m in re.finditer(r"\(gr_(?:line|arc|rect)\s(.{0,400}?)\(layer \"Edge\.Cuts\"\)", txt, re.S):
        body = m.group(1).rsplit("(gr_", 1)[-1]
        for x, y in re.findall(r"\((?:start|end|mid) (-?[\d.]+) (-?[\d.]+)\)", body):
            xs.append(float(x))
            ys.append(float(y))
    return (round(min(xs), 3), round(min(ys), 3)) if xs else (0.0, 0.0)


def _move(n, o):
    if n and isinstance(n[0], (tuple, str)) and _head(n) in COORD and len(n) > 2:
        n[1] = ("atom", repr(round(float(n[1][1]) - o[0], 6)))
        n[2] = ("atom", repr(round(float(n[2][1]) - o[1], 6)))
        return
    for k in n:
        if isinstance(k, list):
            _move(k, o)


def _head(n):
    from sexp import head
    return head(n)


def parse(path):
    """(root, shift): every page position moved. A footprint's inside is relative to it and stays, but for its own place."""
    from sexp import parse as _parse
    o = shift(path)
    root = _parse(open(path, encoding="utf-8").read())[0]
    for n in root[1:]:
        if not isinstance(n, list) or _head(n) in ("setup", "general", "layers", "net"):
            continue
        if _head(n) == "footprint":
            for k in n[1:]:
                if isinstance(k, list) and _head(k) == "at":
                    _move(k, o)
            continue
        _move(n, o)
    return root, o
