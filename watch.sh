#!/bin/bash
# watch.sh FOLDER   while a suite runs, keeps the containers' events and the logs of Tempo and the collector
mkdir -p "$1"; cd "$1" || exit 1
now() { date -u +%Y-%m-%dT%H:%M:%S.%NZ; }
docker events --filter type=container --format '{{.TimeNano}} {{.Actor.Attributes.name}} {{.Action}} {{.Actor.Attributes.signal}} {{.Actor.Attributes.exitCode}}' > events.txt &
follow() {
  local since; since=$(now)
  while :; do docker logs -f -t --since "$since" "$1" >> "$1.txt" 2>&1; since=$(now); sleep 0.2; done
}
follow tempo &
follow otel-collector &
wait
