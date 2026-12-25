#!/usr/bin/env bash
# React's own test job, 2, 3 and 1 at once, each held to 2 CPUs and 4 GB, each with an empty cache of its own.
set -u; export PATH="$(ls -d /opt/hostedtoolcache/node/22.*/x64/bin | tail -1):$PATH"
say() { echo "R,$*" | tee -a "${GITHUB_STEP_SUMMARY:-/dev/null}"; }
now() { date +%s.%N; }; since() { awk -v a="$1" -v b="$(now)" 'BEGIN{printf "%.1f", b-a}'; }
START=$(now)
say "machine,$(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2- | xargs),$(nproc) CPUs,$(awk '/MemTotal/{printf "%.1f GB", $2/1048576}' /proc/meminfo)"
node how-many.js | while read -r l; do say "script,$l"; done
git clone -q --depth 1 -b v19.3.1 https://github.com/facebook/react "$RUNNER_TEMP/react"; cd "$RUNNER_TEMP/react" || exit 1
a=$(now); yarn install --frozen-lockfile >"$RUNNER_TEMP/install.log" 2>&1; say "install,exit $?,$(since "$a") s"
one() { # how many at once, which of them
  local d="$RUNNER_TEMP/job-$1-$2" a c anon; mkdir -p "$d"; a=$(now)
  sudo systemd-run --quiet --scope --uid="$(id -u)" --gid="$(id -g)" -p CPUQuota=200% -p MemoryMax=4G -p MemorySwapMax=0 \
    env PATH="$PATH" HOME="$HOME" TMPDIR="$d" CI=true bash -c '
      g=/sys/fs/cgroup$(cut -d: -f3 /proc/self/cgroup); (while sleep 1; do awk "/^anon /{print \$2}" "$g/memory.stat"; done >"$TMPDIR/anon" 2>/dev/null) & w=$!
      yarn test -r=stable --env=development --ci --shard=1/5 --maxWorkers=1 >"$TMPDIR/log" 2>&1; c=$?
      kill $w; echo "$c $(sort -n "$TMPDIR/anon" | tail -1)" >"$TMPDIR/end"'
  c=killed anon=0; [ -s "$d/end" ] && read -r c anon <"$d/end"
  say "react,$1 at once,job $2,exit $c,$(since "$a") s,its programs held $((${anon:-0} / 1048576)) MB at most"
}
for n in 2 3 1; do
  if [ "$(since "$START" | cut -d. -f1)" -gt 440 ]; then say "no time left for $n at once"; break; fi
  for i in $(seq "$n"); do one "$n" "$i" & done; wait
done
