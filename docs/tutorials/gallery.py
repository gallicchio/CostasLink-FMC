#!/usr/bin/env python3
"""gallery.py - the picture tables of docs/tutorials/README.md, rebuilt from the three tutorials: every animation and
every still slide, two to a row, in the tutorials' order and under their parts' names. The text above the first
tutorial's heading is kept as it stands, but for the counts in its first sentence.

A tutorial's pictures are found as it is written:
    ![Title](anim/name.gif)             an animation; its title is the text in the brackets
    ### 3. Title  or  #### Slide: Title   then  ![...](img/name.png)   a still slide; its title is the heading's

It also writes talk.html: the three short routes of README.md and the three whole tutorials as talks, one picture at a time, full screen, with
the arrow keys. One file that needs no network: open it in a browser from a clone of this repository.

    python3 docs/tutorials/gallery.py            # rewrite README.md and talk.html here
    python3 docs/tutorials/gallery.py --check    # 1 if they are not what the tutorials give
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TUTS = [("1_a_radio_that_answers_in_twelve_nanoseconds.md", "A radio that answers in twelve nanoseconds", None),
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


PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CostasLink-FMC: the talks</title>
<!-- written by docs/tutorials/gallery.py; do not edit by hand -->
<style>
  html, body { margin: 0; height: 100%; background: #ffffff; color: #14171a; font: 18px/1.45 Inter, system-ui, sans-serif; }
  #menu { max-width: 1100px; margin: 0 auto; padding: 40px 28px 60px; }
  h1 { font-size: 30px; margin: 0 0 6px; }
  #menu p { margin: 0 0 18px; color: #4c535b; }
  kbd { border: 1px solid #b9bfc7; border-radius: 4px; padding: 0 6px; font: 15px/1.5 ui-monospace, monospace; color: #14171a; }
  #list { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 18px; }
  #list button { text-align: left; font: inherit; color: inherit; background: #ffffff; border: 1px solid #cfd4da; border-radius: 8px; padding: 0 0 12px; cursor: pointer; overflow: hidden; }
  #list button:hover, #list button:focus-visible { border-color: #1f77e5; outline: 2px solid #1f77e5; }
  #list img { width: 100%; aspect-ratio: 16 / 9; display: block; border-bottom: 1px solid #e3e6ea; }
  #list b, #list span { display: block; padding: 0 14px; }
  #list b { padding-top: 10px; }
  #list span { color: #4c535b; font-size: 16px; }
  #stage { display: none; position: fixed; inset: 0; background: #ffffff; flex-direction: column; }
  #show { flex: 1; min-height: 0; display: flex; align-items: center; justify-content: center; }
  #show > * { width: 100%; height: 100%; object-fit: contain; }
  #note { display: none; padding: 12px 28px 14px; border-top: 1px solid #cfd4da; font-size: 20px; }
  #note small { float: right; color: #4c535b; font-size: 16px; margin-left: 24px; }
  .talk #menu { display: none; }
  .talk #stage { display: flex; }
  .notes #note { display: block; }
</style>
</head>
<body>
<div id="menu">
  <h1>The talks</h1>
  <p>Pick one. <kbd>&rarr;</kbd> or <kbd>space</kbd> next, <kbd>&larr;</kbd> back, <kbd>N</kbd> what to say, <kbd>P</kbd> pause, <kbd>R</kbd> from its start, <kbd>F</kbd> full screen, <kbd>Esc</kbd> this list. Films loop until you go on.</p>
  <div id="list"></div>
</div>
<div id="stage"><div id="show"></div><div id="note"><small></small><span></span></div></div>
<script>
const TALKS = @TALKS@;
let t = -1, k = 0;
const $ = s => document.querySelector(s), body = document.body;
function make(f) {
  const film = f.endsWith(".mp4"), e = document.createElement(film ? "video" : "img");
  if (film) { e.muted = e.loop = e.autoplay = e.playsInline = true; e.preload = "auto"; }
  e.src = f;
  return e;
}
function show() {
  const [file, title, say] = TALKS[t].pictures[k], e = make(file);
  e.setAttribute(file.endsWith(".mp4") ? "aria-label" : "alt", title);
  $("#show").replaceChildren(e);
  $("#note span").textContent = say || title;
  $("#note small").textContent = (k + 1) + " / " + TALKS[t].pictures.length;
  const next = TALKS[t].pictures[k + 1];
  if (next) window.ahead = make(next[0]);          // fetched before it is wanted
  if (window.ahead && window.ahead.pause) window.ahead.pause();
  history.replaceState(null, "", "#" + (t + 1) + "." + (k + 1));
}
function start(i, j) { t = i; k = j || 0; body.classList.add("talk"); show(); }
function menu() { t = -1; body.classList.remove("talk"); $("#show").replaceChildren(); history.replaceState(null, "", "#"); }
function step(d) { const n = k + d; if (n >= 0 && n < TALKS[t].pictures.length) { k = n; show(); } }
TALKS.forEach((q, i) => {
  const b = document.createElement("button"), im = document.createElement("img"), h = document.createElement("b"), n = document.createElement("span");
  im.src = q.pictures[0][0].replace(".mp4", ".png"); im.alt = ""; im.loading = "lazy";
  h.textContent = q.name; n.textContent = q.pictures.length + " pictures";
  b.append(im, h, n); b.onclick = () => { b.blur(); start(i); };
  $("#list").append(b);
});
addEventListener("keydown", e => {
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  if (e.key === "f" || e.key === "F") { document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen(); return; }
  if (t < 0) return;
  const v = $("#show video"), key = e.key;
  if (["ArrowRight", "ArrowDown", "PageDown", " ", "Enter"].includes(key)) step(1);          // PageDown, PageUp: what a presenter's remote sends
  else if (["ArrowLeft", "ArrowUp", "PageUp", "Backspace"].includes(key)) step(-1);
  else if (key === "Home") { k = 0; show(); }
  else if (key === "End") { k = TALKS[t].pictures.length - 1; show(); }
  else if (key === "Escape") menu();
  else if (key === "n" || key === "N") body.classList.toggle("notes");
  else if ((key === "p" || key === "P") && v) v.paused ? v.play() : v.pause();
  else if ((key === "r" || key === "R") && v) { v.currentTime = 0; v.play(); }
  else return;
  e.preventDefault();
});
$("#show").onclick = e => step(e.clientX < innerWidth / 3 ? -1 : 1);
const at = location.hash.match(/^#(\\d+)\\.(\\d+)$/);
if (at && TALKS[at[1] - 1] && TALKS[at[1] - 1].pictures[at[2] - 1]) start(at[1] - 1, at[2] - 1);
</script>
</body>
</html>
"""


def talks(readme):
    """the short routes as README.md's tables have them (file, title, what to say), then the tutorials whole"""
    out = []
    part = readme[readme.index("## Three short routes"):readme.index("\n## 1. ")]
    for name, table in re.findall(r"^\*\*(.+?)\*\*\n\n\| show \| to say \|\n\|---\|---\|\n((?:\|.*\n)+)", part, re.M):
        rows = [re.match(r"\| \[(.+?)\]\(((?:anim|img)/[^)]+)\) \| (.+) \|$", ln) for ln in table.strip().split("\n")]
        assert all(rows), "a row of a short route that is not | [title](file) | words |"
        out.append(dict(name=name, pictures=[[m.group(2), m.group(1), m.group(3)] for m in rows]))
    assert len(out) == 3, "three short routes"
    for i, (name, title, _) in enumerate(TUTS):
        out.append(dict(name="Tutorial %d, whole: %s" % (i + 1, title), pictures=[[f + (".mp4" if kind == "anim" else ".png"), t, ""] for _, kind, t, f in pictures(name)]))
    for q in out:
        for f, _, _ in q["pictures"]:
            assert os.path.exists(os.path.join(HERE, f)), f
    return out


def page(readme):
    return PAGE.replace("@TALKS@", json.dumps(talks(readme), ensure_ascii=False, indent=1).replace("</", "<\\/"))


def main():
    new, old, count = build()
    p = os.path.join(HERE, "talk.html")
    talk, had = page(new), open(p).read() if os.path.exists(p) else ""
    if "--check" in sys.argv:
        print("gallery: %(anim)d animations, %(slide)d slides" % count, "README.md and talk.html as the tutorials give" if new == old and talk == had else "README.md or talk.html DIFFERS: run docs/tutorials/gallery.py")
        return new != old or talk != had
    open(os.path.join(HERE, "README.md"), "w").write(new)
    open(p, "w").write(talk)
    print("gallery: %(anim)d animations, %(slide)d slides" % count)
    return 0


if __name__ == "__main__":
    sys.exit(main())
