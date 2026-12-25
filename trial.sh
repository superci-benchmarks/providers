#!/usr/bin/env bash
# 13 databases on one free ubuntu-24.04 runner. A: what does the published line "--health-interval 1s, retries 5" do to each?
# B: does starting the database beside the install give the wait back? About 8 minutes. Needs docker, node, bash.
set -u; export LC_ALL=C; W=$(mktemp -d); cd "$W" || exit 1; : > truth; : > health; LIMIT=40
now() { date +%s.%N; }
sub() { awk -v a="$1" -v b="$2" 'BEGIN{printf "%.2f", a-b}'; }
state() { docker inspect -f "{{.State.$2}}" "$1" 2>/dev/null; }

# When can a job use it? Its port opens on the container's own address (setup servers listen on a socket or on 127.0.0.1 only),
# then the right question gets an answer. Asks nothing inside the container before the port is open.
truth() { local c=$1 port=$2 right=$3 ip open end=$((SECONDS + LIMIT)) i=0
  ip=$(docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' "$c")
  until (exec 3<>"/dev/tcp/$ip/$port") 2>/dev/null; do i=$((i + 1))
    if [ $SECONDS -gt $end ] || { [ $((i % 20)) = 0 ] && [ "$(state "$c" Running)" != true ]; }; then echo "$c never never" >> truth; return; fi; sleep .05; done; open=$(now)
  until docker exec "$c" sh -c "${right//@H@/$ip}" >/dev/null 2>&1; do
    if [ $SECONDS -gt $end ] || [ "$(state "$c" Running)" != true ]; then echo "$c $open never" >> truth; return; fi; sleep .1; done
  echo "$c $open $(now)" >> truth; }
health() { local c=$1 s end=$((SECONDS + LIMIT))
  while s=$(state "$c" Health.Status); [ "$s" = starting ] && [ $SECONDS -le $end ] && [ "$(state "$c" Running)" = true ]; do sleep .05; done
  echo "$c ${s:-gone} $(now)" >> health; }

# go NAME PORT "the check people copy" "the right question" docker-options... IMAGE
go() { local n=$1 port=$2 usual=$3 right=$4 way c h t0 a b; shift 4
  for way in 1s start; do
    [ "$n $way" = "cassandra start" ] && continue                      # a minute for an answer we can compute
    h=(--health-interval 1s --health-timeout 5s --health-retries 5)
    [ $way = start ] && h=(--health-interval 10s --health-timeout 5s --health-retries 5 --health-start-period 90s --health-start-interval 250ms)
    c=$n-$way; docker run -d --name "$c" --health-cmd "$usual" "${h[@]}" "$@" >/dev/null || { echo "RESULT|$n|$way|did not start"; continue; }
    t0=$(date -d "$(state "$c" StartedAt)" +%s.%N)
    truth "$c" "$port" "$right" & a=$!; health "$c" & b=$!; wait $a $b
    awk -v c="$c" -v n="$n" -v w="$way" -v t0="$t0" -v up="$(state "$c" Running)" '
      FILENAME=="truth" && $1==c {open=$2; ready=$3} FILENAME=="health" && $1==c {st=$2; at=$3-t0}
      END { split("0.25 2.25 6.25 14.4 30.3 62.3 94.3",L," "); look="-"; for(i=1;i<=7;i++) if (L[i]>=at) {look=L[i]; break}
        o = open=="never" ? "never" : sprintf("%.2f", open-t0); r = ready=="never" ? "never" : sprintf("%.2f", ready-t0)
        v = st!="healthy" ? "RED" : (r=="never" ? "PASSED, NEVER USABLE" : (look+0.05<o+0 ? "TOO EARLY" : "ok"))
        printf "RESULT|%s|%s|port open %s|right answer %s|docker: %s at %.2f|job goes on at about %s|%s|running %s\n", n, w, o, r, st, at, look, v, up }' truth health
    [ "$(state "$c" Running)" = true ] || docker logs --tail 3 "$c" 2>&1 | cut -c1-200
    docker rm -fv "$c" >/dev/null 2>&1
  done; }

echo "== images"; s=$(now)
printf '%s\n' redis:8 postgres:18 postgis/postgis:17-3.5 mysql:8.4 mariadb:12 mongo:8 clickhouse/clickhouse-server:25.8 rabbitmq:4 apache/kafka:4.1.0 \
  elasticsearch:9.1.3 opensearchproject/opensearch:3 mcr.microsoft.com/mssql/server:2022-latest cassandra:5 | xargs -P5 -I{} sh -c 'docker pull -q {} >/dev/null || echo "RESULT|pull failed|{}"'
echo "all pulled in $(sub "$(now)" "$s") s"

echo "== A. the published line (1s, retries 5) and the finer one (start-period 90s, start-interval 250ms)"
go redis 6379 'redis-cli ping' 'redis-cli -h @H@ ping' redis:8
go postgres 5432 'pg_isready' 'pg_isready -h @H@' -e POSTGRES_PASSWORD=x postgres:18
go postgis 5432 'pg_isready' 'pg_isready -h @H@' -e POSTGRES_PASSWORD=x postgis/postgis:17-3.5
go mysql 3306 'mysqladmin ping' 'mysqladmin ping -h @H@' -e MYSQL_ROOT_PASSWORD=x -e MYSQL_DATABASE=app mysql:8.4
go mariadb 3306 'healthcheck.sh --connect --innodb_initialized' 'mariadb-admin ping -h @H@' -e MARIADB_ROOT_PASSWORD=x -e MARIADB_DATABASE=app mariadb:12
go mongo 27017 "mongosh --quiet --eval 'db.runCommand({ping:1}).ok'" "mongosh --quiet --host @H@ --eval 'db.runCommand({ping:1}).ok'" mongo:8
go mongo-with-user 27017 "mongosh --quiet --eval 'db.runCommand({ping:1}).ok'" "mongosh --quiet --host @H@ --eval 'db.runCommand({ping:1}).ok'" -e MONGO_INITDB_ROOT_USERNAME=u -e MONGO_INITDB_ROOT_PASSWORD=x mongo:8
go clickhouse 8123 'wget -q --spider http://127.0.0.1:8123/ping' 'wget -q --spider http://@H@:8123/ping' -e CLICKHOUSE_PASSWORD=x clickhouse/clickhouse-server:25.8
go sqlserver 1433 '/opt/mssql-tools18/bin/sqlcmd -C -S localhost -U sa -P Str0ng_Pass1 -b -Q "select 1"' '/opt/mssql-tools18/bin/sqlcmd -C -S @H@ -U sa -P Str0ng_Pass1 -b -Q "select 1"' -e ACCEPT_EULA=Y -e MSSQL_SA_PASSWORD=Str0ng_Pass1 mcr.microsoft.com/mssql/server:2022-latest
go kafka 9092 '/opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --list' '/opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --list' apache/kafka:4.1.0
go rabbitmq 5672 'rabbitmq-diagnostics -q ping' 'rabbitmq-diagnostics -q check_port_connectivity' rabbitmq:4
go elasticsearch 9200 'curl -sf http://localhost:9200/_cluster/health' 'curl -sf http://@H@:9200/_cluster/health' -e discovery.type=single-node -e xpack.security.enabled=false -e 'ES_JAVA_OPTS=-Xms512m -Xmx512m' elasticsearch:9.1.3
go opensearch 9200 'curl -sf http://localhost:9200/_cluster/health' 'curl -sf http://@H@:9200/_cluster/health' -e discovery.type=single-node -e DISABLE_SECURITY_PLUGIN=true -e 'OPENSEARCH_INITIAL_ADMIN_PASSWORD=Str0ng_Pass1!' -e 'OPENSEARCH_JAVA_OPTS=-Xms512m -Xmx512m' opensearchproject/opensearch:3
LIMIT=100; go cassandra 9042 "cqlsh -e 'describe cluster'" "cqlsh @H@ -e 'describe cluster'" cassandra:5
echo "part A done after $SECONDS s"

echo "== B. download + start beside an install, from nothing each time"
install() { mkdir "$1" && (cd "$1" && npm init -y && npm install --cache "$1/.npm" --ignore-scripts --no-audit --no-fund next@15 react@19 react-dom@19 typescript@5 eslint@9 jest@30 vite@7 tailwindcss@4) >/dev/null 2>&1; now > install.end; }
db() { docker run -d --name db "$@" >/dev/null 2>&1; timeout 90 bash -c "until docker exec db $ASK >/dev/null 2>&1; do sleep .2; done"; now > db.end; }
forget() { docker rm -fv db >/dev/null 2>&1; docker rmi -f "$1" >/dev/null 2>&1; }        # the image goes too, so that the next start downloads it
both() { local n=$1 img=$2 s one two r; shift 2
  for r in 1 2; do [ $SECONDS -gt 510 ] && { echo "RESULT|beside|$n|left out, time"; return; }
    forget "$img"; s=$(now); install "$W/$n-$r-alone"; one=$(sub "$(cat install.end)" "$s")
    s=$(now); db "$@" "$img"; two=$(sub "$(cat db.end)" "$s")
    forget "$img"; s=$(now); db "$@" "$img" & install "$W/$n-$r-beside"; wait
    echo "RESULT|beside|$n|try $r|install alone $one|database alone $two|together: install $(sub "$(cat install.end)" "$s"), database $(sub "$(cat db.end)" "$s")"
  done; }
export ASK='pg_isready -h 127.0.0.1'; both postgres postgres:18 -p 5432:5432 -e POSTGRES_PASSWORD=x
export ASK='mysqladmin ping -h 127.0.0.1'; both mysql mysql:8.4 -p 3306:3306 -e MYSQL_ROOT_PASSWORD=x
echo "done after $SECONDS s"
