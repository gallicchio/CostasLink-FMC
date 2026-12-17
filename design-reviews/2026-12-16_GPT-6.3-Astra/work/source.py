"""Search the local data sheets in place. Print only to the terminal, never archive source text."""
from pathlib import Path
import re
import sys


def show(stem, query):
    pages = (Path("datasheets/txt") / (stem + ".txt")).read_text(errors="replace").split("\f")
    pattern = re.compile(query, re.I)
    nr = 0
    for i, page in enumerate(pages, 1):
        for line in page.split("\n"):
            nr += 1
            if pattern.search(line) or (query.startswith("@") and any(
                    int(interval.split("-")[0]) <= nr <= int(interval.split("-")[-1])
                    for interval in query[1:].split(","))):
                print(f"{stem}:{i}/{nr}", " ".join(line.split()))
        nr -= 1


if __name__ == "__main__":
    for name in sys.argv[1].split(","):
        show(name, sys.argv[2])
