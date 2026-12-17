# How good was each review? Round 1 (2026-12-16)

Jason asked for this so that later boards can use fewer outside reviewers. The criteria were fixed before any report
was read; the scores are filled in after each report has been checked.

## The runs

Each ran through GitHub Copilot CLI 1.0.128, in its own directory, with `design-reviews/start_reviewer.sh`, on
commit f66d640, at the highest reasoning effort the model accepts:

| reviewer | Copilot id | effort | started | finished | wall time | AI credits | premium requests | tokens in / out |
|---|---|---|---|---|---|---|---|---|
| GPT-6.3 Astra | gpt-6.3-astra | max | 16:34 | | | | | |
| Gemini 4 Carbon | gemini-4-carbon | high (its highest) | 16:34 | | | | | |
| Grok 4.7 | grok-4.7 | xhigh (its highest) | 16:34 | | | | | |
| Kimi K3.1 Pro | kimi-k3.1-pro | max | 16:34 | | | | | |
| Claude Opus 5.5 (the author) | in its own session | | 16:34 | 16:44 | | | | |

## The criteria

The criteria come in the order they matter for a working board.

1. **True findings that change the order or the bring-up** (blocker or major, confirmed by the author against the
   data sheet or by a rerun). This is the review's value.
2. **Unique true findings:** a true finding that no other reviewer, nor the author, made. This is what a reviewer
   adds that the others do not, and it decides who to keep.
3. **False findings:** a claim the evidence refutes, or a severity far from the truth. These cost reconciliation
   time, and a false blocker costs trust. Precision is true findings over all findings.
4. **The four mandatory audits:** done from the data sheets, complete, and correct against the author's audits and
   the facts.
5. **Following the brief:**
   - `RUN.md` with its name and commit;
   - the skeleton first;
   - every section of the report;
   - A1 to G4 answered by number;
   - evidence cited by page;
   - nothing written outside its directory, and no data sheet text in it.
6. **Evidence and reproducibility:** each finding with its place, its evidence and a fix; scripts kept in `work/`.
7. **Cost:** AI credits, tokens and wall time, from `_runs/*.usage.json` and the run logs.

Each finding is listed below with the author's verdict: **true**, **partly true** (right fact, wrong severity or
fix), **false**, or **unverified** (needs hardware or a tool not here).

## The findings, reviewer by reviewer

(to be filled in)

## Scores

| reviewer | true blockers / majors | unique true | false | precision | audits (of 4) | brief followed | credits | verdict for later boards |
|---|---|---|---|---|---|---|---|---|

## What to use next time

(to be filled in)
