#!/bin/sh
# Start one outside reviewer with GitHub's Copilot CLI, in a folder of its own outside every repository.
#
#   design-reviews/start_reviewer.sh <folder> <Copilot model id> <Model-Version> <effort> <most AI credits>
#   e.g. design-reviews/start_reviewer.sh ~/tmp/clfmc_review/astra gpt-6.3-astra GPT-6.3-Astra max 7000
#
# After ECP5-white-rabbit's script (2026-12-31); round 1's, with a clone inside this repository, is in the history.
# - The reviewer works on a copy made by make_package.py: no names, no e-mail addresses, no git history.
# - Copilot's sandbox lets its shell write only in that folder, without a network.
# - It refuses to start when the plan has fewer credits left than the cap, so that nothing is billed as extra usage
#   (`gh api copilot_internal/user`, the logged-in account's own allowance). One credit is $0.01. Run one at a time.
# - Detached, nice 19. Its output, usage and transcript go to <folder>/../<Model-Version>.*
set -e
[ $# -eq 5 ] || { sed -n 4,5p "$0"; exit 2; }
HERE=$(cd "$(dirname "$0")" && pwd -P)
D=$1; MODEL=$2; NAME=$3; EFFORT=$4; LIMIT=$5
[ -e "$D" ] && { echo "$D exists"; exit 1; }
LEFT=$(gh api copilot_internal/user --jq '.quota_snapshots.premium_interactions | .entitlement - .credits_used | floor')
[ "$LEFT" -ge "$LIMIT" ] || { echo "the plan has $LEFT credits left, the cap is $LIMIT"; exit 1; }
mkdir -p "$D/tmp"
D=$(cd "$D" && pwd -P)
case $D in "$(dirname "$HERE")"/*) echo "choose a folder outside the repository"; exit 1 ;; esac
LOG=$(dirname "$D")/$NAME
python3 "$HERE/make_package.py" "$D/project"
PROMPT="You are $NAME (model id $MODEL) at reasoning effort $EFFORT, asked for an outside design review. Your working directory is the only place you can \
write, and you have no network. Read project/DESIGN_REVIEW_PROMPT.md in full now, then do the whole review it describes, in the project's copy in project/. Read nothing \
outside your working directory. Nobody will answer questions while you work: make reasonable choices and record them in REPORT.md. Write each finding into REPORT.md as \
soon as it is verified: the run can be stopped at any moment. Keep going until every section of REPORT.md is filled."
cd "$D"
COPILOT_AUTO_UPDATE=false TMPDIR=$D/tmp MPLCONFIGDIR=$D/tmp OMP_NUM_THREADS=1 \
nohup nice -n 19 ionice -c 3 setsid copilot -p "$PROMPT" --model "$MODEL" --reasoning-effort "$EFFORT" --max-ai-credits "$LIMIT" \
    --sandbox --allow-all-tools --allow-all-paths --allow-all-urls --excluded-tools task --no-ask-user --no-custom-instructions \
    --share "$LOG.session.md" --usage-output-file "$LOG.usage.json" --log-dir "$LOG.logs" > "$LOG.out" 2>&1 < /dev/null &
echo $! > "$LOG.pid"
echo "started $NAME ($MODEL, effort $EFFORT, at most $LIMIT of $LEFT credits): pid $(cat "$LOG.pid"), folder $D, log $LOG.out"
