#!/bin/bash
# bench.sh JOB   does one job's kinds of work; for each it writes C,place,round,kind,ms,exit code,CPUs,processor
# Only the command named after "clock" is timed. What comes before it (clone, tools, downloads) is not.
set -uo pipefail
OUT=$GITHUB_WORKSPACE/clock.csv; L=$RUNNER_TEMP/bench; mkdir -p "$L"; : > "$OUT"
n=$(nproc); cpu=$(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2 | tr -s ' ,' ' ' | sed 's/^ //'); S=$(command -v sudo || true)
say()   { echo "$*" | tee -a "$OUT"; }
line()  { say "C,$PLACE,$ROUND,$1,$2,$3,$n,$cpu"; }
prep()  { local c=0; "$@" >"$L/prep.log" 2>&1 || c=$?; [ $c = 0 ] && return; line "prep-$JOB" 0 $c; echo "could not prepare: $*"; tail -20 "$L/prep.log"; exit 1; }
need()  { local w; for w in "$@"; do command -v "${w%%:*}" >/dev/null || { echo "N,$PLACE,$ROUND,$JOB,${w%%:*} was missing" | tee -a "$OUT"; prep $S apt-get update; prep $S apt-get install -y ${w#*:}; }; done; }
get()   { prep git clone -q --depth 1 -b "$2" "https://github.com/$1" "$RUNNER_TEMP/w"; cd "$RUNNER_TEMP/w" || exit 1; }
clock() { local k=$1 c=0 s; shift; s=$(date +%s%N); setsid -w timeout -k 10 840 "$@" >"$L/$k.log" 2>&1 </dev/null || c=$?; line "$k" $(( ($(date +%s%N) - s) / 1000000 )) $c; [ $c = 0 ] || { bad=1; echo "$k failed with $c:"; grep -nE '(^|[[:space:]])(--- FAIL|FAIL|panic:|error|Error|ERROR|Killed|FAILED)' -A6 "$L/$k.log" | head -70; echo "its last lines:"; tail -15 "$L/$k.log"; }; }
found() { say "T,$PLACE,$ROUND,$1,$(sed 's/\x1b\[[0-9;]*m//g' "$L/$1.log" | grep -E "$2" | tail -1 | tr -s ' ,' ' ')"; }
JOB=$1; bad=0
# The same words from the machine everywhere: with TERM=dumb the tests of GitHub's CLI wait for lines nobody types.
echo "TERM was ${TERM-not set}, COLORTERM ${COLORTERM-not set}"; unset TERM COLORTERM
case $JOB in
  react)      prep npm i -g yarn@1.22.22; get facebook/react v19.3.1
              clock packages yarn install --frozen-lockfile
              clock jest yarn test -r=stable --env=development --ci --shard=1/5; found jest '^Tests:' ;;
  excalidraw) prep npm i -g yarn@1.22.22; get excalidraw/excalidraw v0.18.1; prep yarn install --frozen-lockfile
              clock lint npx eslint --ext .js,.ts,.tsx .
              clock types yarn test:typecheck
              cd excalidraw-app; clock bundle npx vite build; found bundle 'built in' ;;
  # (The one test left out expects a write to fail, which it never does for root, and three places run jobs as root.)
  cli)        need ssh:openssh-client; get cli/cli v2.90.0; prep go mod download; G=$(go list ./... | grep -v '/internal/prompter$')   # its tests wait one second for a pretend terminal: a busy machine misses it, a "dumb" one hangs
              clock go go test -skip '^TestMigrationWriteErrors$' $G; say "T,$PLACE,$ROUND,go,$(grep -c '^ok' "$L/go.log") packages ok" ;;
  ripgrep)    export CARGO_HOME=$RUNNER_TEMP/cargo RUSTUP_HOME=$RUNNER_TEMP/rustup
              need "cc:gcc libc6-dev"
              prep curl -sSfo "$L/rustup.sh" https://sh.rustup.rs
              prep sh "$L/rustup.sh" -y -q --no-modify-path --profile minimal --default-toolchain 1.100.1; PATH=$CARGO_HOME/bin:$PATH
              get BurntSushi/ripgrep 16.0.0; prep cargo fetch --locked; clock rust cargo build --release --locked ;;
  django)     get django/django 6.1.4; { python3 -c 'import sqlite3' 2>/dev/null && [ -d /usr/share/zoneinfo/Europe ]; } || { say "N,$PLACE,$ROUND,$JOB,sqlite or time zones were missing"; prep $S apt-get update; prep $S apt-get install -y libsqlite3-0 tzdata; }
              prep python3 -m pip install -q -e .; cd tests || exit 1
              clock python python3 runtests.py queries admin_views; found python '^Ran ' ;;
  hugo)       get gohugoio/hugo v0.155.0; prep docker info; clock docker docker build -q . ;;
  nothing)    line nothing 0 0 ;;
esac
say "M,$PLACE,$ROUND,$JOB,$(free -m | awk '/Mem/{print $2}') MB,$(df -BG --output=avail / | tail -1 | tr -d ' ') free,$(. /etc/os-release; echo "$PRETTY_NAME")"
exit $bad
