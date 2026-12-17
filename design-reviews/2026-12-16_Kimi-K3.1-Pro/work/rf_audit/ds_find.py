#!/usr/bin/env python3
"""Locate datasheet evidence by PDF page without creating document excerpts."""
import re
import sys
from pathlib import Path

if len(sys.argv) < 3:
    raise SystemExit("usage: ds_find.py PART REGEX [CONTEXT] [MAX_MATCHES]")
part, pattern = sys.argv[1:3]
context = int(sys.argv[3]) if len(sys.argv) > 3 else 2
limit = int(sys.argv[4]) if len(sys.argv) > 4 else 30
path = Path(__file__).resolve().parents[2] / f"project/datasheets/txt/{part}.txt"
pages = path.read_text(errors="replace").split("\f")
rx = re.compile(pattern, re.I)
count = 0
for page_no, page in enumerate(pages, 1):
    lines = page.splitlines()
    for i, line in enumerate(lines):
        if rx.search(line):
            print(f"\n--- {part} PDF page {page_no}, text line {i + 1} ---")
            for j in range(max(0, i - context), min(len(lines), i + context + 1)):
                print(f"{j + 1:4}: {lines[j]}")
            count += 1
            if count >= limit:
                raise SystemExit
