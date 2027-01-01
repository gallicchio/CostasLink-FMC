# Design reviews of CostasLink-FMC

Outside reviews of the card by other models, and the author's own. Each reviewer gets the brief, works only in a
directory of its own here, and writes its report there. Nothing a reviewer writes touches the rest of the project.

## Layout

| path | what |
|---|---|
| `DESIGN_REVIEW_PROMPT.md` | round 1's brief: give it whole to each reviewer |
| `DESIGN_REVIEW_PROMPT_2.md`, `make_package.py` | round 3's brief, and the program that makes the package for an outside reviewer: names neutral, no log, no mail |
| `<YYYY-MM-DD>_<Model-Version>/` | one reviewer's directory: `RUN.md` (who, what commit, when), `REPORT.md`, `work/`, `patches/`, and `project/`, its clone of the project (git-ignored, as is `work/big/`) |

The date orders the rounds: a second round is a later date, not a suffix.

## Starting a reviewer

With GitHub's Copilot CLI (installed on bell, logged in once with `copilot login`):

```
design-reviews/start_reviewer.sh <Copilot model id> <Model-Version> [reasoning effort]
```

The script:
- makes the directory and tells the model its name;
- runs it detached, at nice 19, in Copilot's sandbox, which lets its shell commands write only in that directory;
- keeps its transcript and usage (premium requests, tokens) in `_runs/`, which is git-ignored.

By hand, in any other agent:

1. Start the model as an agent on bell, in `~/pcbs/CostasLink-FMC`, with a shell and file access.
2. Tell it its own model name and version. Reviewers have signed with another model's name before, so a
   directory is renamed by what was run, not by what the report says.
3. Give it `DESIGN_REVIEW_PROMPT.md` whole.
4. When it stops, check that `REPORT.md` exists and has a verdict. Before committing its directory:
   - remove any data sheet text or page crops it gathered;
   - shorten full paths to `~/...`.

## Reconciling a round

- The author writes an own review in `<date>_Claude-<version>/` before reading anyone else's.
- Every finding is then weighed by its evidence (the data sheet's numbers, a re-run), not by how many reviewers
  raised it. Each is fixed in the generator and rebuilt through `tools/final_checks.py`, or answered with its
  reason.
- While a round runs, no board or circuit file changes: the reviewers hold clones of a stated commit.
- Jason (2026-12-16): no GitHub release of the order files until the reviews are back and dealt with.

## Rounds

| round | brief | the board's commit | reviewers, and their verdicts |
|---|---|---|---|
| 1 (2026-12-16) | `DESIGN_REVIEW_PROMPT.md` | d8edd77 (D+2, 168 mm); the reviewers cloned f66d640, which changes documents only | GPT-6.3 Astra: do not order unmodified (cut short by the quota after section 5); Kimi K3.1 Pro: do not order; Grok 4.7: order after fixes; Gemini 4 Carbon: nothing delivered (quota); the author: order as is. Graded in `EVALUATION.md` |
| 2 (2026-12-26), rev C | Jason's Prompt 137 in `CLAUDE_CODE_CHAT.md`: from the concept to the pads, with the lessons of ai-pcb-design and the other boards' sessions | df9d11a (rev C's candidate, 213 mm, T-shaped) | Claude Opus 5.6, who briefed the agent that drew it: order after the corrections, which are made. Sixteen findings, three of them high: `2026-12-26_Claude-Opus-5.6/REPORT.md` |
| 3 (2026-12-31), rev C as released | `DESIGN_REVIEW_PROMPT_2.md`, the package by `make_package.py` | 5ee6fe9 (1097 parts) | GPT-6.3 Astra: order after the listed changes; no demonstrated universal board failure. 110 findings, 12 major, ten of them in the program that tests the card. All answered; on the board seven parts more, 20 values, and copper in six places: `EVALUATION_ROUND3.md` |
