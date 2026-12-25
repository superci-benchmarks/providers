#!/usr/bin/env bash
# use.sh NAME COMMAND: how many processors a command keeps busy, how long it takes, how much memory (one program's peak)
n=$1; shift; echo "::group::$n: $*"
/usr/bin/time -f "%P|%e|%M|%x" -o /tmp/use bash -c "$*" > /tmp/out 2>&1; tail -5 /tmp/out; echo "::endgroup::"
r=$(tail -1 /tmp/use); echo "USE|$n|$r|$*"
