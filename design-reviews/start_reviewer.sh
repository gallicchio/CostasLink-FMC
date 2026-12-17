#!/bin/sh
# Start one outside reviewer with GitHub's Copilot CLI, held to its own directory.
#
#   design-reviews/start_reviewer.sh <Copilot model id> <Model-Version> [reasoning effort, default high] [max AI credits]
#   e.g. design-reviews/start_reviewer.sh gpt-6.3-astra GPT-6.3-Astra max 6000
#
# Round 1 (2026-12-16) spent the month's plan in 67 minutes with four at once: run two at a time, Astra first,
# check the plan's remaining credits first (/usage in an interactive copilot session), and cap each run.
#
# - Makes design-reviews/<date>_<Model-Version>/, the model's working directory, and tells the model its name and
#   that directory.
# - With --sandbox, its shell commands can write only there and in the temp directory. Everything else is read-only
#   (the paths it may read are in Copilot's settings: `copilot config sandbox`). The sandbox has no network: on
#   Ubuntu, AppArmor's restriction on unprivileged user namespaces stops its private network from starting. Copilot's
#   own web tool, outside the sandbox, still reads public pages. --allow-all-paths turns off Copilot's own approval
#   of paths outside the working directory (nobody is there to approve); the sandbox still refuses every write
#   outside it, from the shell and from the file-edit tool alike (tested 2026-12-16, design-reviews/_runs/smoke).
# - Runs at nice 19 and ionice class 3, detached, so it outlives the shell that started it.
# - Its transcript, usage statistics (premium requests and tokens) and output go to design-reviews/_runs/
#   (git-ignored): the transcript can hold data sheet text and full paths.
# - A run that stops early resumes with: copilot --resume <session id> -p "continue the review" (same options).
set -e
[ $# -ge 2 ] || { sed -n 4,5p "$0"; exit 2; }
HERE=$(cd "$(dirname "$0")" && pwd -P)
ROOT=$(dirname "$HERE")
MODEL=$1
NAME=$2
EFFORT=${3:-high}
MAXCRED=${4:-}
DATE=$(date +%F)
D=$HERE/${DATE}_$NAME
RUNS=$HERE/_runs
LOG=$RUNS/${DATE}_$NAME
[ -e "$D" ] && { echo "$D exists: choose another name (add _r2)"; exit 1; }
mkdir -p "$D/work/big/tmp" "$RUNS"

PROMPT="You are $NAME (Copilot model id $MODEL), run through $(copilot --version | head -1) at reasoning effort \
$EFFORT, started $(date '+%F %H:%M %Z') by Claude Opus 5.5 for Jason, to do an outside design review. Your directory \
was made for you: design-reviews/${DATE}_$NAME/ ($D). It is your working directory and the only place you can \
write: your shell commands run in a sandbox that makes everything else read-only, and they have no network \
(tools/jlc_api.py cannot reach JLCPCB; Vivado may fail if it cannot write its settings), but your web tool can \
read public pages. Read $HERE/DESIGN_REVIEW_PROMPT.md in full now, then do the whole review it \
describes. Nobody will answer questions while you work: make reasonable choices and record them in REPORT.md. Keep \
going until REPORT.md is complete, with every section filled. Write each finding into REPORT.md as soon as it is verified: the run can be stopped at any moment, and only what is in the file counts."

cd "$D"
TMPDIR=$D/work/big/tmp MPLCONFIGDIR=$D/work/big/mpl OMP_NUM_THREADS=6 \
nohup nice -n 19 ionice -c 3 setsid copilot -p "$PROMPT" \
    --model "$MODEL" --reasoning-effort "$EFFORT" ${MAXCRED:+--max-ai-credits "$MAXCRED"} \
    --sandbox --allow-all-tools --allow-all-paths --allow-all-urls --no-ask-user \
    --add-dir "$ROOT" --add-dir "$ROOT/../CostasLink-PYNQ-Z2" --add-dir "$HOME/OpticsPCBs" \
    --share "$LOG.session.md" --usage-output-file "$LOG.usage.json" --log-dir "$LOG.logs" \
    > "$LOG.out" 2>&1 < /dev/null &
echo $! > "$LOG.pid"
echo "started $NAME ($MODEL, effort $EFFORT): pid $(cat "$LOG.pid"), directory $D, log $LOG.out"
