#!/usr/bin/env bash
# Checks every few minutes for one long GitHub Actions run, because GitHub starts
# scheduled runs hours apart even when the schedule says every 5 minutes.
set -u
RUN_FOR=${RUN_FOR:-20100}        # seconds: 5h35m, safely under GitHub's 6 hour job limit
EVERY=${EVERY:-300}              # seconds between checks
LAST_DAY=${LAST_DAY:-2027-01-17} # last day to add classes
MAX_FAILS=6                      # give up (and let GitHub email you) after this many in a row

end=$((SECONDS + RUN_FOR))
fails=0
while :; do
  if [[ "$(TZ=America/Phoenix date +%F)" > "$LAST_DAY" ]]; then
    echo "The last day to add classes has passed, so there's nothing to check."
    exit 0
  fi
  started=$SECONDS
  echo "== $(TZ=America/Phoenix date '+%a %b %d %I:%M %p')"

  # Pick up edits to check.py, such as new class numbers, without waiting for a new run.
  git pull -q --rebase || { git rebase --abort 2>/dev/null; echo "Pull failed, carrying on."; }

  if python check.py; then
    fails=0
  else
    fails=$((fails + 1))
    echo "Check failed ($fails in a row)"
    [ "$fails" -ge "$MAX_FAILS" ] && exit 1
  fi

  git add state.json
  git diff --cached --quiet || git commit -qm "update state"
  # Also retries a push that failed last time.
  [ -z "$(git log '@{u}..' --oneline)" ] || git push -q || echo "Push failed, will retry."

  wait_for=$((EVERY - (SECONDS - started)))
  [ "$wait_for" -lt 0 ] && wait_for=0
  [ $((SECONDS + wait_for)) -ge "$end" ] && exit 0
  sleep "$wait_for"
done
