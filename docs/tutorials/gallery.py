#!/usr/bin/env python3
"""gallery.py - the picture tables of docs/tutorials/README.md, rebuilt from the three tutorials: every animation and
every still slide, two to a row, in the tutorials' order and under their parts' names. The text above the first
tutorial's heading is kept as it stands, but for the counts in its first sentence.

A tutorial's pictures are found as it is written:
    ![Title](anim/name.gif)             an animation; its title is the text in the brackets
    ### 3. Title  or  #### Slide: Title   then  ![...](img/name.png)   a still slide; its title is the heading's

    python3 docs/tutorials/gallery.py            # rewrite README.md here
    python3 docs/tutorials/gallery.py --check    # 1 if README.md is not what the tutorials give
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TUTS = [("1_a_radio_that_answers_in_ten_nanoseconds.md", "A radio that answers in ten nanoseconds", None),
        ("2_sharing_time_across_the_link.md", "Sharing time across the link", "Why stations share time"),
        ("3_from_concept_to_copper.md", "From concept to copper", "How the design was checked")]
ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "- - twenty thirty forty fifty sixty seventy eighty ninety".split()


def words(n):
    return ONES[n] if n < 20 else TENS[n // 10] + ("-" + ONES[n % 10] if n % 10 else "")


def pictures(name):
    """[(part's name or None, 'anim' or 'slide', title, file)] of one tutorial, in its order"""
    out, part, head = [], None, None
    for line in open(os.path.join(HERE, name)):
        m = re.match(r"## Part \d+\. (.+)", line)
        if m:
            part = m.group(1).strip()
        m = re.match(r"###+ (?:\d+\. |Slide: )(.+)", line)
        if m:
            head = m.group(1).strip()
        m = re.match(r"!\[([^\]]*)\]\((anim/[^)]+)\.gif\)", line)
        if m:
            out.append((part, "anim", m.group(1), m.group(2)))
        m = re.match(r"!\[([^\]]*)\]\((img/[^)]+)\.png\)", line)
        if m:
            out.append((part, "slide", head or m.group(1), m.group(2)))
            head = None
    return out


def cell(n, kind, title, f):
    if kind == "anim":
        return "%d. ▶ %s<br>[![%s](%s.png)](%s.gif)<br>[MP4](%s.mp4) · [GIF](%s.gif) · [still](%s.png)" % (n, title, title, f, f, f, f, f)
    return "%d. %s<br>[![%s](%s.png)](%s.png)<br>[PNG](%s.png) · [SVG](%s.svg)" % (n, title, title, f, f, f, f)


def build():
    old = open(os.path.join(HERE, "README.md")).read()
    head = old[:old.index("\n## 1. ")]
    body, count = [], {"anim": 0, "slide": 0}
    for i, (name, title, lone) in enumerate(TUTS):
        rows = pictures(name)
        body.append("\n## %d. %s\n\n[The tutorial](%s)\n" % (i + 1, title, name))
        parts, n = [], 0
        for r in rows:
            count[r[1]] += 1
            n += 1
            for ext in ((".gif", ".mp4", ".png") if r[1] == "anim" else (".png", ".svg")):
                assert os.path.exists(os.path.join(HERE, r[3] + ext)), r[3] + ext
            if not parts or parts[-1][0] != (r[0] or lone):
                parts.append((r[0] or lone, []))
            parts[-1][1].append(cell(n, *r[1:]))
        for pname, cells in parts:
            body.append("\n**%s**\n\n| | |\n|---|---|\n" % pname)
            for k in range(0, len(cells), 2):
                body.append("| %s | %s |\n" % (cells[k], cells[k + 1] if k + 1 < len(cells) else ""))
    said = "%s animations and %s slides in three walk-throughs." % (words(count["anim"]).capitalize(), words(count["slide"]))
    head, n = re.subn(r"^[A-Z][a-z-]+ animations and [a-z-]+ slides in three walk-throughs\.", said, head, flags=re.M)
    assert n == 1, "the head's first sentence"
    return head + "".join(body), old, count


def main():
    new, old, count = build()
    if "--check" in sys.argv:
        print("gallery: %(anim)d animations, %(slide)d slides" % count, "README.md as the tutorials give" if new == old else "README.md DIFFERS: run docs/tutorials/gallery.py")
        return new != old
    open(os.path.join(HERE, "README.md"), "w").write(new)
    print("gallery: %(anim)d animations, %(slide)d slides" % count)
    return 0


if __name__ == "__main__":
    sys.exit(main())
