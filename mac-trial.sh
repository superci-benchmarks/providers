#!/usr/bin/env bash
# Two short jobs on GitHub's free Mac. Every result is one line that starts with "R,mac".
set -u
W=${RUNNER_TEMP:-$(mktemp -d)}; mkdir -p "$W/rb"; cd "$W" || exit 1
N=$(ls -d "${RUNNER_TOOL_CACHE:-/none}"/node/22*/arm64/bin 2>/dev/null | tail -1); [ -n "$N" ] && export PATH="$N:$PATH"
say() { echo "R,mac,$*" | tee -a "${GITHUB_STEP_SUMMARY:-/dev/null}"; }
limit() { perl -e 'alarm shift; exec @ARGV or exit 127' "$@"; }   # macOS has no `timeout`
say "machine,$(sysctl -n machdep.cpu.brand_string),$(sysctl -n hw.ncpu) CPUs,$(( $(sysctl -n hw.memsize) >> 30 )) GB,macOS $(sw_vers -productVersion),node $(node -v)"

# 1. the three steps runnersbench.com times on Macs, its own script (MIT) at the commit read on December 25
curl -fsSL https://codeload.github.com/lockyer-labs/runnersbench/tar.gz/c29efb236a957c58493d851af6ecbc636c81e7cf | tar xz
BENCH_ONLY=compile_redis,posthog_lint,zod_test limit 240 python3 runnersbench-*/bench/run.py --output "$W/rb.json" --workdir "$W/rb" >"$W/rb.log" 2>&1
python3 - "$W/rb.json" <<'P' | while read -r l; do say "$l"; done
import json, sys
try: b = json.load(open(sys.argv[1]))['benchmarks']
except Exception as e: print('steps,no result,%s' % e); sys.exit()
v = [b.get(k, {}).get('seconds') for k in ('compile_redis', 'posthog_lint', 'zod_test')]
print('steps,' + ('sum %.0f s' % sum(v) if None not in v else 'incomplete') + ',redis %s,lint %s,zod %s,%s tests' % (*[x and round(x, 1) for x in v], b.get('zod_test', {}).get('tests')))
P

# 2. React's own test job, as in the $1 day
npm i -g yarn@1.22.22 >/dev/null 2>&1
git clone -q --depth 1 -b v19.3.1 https://github.com/facebook/react && cd react || exit 1
s=$(date +%s); limit 120 yarn install --frozen-lockfile >"$W/install.log" 2>&1; i=$?
m=$(date +%s); limit 200 yarn test -r=stable --env=development --ci --shard=1/5 >"$W/test.log" 2>&1; t=$?; e=$(date +%s)
say "react,install $((m-s)) s (exit $i),tests $((e-m)) s (exit $t),$(grep -hE '^Tests:' "$W/test.log" | tail -1)"
[ "$i" = 0 ] || tail -15 "$W/install.log"; [ "$t" = 0 ] || tail -15 "$W/test.log"
