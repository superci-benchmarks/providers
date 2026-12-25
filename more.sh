#!/usr/bin/env bash
# What a machine tells about its image and its own age
p() { printf 'LOOK %s=%s\n' "$1" "$2"; }
p image "${ImageOS:-} ${ImageVersion:-}"; p runner_env "${RUNNER_ENVIRONMENT:-}"
p packages_changed "$(date -u -r /var/lib/dpkg/status +%F 2>/dev/null)"; p kernel_built "$(uname -v)"
p security_waiting "$(timeout 40 bash -c 'sudo apt-get update -qq >/dev/null 2>&1; apt-get -s dist-upgrade 2>/dev/null | grep -c "^Inst.*[Ss]ecurity"')"
p uptime "$(cut -d' ' -f1 /proc/uptime)"; p up_since "$(date -u -d "@$(( $(date +%s) - $(cut -d. -f1 /proc/uptime) ))" +%T)"; p now "$(date -u +%T)"
p nested "$(grep -m1 -oE '\b(vmx|svm)\b' /proc/cpuinfo || echo no)"; p mem_limit_mb "$(awk '{if($1!="max")print int($1/1048576)}' /sys/fs/cgroup/memory.max 2>/dev/null)"; p cpu_limit "$(cat /sys/fs/cgroup/cpu.max 2>/dev/null)"
p tz "$(date +%Z)"; p work "$(ls "$RUNNER_WORKSPACE/.." 2>/dev/null | tr '\n' ' ')"
