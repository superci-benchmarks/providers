#!/usr/bin/env bash
# One tool, as it comes and with one line changed, by turns inside one job. Usage: bash trial.sh GROUP
# GROUP: vitest playwright mocha node mypy phpunit phpcs rspec maven modules ctest nextest deno   (each under 10 minutes)
# HOLD=0,1 holds everything to two processors. On GitHub's free x64 runner 0 and 1 are the two halves of one core
# (what a private repository gets there); 0,2 are two real cores (what most other places give).
# Prints: ROW|cpus|hold|tool|round|line|seconds|cpus busy|exit|what the tool counted
set -u
G=${1:?group}; H=${HOLD:-}; [ -n "$H" ] && [ -z "${HELD:-}" ] && HELD=1 exec taskset -c "$H" bash "$0" "$@"
export CI=true; N=$(nproc); W=$(mktemp -d); cd "$W" || exit 1
echo "MACHINE $N cpus, hold '${H:-none}', $(lscpu | sed -n 's/^Model name: *//p' | head -1), threads of cpu0: $(cat /sys/devices/system/cpu/cpu0/topology/thread_siblings_list 2>/dev/null), $(free -g | awk '/Mem/{print $2}') GB"
busy() { awk '/^cpu /{print $2+$3+$4+$7+$8+$9}' /proc/stat; }
quiet() { "$@" >setup.log 2>&1 || { echo "SETUP FAILED: $*"; tail -5 setup.log; }; }
clone() { git clone -q --depth 1 -b "$2" "https://github.com/$1" src 2>/dev/null || { echo "CLONE FAILED $1 $2"; exit 0; }; cd src || exit 0; }
run() { # tool, round, line as written, command
  local a b x y c; b=$(busy); a=$(date +%s.%N); timeout 170 bash -c "$4" >"$W/out" 2>&1; c=$?; x=$(date +%s.%N); y=$(busy)
  echo "ROW|$N|${H:-all}|$1|$2|$3|$(awk -v a="$a" -v x="$x" 'BEGIN{printf "%.1f",x-a}')|$(awk -v a="$a" -v x="$x" -v b="$b" -v y="$y" 'BEGIN{printf "%.2f",(y-b)/100/(x-a)}')|$c|$(sed 's/\x1b\[[0-9;]*m//g' "$W/out" | grep -aE "$COUNT" | tail -1 | tr -s ' \t' ' ' | cut -c1-120)"
  [ "$c" = 0 ] || { [ "$2" = 1 ] && tail -4 "$W/out" | cut -c1-200; }
}
turns() { # tool, count pattern, then pairs: line, command. The first run fills caches and is printed as round 0.
  local t=$1; COUNT=$2; shift 2; run "$t" 0 "$1" "$2"; local r i a=("$@")
  for r in 1 2; do for ((i=0; i<${#a[@]}; i+=2)); do [ $SECONDS -lt 500 ] && run "$t" $r "${a[i]}" "${a[i+1]}"; done; done
}
node22() { export PATH="$(ls -d /opt/hostedtoolcache/node/22.*/*/bin | tail -1):$PATH"; }
py() { export PATH="$(ls -d /opt/hostedtoolcache/Python/3.13.*/*/bin | tail -1):$PATH"; }
java21() { export JAVA_HOME="${JAVA_HOME_21_X64:-${JAVA_HOME_21_arm64:-}}"; }
case $G in
vitest) node22; clone vuejs/core v3.5.48; quiet npx --yes pnpm@12.29.0 install --frozen-lockfile --ignore-scripts
  v='npx vitest run --project unit --project unit-jsdom --project unit-gc --reporter=dot'
  turns vitest 'Tests ' "vitest run" "$v" "--maxWorkers=100%" "$v --maxWorkers=100%" ;;
playwright) node22; clone microsoft/playwright v1.66.1; cd examples/todomvc || exit 0; quiet npm i --no-audit --no-fund; quiet npx playwright install --with-deps chromium
  p='npx playwright test --reporter=line'
  turns playwright 'passed|failed' "workers: 1 (its own CI setting)" "$p" "--workers=50% (its default)" "$p --workers=50%" "--workers=100%" "$p --workers=100%" "--workers=200%" "$p --workers=$((N*2))" ;;
mocha) node22; clone eslint/eslint v10.17.0; quiet npm i --ignore-scripts --no-audit --no-fund
  m='npx mocha -R dot -t 60000 "tests/lib/rules/[a-m]*.js"'
  turns mocha 'passing' "mocha" "$m" "--parallel" "$m --parallel" "--parallel --jobs $N" "$m --parallel --jobs $N" ;;
node) node22; clone fastify/fastify v5.12.10; quiet npm i --ignore-scripts --no-audit --no-fund
  n='node --test --test-reporter=tap'
  turns node '^# pass' "node --test" "$n 'test/**/*.test.js'" "--test-concurrency=$N" "$n --test-concurrency=$N 'test/**/*.test.js'" ;;
mypy) py; clone python/mypy v2.5.0; quiet python -m pip install -q mypy==2.5.0 -r test-requirements.txt
  m='cd / && mypy --cache-dir=$(mktemp -d) --config-file '"$PWD"'/mypy_self_check.ini '"$PWD"'/mypy '"$PWD"'/mypyc'
  turns mypy 'Success|Found' "mypy" "$m" "-n $N" "$m -n $N" ;;
phpunit) clone briannesbitt/Carbon 3.16.1; quiet composer require -q --dev -W --no-interaction "brianium/paratest:^7.4"
  turns phpunit '^(Tests:|OK)' "phpunit" "vendor/bin/phpunit --exclude-testsuite phpstan" "paratest" "vendor/bin/paratest -p$N --exclude-testsuite phpstan" ;;
phpcs) clone briannesbitt/Carbon 3.16.1; quiet composer install -q --no-interaction
  turns phpcs '^Time' "phpcs" "vendor/bin/phpcs --standard=PSR12 --report=summary src tests; [ \$? -lt 16 ]" "--parallel=$N" "vendor/bin/phpcs --standard=PSR12 --report=summary --parallel=$N src tests; [ \$? -lt 16 ]" ;;
rspec) export PATH="$(ls -d /opt/hostedtoolcache/Ruby/3.4.*/*/bin | tail -1):$PATH"; clone rubocop/rubocop v1.93.0; echo "gem 'parallel_tests'" >>Gemfile; quiet bundle install --quiet
  d='spec/rubocop/cop/layout spec/rubocop/cop/lint spec/rubocop/cop/style'
  turns rspec 'examples,' "rspec" "bundle exec rspec $d" "parallel_rspec" "bundle exec parallel_rspec -n $N $d" ;;
maven) java21; clone apache/commons-lang rel/commons-lang-3.22.0; q='mvn -q -B -Drat.skip -Dcheckstyle.skip -Dspotbugs.skip -Dcyclonedx.skip'; quiet timeout 200 $q test-compile
  turns maven 'Tests run' "mvn test" "mvn -B -Drat.skip surefire:test" "-DforkCount=$N" "mvn -B -Drat.skip surefire:test -DforkCount=$N" ;;
modules) java21; clone iluwatar/java-design-patterns master; l=$(sed -n 's/.*<module>\(.*\)<\/module>.*/\1/p' pom.xml | head -16 | paste -sd, -); quiet timeout 280 mvn -q -B test -pl "$l" -Dspotless.check.skip -Dspotless.skip
  m="mvn -B clean test -pl $l -Dspotless.check.skip -Dspotless.skip"
  turns "maven, 16 modules" 'Total time' "mvn test" "$m" "-T1C" "$m -T1C" ;;
ctest) clone libjpeg-turbo/libjpeg-turbo 3.2.2; quiet cmake -B b -DCMAKE_BUILD_TYPE=Release -DWITH_SIMD=0
  turns "cmake --build" 'Built target' "cmake --build" "cmake --build b --clean-first" "CMAKE_BUILD_PARALLEL_LEVEL=$N" "CMAKE_BUILD_PARALLEL_LEVEL=$N cmake --build b --clean-first"
  turns ctest 'tests passed' "ctest" "ctest --test-dir b" "CTEST_PARALLEL_LEVEL=$N" "CTEST_PARALLEL_LEVEL=$N ctest --test-dir b" ;;
nextest) clone tokio-rs/tokio tokio-1.55.0; mkdir -p "$W/bin"; curl -q -LsSf "https://get.nexte.st/latest/linux$([ "$(uname -m)" = aarch64 ] && echo -arm)" | tar zxf - -C "$W/bin"; export PATH="$W/bin:$PATH"
  quiet timeout 280 cargo test -q -p tokio --features full --tests --no-run
  turns "cargo test" 'Summary|test result' "cargo test" "cargo test -p tokio --features full --tests" "cargo nextest run" "cargo nextest run -p tokio --features full" ;;
deno) curl -q -fsSL https://deno.land/install.sh | DENO_INSTALL="$W/deno" sh -s -- --yes >/dev/null 2>&1; export PATH="$W/deno/bin:$PATH"; clone denoland/std release-2026.09.24
  d='deno test --no-check -A --ignore=_tools/,_tmp/'
  turns "deno test" 'passed' "deno test" "$d" "--parallel" "$d --parallel" ;;
*) echo "no such group: $G" ;;
esac
echo "DONE $G in $SECONDS s"
