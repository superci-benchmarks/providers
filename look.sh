#!/usr/bin/env bash
# One look at a machine: what it is, how fast its parts are, what is on it. Prints LOOK name=value lines. About a minute.
p() { printf 'LOOK %s=%s\n' "$1" "$2"; }
has() { command -v "$1" >/dev/null 2>&1; }
med() { sort -n | awk '{a[NR]=$1} END{if(NR) print a[int((NR+1)/2)]}'; }
now() { date +%s.%N; }
since() { awk -v a="$1" -v b="$(now)" 'BEGIN{printf "%.3f", b-a}'; }
T=$(mktemp -d)
p uptime "$(cut -d' ' -f1 /proc/uptime)"; p started "$(now)"
p cpu "$(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2- | sed 's/^ *//')"
p cores "$(nproc)"; p cores_seen "$(grep -c ^processor /proc/cpuinfo)"
if has lscpu; then
  p threads_per_core "$(lscpu | awk -F: '/Thread\(s\) per core/{gsub(/ /,"",$2);print $2}')"
  p sockets "$(lscpu | awk -F: '/Socket\(s\)/{gsub(/ /,"",$2);print $2}')"
  p l3 "$(lscpu | awk -F: '/L3/{sub(/^ */,"",$2);print $2}')"
  p hypervisor "$(lscpu | awk -F: '/Hypervisor vendor/{gsub(/ /,"",$2);print $2}')"
fi
p mhz "$(grep -m1 'cpu MHz' /proc/cpuinfo | cut -d: -f2 | tr -d ' ')"
for f in avx2 avx512f sha_ni; do grep -m1 -qw "$f" /proc/cpuinfo && p "flag_$f" 1 || p "flag_$f" 0; done
p mem_mb "$(awk '/MemTotal/{print int($2/1024)}' /proc/meminfo)"; p mem_free_mb "$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)"
p swap_mb "$(awk '/SwapTotal/{print int($2/1024)}' /proc/meminfo)"
p disk_total_mb "$(df -m --output=size . | tail -1 | tr -d ' ')"; p disk_free_mb "$(df -m --output=avail . | tail -1 | tr -d ' ')"
p fs "$(df --output=fstype . | tail -1)"; p shm_mb "$(df -m --output=size /dev/shm 2>/dev/null | tail -1 | tr -d ' ')"
p kernel "$(uname -r)"; p os "$(. /etc/os-release; echo "$ID $VERSION_ID")"; p virt "$(systemd-detect-virt 2>/dev/null || true)"
p kvm "$([ -e /dev/kvm ] && { [ -w /dev/kvm ] && echo usable || echo there; } || echo no)"
p sudo "$(sudo -n true 2>/dev/null && echo yes || echo no)"; p user "$(id -un)"
p docker "$(timeout 8 docker version --format '{{.Server.Version}} {{.Server.Os}}' 2>/dev/null || echo no)"
p nofile "$(ulimit -n)"; p ipv6 "$(timeout 4 bash -c '</dev/tcp/ipv6.google.com/443' 2>/dev/null && echo yes || echo no)"
# whose network, and where: the address itself is not kept
curl -s --max-time 6 https://ipinfo.io/json 2>/dev/null | sed -n -E 's/^ *"(city|region|country|org|timezone)": "([^"]*)".*/LOOK net_\1=\2/p'
# how far the usual places are: the middle of five, whole request, in milliseconds
for u in github=https://github.com/robots.txt api=https://api.github.com/zen npm=https://registry.npmjs.org/is-odd pypi=https://pypi.org/simple/six/ dockerhub=https://registry-1.docker.io/v2/ crates=https://index.crates.io/se/rd/serde ghcr=https://ghcr.io/v2/ s3east=https://s3.us-east-1.amazonaws.com/ s3eu=https://s3.eu-central-1.amazonaws.com/; do
  ( n=${u%%=*}; for i in 1 2 3 4 5; do curl -s -o /dev/null --max-time 5 -w '%{time_connect} %{time_total}\n' "${u#*=}"; done > "$T/$n"
    p "ms_$n" "$(awk '{print $2*1000}' "$T/$n" | med | cut -d. -f1)"; p "connect_ms_$n" "$(awk '{print $1*1000}' "$T/$n" | med | awk '{printf "%.1f",$1}')" ) &
done; wait
# how fast big files come: at most 8 seconds each
p mbps_github "$(curl -sL -o /dev/null --max-time 8 -w '%{speed_download}' https://github.com/ollama/ollama/releases/download/v0.40.26/ollama-linux-amd64.tar.zst | awk '{printf "%.0f",$1*8/1e6}')"
p mbps_cloudflare "$(curl -s -o /dev/null --max-time 6 -w '%{speed_download}' 'https://speed.cloudflare.com/__down?bytes=500000000' | awk '{printf "%.0f",$1*8/1e6}')"
# disk: one large file to the disk, then 300 small writes that each wait for it
a=$(now); dd if=/dev/zero of="$T/big" bs=1M count=1024 conv=fdatasync 2>/dev/null; s=$(since "$a"); p disk_write_mbs "$(awk -v s="$s" 'BEGIN{printf "%.0f",1024/s}')"; rm -f "$T/big"
a=$(now); dd if=/dev/zero of="$T/sync" bs=4k count=300 oflag=dsync 2>/dev/null; s=$(since "$a"); p fsync_ms "$(awk -v s="$s" 'BEGIN{printf "%.2f",s/300*1000}')"
a=$(now); mkdir -p "$T/many"; ( cd "$T/many" && for i in $(seq 40); do mkdir $i; done && awk 'BEGIN{s=sprintf("%2000s","x"); for(i=1;i<=40;i++) for(j=1;j<=250;j++){f=i"/"j; print s > f; close(f)}}' ); p files_10000_s "$(since "$a")"
a=$(now); rm -rf "$T/many"; p files_delete_s "$(since "$a")"
# what is on it
p packages "$(dpkg-query -W 2>/dev/null | wc -l | tr -d ' ')"; p commands "$(compgen -c | sort -u | wc -l | tr -d ' ')"; p used_mb "$(df -m --output=used / | tail -1 | tr -d ' ')"
v() { n=$1; shift; if has "${1}"; then x=$(timeout 6 "$@" 2>&1 | grep -m1 -oE '[0-9]+\.[0-9]+(\.[0-9]+)?' | head -1); echo "LOOK tool_$n=${x:-yes}"; else echo "LOOK tool_$n=no"; fi; }
v git git --version & v node node --version & v npm npm --version & v yarn yarn --version & v pnpm pnpm --version & v bun bun --version & v deno deno --version & v python python3 --version & v pip pip3 --version & v uv uv --version & v go go version & v rust rustc --version & v cargo cargo --version & v java java -version & v mvn mvn --version & v gradle gradle --version & wait
v ruby ruby --version & v php php --version & v composer composer --version & v dotnet dotnet --version & v gcc gcc --version & v clang clang --version & v cmake cmake --version & v ninja ninja --version & v make make --version & v swift swift --version & v kotlin kotlinc -version & v buildx docker buildx version & v compose docker compose version & v podman podman --version & v kubectl kubectl version --client & v helm helm version & wait
v terraform terraform version & v aws aws --version & v gcloud gcloud --version & v az az version & v gh gh --version & v jq jq --version & v yq yq --version & v zstd zstd --version & v chrome google-chrome --version & v chromedriver chromedriver --version & v firefox firefox --version & v psql psql --version & v mysql mysql --version & v sqlite sqlite3 --version & v ffmpeg ffmpeg -version & v mold mold --version & v ccache ccache --version & v gcc_mingw x86_64-w64-mingw32-gcc --version & v adb adb --version & v act act --version & wait
p toolcache "$(ls "${RUNNER_TOOL_CACHE:-/opt/hostedtoolcache}" 2>/dev/null | tr '\n' ' ')"
p toolcache_node "$(ls "${RUNNER_TOOL_CACHE:-/opt/hostedtoolcache}/node" 2>/dev/null | tr '\n' ' ')"; p toolcache_python "$(ls "${RUNNER_TOOL_CACHE:-/opt/hostedtoolcache}/Python" 2>/dev/null | tr '\n' ' ')"
if has docker; then a=$(now); timeout 60 docker pull -q postgres:17-alpine >/dev/null 2>&1 && p docker_pull_s "$(since "$a")" || p docker_pull_s failed; p docker_images "$(timeout 5 docker images -q 2>/dev/null | wc -l | tr -d ' ')"; fi
rm -rf "$T"; p looked "$(now)"
