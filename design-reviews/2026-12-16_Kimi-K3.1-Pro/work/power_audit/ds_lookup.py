#!/usr/bin/env python3
"""Print compact, page-numbered matches from supplied maker PDF text extractions."""
import argparse
import pathlib
import re

p = argparse.ArgumentParser()
p.add_argument("file")
p.add_argument("pattern")
p.add_argument("-C", "--context", type=int, default=2)
p.add_argument("--max", type=int, default=30)
a = p.parse_args()
path = pathlib.Path(a.file)
if not path.is_absolute():
    path = pathlib.Path(__file__).resolve().parents[2] / "project/datasheets/txt" / (a.file + ".txt")
lines = path.read_text(errors="replace").splitlines(keepends=True)
pages = []
page = 1
for line in lines:
    pages.append(page)
    page += line.count("\f")
rx = re.compile(a.pattern, re.I)
hits = [i for i, line in enumerate(lines) if rx.search(line)]
selected = set()
for i in hits[:a.max]:
    selected.update(range(max(0, i-a.context), min(len(lines), i+a.context+1)))
last = -2
for i in sorted(selected):
    if i != last + 1:
        print("---")
    print(f"p{pages[i]} L{i+1}: {lines[i].rstrip()}")
    last = i
print(f"# {len(hits)} matching lines; contexts shown for first {min(len(hits),a.max)}; {path}")
