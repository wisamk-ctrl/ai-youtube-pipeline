#!/usr/bin/env bash
# Push this checkout's new commit(s) to main, rebasing onto whatever landed meanwhile. Three tries.
#
#   bash scripts/push_main.sh [--autostash] || { echo "::error::Could not save <what>: <what to do>"; exit 1; }
#
# Exit 0 once pushed, 1 after three failed tries: the caller says what was lost (::error, or ::warning where a
# lost save is harmless). Two faults this replaces (2026-12-10):
#   - `for …; do git pull --rebase && git push && break; sleep 5; done` exits 0 after three failed pushes, so a
#     release queue that never reached main left the episode private with a green run.
#   - a `git pull --rebase` that stops on a conflict leaves the rebase open and the conflict markers in the files;
#     the next step read them (news-watch 47914303130, 7 Dec: data/breaking.json). Every failed pull is aborted
#     here, so the checkout is back on this run's own commit, clean, whatever happens.
# Other conflicts are not merged here (scripts/save_queue.sh merges the posting queue): the step fails and says so.
# PUSH_RETRY_SLEEP (seconds per try, default 5) is for the tests.
set -u
auto=()
if [ "${1:-}" = "--autostash" ]; then auto=(--autostash); shift; fi
pause="${PUSH_RETRY_SLEEP:-5}"
# The JSON files .gitattributes marks merge=jsonq (the release queue, the used stock and photos) are merged entry by
# entry when main changed them meanwhile, instead of stopping on a conflict (2026-12-13: W50-en not queued).
here="$(cd "$(dirname "$0")" && pwd)"
py="$(command -v python3 || command -v python)"
[ -n "$py" ] && git config merge.jsonq.driver "\"$py\" \"$here/json_merge.py\" %O %A %B"
# A run started on another branch puts only the commits it made itself on main, from a clean copy of main
# (2026-12 rule "nothing unreviewed reaches main"; found 2027-01-01: a voicelisten on a fix branch rebased the whole
# branch onto main to save its spend ledger, and only a conflict stopped it). Its own checkout is left as it is.
base="$(git rev-parse -q --verify refs/push_main/done || echo "${GITHUB_SHA:-}")"
tip="$(git rev-parse HEAD)"
if [ -n "${GITHUB_REF_NAME:-}" ] && [ "$GITHUB_REF_NAME" != main ]; then
  if [ -z "$base" ] || ! git merge-base --is-ancestor "$base" HEAD; then
    echo "push_main: on branch $GITHUB_REF_NAME, and where this run started is not known; main left as it is" >&2
    exit 1
  fi
  for i in 1 2 3; do
    copy="$(mktemp -d)"
    if git fetch -q origin +main:refs/push_main/target && git worktree add -q --detach "$copy/m" refs/push_main/target; then
      if git -C "$copy/m" cherry-pick "$base..$tip" >/dev/null && git -C "$copy/m" push -q origin HEAD:main; then
        git worktree remove --force "$copy/m"
        git update-ref refs/push_main/done "$tip"
        exit 0
      fi
      git worktree remove --force "$copy/m"
    fi
    [ "$i" -lt 3 ] && sleep $((i * pause))
  done
  echo "push_main: main was not updated after 3 tries" >&2
  exit 1
fi
for i in 1 2 3; do
  if git pull -q --rebase "${auto[@]}" origin main; then
    git push -q origin HEAD:main && exit 0
  else
    git rebase --abort >/dev/null 2>&1 || true
  fi
  [ "$i" -lt 3 ] && sleep $((i * pause))
done
echo "push_main: main was not updated after 3 tries" >&2
exit 1
