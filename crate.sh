#!/bin/bash
# crate.sh ROUND: fetches the two git dependencies of ./crate, each time with an empty cargo home:
#   pinned  as they are pinned: cargo asks for the commit with everything before it
#   alone   the same two commits alone, by git (depth 1) and by cargo (its unstable option), from the same addresses
#   copies  copies with the same files in one commit, from this machine's disk
# Even rounds go the other way round.
set -euo pipefail
round=$1; here=$(cd "$(dirname "$0")" && pwd); W=${RUNNER_TEMP:-$(mktemp -d)}/two; file=file://
case "$(uname -s)" in MINGW* | MSYS*) W=$(cygpath -m "$W"); file=file:///;; esac
rm -rf "$W"; mkdir -p "$W"
clock() { perl -MTime::HiRes=time -e 'printf "%.2f", time'; }
since() { perl -MTime::HiRes=time -e 'printf "%.1f", time - $ARGV[0]' "$1"; }
stamp() { perl -MTime::HiRes=time -ne 'BEGIN { $| = 1; $t = time } s/\r//g; printf "%6.1f  %s", time - $t, $_'; }
fetch() { # NAME FOLDER [options]
  local name=$1 folder=$2 t; shift 2; t=$(clock)
  (cd "$folder" && CARGO_HOME="$W/home-$name" cargo +1.100.0 "$@" fetch --locked 2>&1 | stamp)
  t=$(since "$t"); echo "TIME cargo $name $t"; du -sm "$W/home-$name"/git/db/* | sed "s|$W/||"
  echo "| $name | $t |" >> "${GITHUB_STEP_SUMMARY:-/dev/null}"
}
pinned() { echo "== as pinned"; fetch pinned "$here/crate"; }
alone() {
  echo "== the two commits alone, git"; bash "$here/copies.sh" "$W/copies"
  echo "== the two commits alone, cargo"; RUSTC_BOOTSTRAP=1 fetch alone "$here/crate" -Zgit=shallow-deps
}
copies() {
  echo "== copies with one commit"; cp -R "$here/crate" "$W/crate"
  perl -pi -e 's|github.com/tree-sitter/tree-sitter-cpp|github.com/zed-industries/tree-sitter-cpp|; s|5cb9b693cfd7bfacab1d9ff4acac1a4150700609|826f764bd61daf5c55ee645bd2e4883352022ed9|g; s|e2c53597d6a5d9cf7bbe8dccde576fe1e46c5899|9189800323f586bf418f4d43498d57592478f0e3|g' "$W/crate/Cargo.toml" "$W/crate/Cargo.lock"
  for n in tree-sitter-cpp tree-sitter-typescript; do git config --global "url.$file$W/copies/$n.git.insteadOf" "https://github.com/zed-industries/$n"; done
  fetch copies "$W/crate"
  for n in tree-sitter-cpp tree-sitter-typescript; do git config --global --unset "url.$file$W/copies/$n.git.insteadOf"; done
}
printf '%s\n' "### ${ImageOS:-here}, round $round" '' '`cargo fetch` of two git dependencies, empty cargo home (pinned: as they are pinned; alone: the same two commits without what came before; copies: one commit each, from disk)' '' '| | seconds |' '|---|---|' >> "${GITHUB_STEP_SUMMARY:-/dev/null}"
if [ $((round % 2)) = 1 ]; then pinned; alone; copies; else alone; copies; pinned; fi
