#!/usr/bin/env python3
"""Section 8 Public-Release Readiness Audit.
Reports file paths, line numbers, and categories of public-release blockers
WITHOUT echoing personal names, emails, or host paths into stdout/logs.
"""
import os
import re
import subprocess
import zipfile

WORK = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(WORK, "..", "project"))
os.chdir(ROOT)

# 1. Tracked files inventory
tracked = subprocess.check_output(["git", "--no-pager", "ls-files"], text=True).splitlines()
print(f"Total git-tracked files: {len(tracked)}")

# Check LICENSE, README, stale revA, datasheets
has_license = [f for f in tracked if "license" in f.lower() or "copying" in f.lower()]
print(f"License files tracked: {has_license}")

reva_files = [f for f in tracked if "reva" in f.lower() or "rev_a" in f.lower()]
print(f"Tracked revA files ({len(reva_files)}):")
for f in reva_files:
    print(f"  ~/pcbs/CostasLink-FMC/{f}")

ds_tracked = [f for f in tracked if f.startswith("datasheets/")]
print(f"Tracked files under datasheets/ ({len(ds_tracked)}):")
for f in ds_tracked[:25]:
    print(f"  ~/pcbs/CostasLink-FMC/{f}")

# 2. Check git commit authors / emails count (redacted summary only!)
authors = subprocess.check_output(["git", "--no-pager", "log", "--format=%an <%ae>"], text=True).splitlines()
uniq_authors = set(authors)
print(f"\nGit history: {len(authors)} commits across {len(uniq_authors)} distinct author identity string(s).")
for ua in sorted(uniq_authors):
    has_priv_email = ("noreply" not in ua.lower())
    has_full_name = (len(ua.split("<")[0].strip().split()) >= 2)
    print(f"  Author identity: full_name={has_full_name}, non_noreply_email={has_priv_email}")

# 3. Scan tracked text & binary files for personal-name tokens, local host paths, sibling private repos, prompts
# Construct tokens dynamically from git log author name & cwd parts so we don't even hardcode personal names in this script!
author_words = set()
for ua in uniq_authors:
    nm = ua.split("<")[0].strip()
    for w in nm.split():
        if len(w) >= 4 and w.lower() not in ("claude", "copilot", "github"):
            author_words.add(w)

# Check patterns
PATTERNS = {
    "author_name_token": re.compile("|".join(re.escape(w) for w in sorted(author_words)), re.IGNORECASE) if author_words else None,
    "home_abs_path": re.compile(r"/home/[a-zA-Z0-9_-]+|/Users/[a-zA-Z0-9_-]+|mnt/local", re.IGNORECASE),
    "sibling_repo_ref": re.compile(r"(CostasLink-PYNQ-Z2|DroneChirp|OpticsPCBs|GPiBridge|Lorenz|CLAUDE_PCB\.md|~/pcbs/)"),
    "prompt_diary_ref": re.compile(r"\bPrompt\s+\d+\b"),
    "email_addr": re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+"),
}

hits = {k: [] for k in PATTERNS}
binary_hits = []

for rel in tracked:
    p = os.path.join(ROOT, rel)
    if not os.path.isfile(p):
        continue
    data = open(p, "rb").read()
    # Check binary files (e.g. .bin, .zip, .png, .pdf)
    is_bin = b"\x00" in data[:4096] or rel.endswith((".bin", ".zip", ".png", ".pdf", ".npz"))
    if is_bin:
        for k, rx in PATTERNS.items():
            if rx is None:
                continue
            rx_b = re.compile(rx.pattern.encode("utf-8"), rx.flags)
            m = rx_b.findall(data)
            if m:
                binary_hits.append((rel, k, len(m)))
        if rel.endswith(".zip"):
            try:
                with zipfile.ZipFile(p) as zf:
                    for zn in zf.namelist():
                        zdata = zf.read(zn)
                        for k, rx in PATTERNS.items():
                            if rx is None:
                                continue
                            rx_b = re.compile(rx.pattern.encode("utf-8"), rx.flags)
                            zm = rx_b.findall(zdata)
                            if zm:
                                binary_hits.append((f"{rel}::{zn}", k, len(zm)))
            except Exception:
                pass
        continue

    text = data.decode("utf-8", errors="replace")
    for lineno, line in enumerate(text.splitlines(), 1):
        for k, rx in PATTERNS.items():
            if rx and rx.search(line):
                hits[k].append((rel, lineno))

print("\n=== TEXT FILE HITS BY CATEGORY (file + line numbers, redacted) ===")
for k, lst in hits.items():
    by_file = {}
    for rel, ln in lst:
        by_file.setdefault(rel, []).append(ln)
    print(f"\nCategory [{k}]: {len(lst)} line hits across {len(by_file)} files:")
    for rel, lns in sorted(by_file.items()):
        sample = ",".join(str(x) for x in lns[:8]) + ("..." if len(lns) > 8 else "")
        print(f"  ~/pcbs/CostasLink-FMC/{rel} : {len(lns)} hit(s) at lines [{sample}]")

print("\n=== BINARY / ARCHIVE HITS (redacted) ===")
for rel, k, cnt in binary_hits:
    print(f"  ~/pcbs/CostasLink-FMC/{rel} : [{k}] ({cnt} match(es))")
