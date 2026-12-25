#!/bin/bash
# copies.sh DIR: fetches each pinned commit alone (depth 1) and says how long it took, then writes a commit with the
# same files and no parent into DIR/NAME.git. Name and date are fixed, so the new commit is the same one every time.
set -euo pipefail
D=$1; mkdir -p "$D"
export GIT_AUTHOR_NAME=copy GIT_AUTHOR_EMAIL=copy@example.com GIT_AUTHOR_DATE='2026-12-25T00:00:00Z'
export GIT_COMMITTER_NAME=copy GIT_COMMITTER_EMAIL=copy@example.com GIT_COMMITTER_DATE='2026-12-25T00:00:00Z'
clock() { perl -MTime::HiRes=time -e 'printf "%.2f", time'; }
since() { perl -MTime::HiRes=time -e 'printf "%.1f", time - $ARGV[0]' "$1"; }
while read -r name url sha; do
  git init -q --bare "$D/$name.alone"
  t=$(clock); git -C "$D/$name.alone" fetch -q --depth 1 "$url" "$sha"; echo "TIME alone $name $(since "$t")"
  commit=$(git -C "$D/$name.alone" commit-tree "$sha^{tree}" -m "$name at ${sha:0:7}, without its history")
  git init -q --bare "$D/$name.git"; git -C "$D/$name.alone" push -q "$D/$name.git" "$commit:refs/heads/main"
  echo "$name: $commit, commits $(git -C "$D/$name.git" rev-list --count main), files $(git -C "$D/$name.git" rev-parse 'main^{tree}'), files of the pinned commit $(git -C "$D/$name.alone" rev-parse "$sha^{tree}")"
done <<L
tree-sitter-cpp https://github.com/tree-sitter/tree-sitter-cpp 5cb9b693cfd7bfacab1d9ff4acac1a4150700609
tree-sitter-typescript https://github.com/zed-industries/tree-sitter-typescript e2c53597d6a5d9cf7bbe8dccde576fe1e46c5899
L
