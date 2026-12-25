#!/usr/bin/env bash
# bash torch2.sh ROUND: install, then the first import and the second one (pip writes .pyc files while installing, uv does not unless asked)
set -u; R=$1; mkdir -p /tmp/u && cd /tmp/u || exit 1
card=$(ip route show default | awk '{print $5; exit}'); rx() { cat "/sys/class/net/$card/statistics/rx_bytes"; }
now() { date +%s%3N; }
s=$(now); curl -LsSf https://astral.sh/uv/install.sh | sh >/dev/null 2>&1; export PATH=$HOME/.local/bin:$PATH; echo "UV,$R,getting uv takes $(( $(now) - s )) ms,$(uv --version)"
run() { local b s e c a1 a2; b=$(rx); s=$(now); timeout 240 bash -e -c "$2" >log 2>&1; c=$?; e=$(now)
  a1=$(now); v/bin/python -c "import torch, sentence_transformers; assert float((torch.ones(2, 2) @ torch.ones(2, 2)).sum()) == 8" >log2 2>&1; k=$?; a2=$(now)
  v/bin/python -c "import torch, sentence_transformers" >/dev/null 2>&1; a3=$(now)
  echo "TORCH,$R,$1,$((e - s)) ms,$((($(rx) - b) / 1000000)) MB,exit $c,check $k,first import $((a2 - a1)) ms,second $((a3 - a2)) ms,on disk $(du -sm v | cut -f1) MB"; [ "$c" = 0 ] || tail -5 log; rm -rf v; }
P='python3 -m venv v; v/bin/pip install -q --no-cache-dir'
usual="$P sentence-transformers"
picture="$P torch --index-url https://download.pytorch.org/whl/cpu; v/bin/pip install -q --no-cache-dir sentence-transformers"
uvusual='uv venv -q v; uv pip install -q --no-cache --python v sentence-transformers'
uvcpu='uv venv -q v; UV_TORCH_BACKEND=cpu uv pip install -q --no-cache --python v sentence-transformers'
uvpyc='uv venv -q v; UV_TORCH_BACKEND=cpu uv pip install -q --no-cache --compile-bytecode --python v sentence-transformers'
o="usual picture uvusual uvcpu uvpyc"; [ $((R % 2)) = 0 ] && o="uvpyc uvcpu uvusual picture usual"
for w in $o; do run "$w" "${!w}"; done
