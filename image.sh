#!/usr/bin/env bash
# bash image.sh ROUND: the same install in a Docker image, built from nothing each time
set -u; R=$1; mkdir -p /tmp/i && cd /tmp/i || exit 1; now() { date +%s%3N; }
docker pull -q python:3.13-slim >/dev/null; docker pull -q ghcr.io/astral-sh/uv:python3.13-trixie-slim >/dev/null 2>&1 || true
printf 'FROM python:3.13-slim\nRUN pip install -q --no-cache-dir sentence-transformers\n' > usual
printf 'FROM python:3.13-slim\nRUN pip install -q --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu\nRUN pip install -q --no-cache-dir sentence-transformers\n' > picture
printf 'FROM python:3.13-slim\nCOPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv\nENV UV_TORCH_BACKEND=cpu\nRUN uv pip install --system --no-cache -q sentence-transformers\n' > uvcpu
o="usual picture uvcpu"; [ $((R % 2)) = 0 ] && o="uvcpu picture usual"
for w in $o; do s=$(now); docker build -q --no-cache -t "t:$w" -f $w . >log 2>&1; c=$?; e=$(now)
  docker run --rm "t:$w" python -c "import torch, sentence_transformers; print(torch.__version__)" >log2 2>&1; k=$?
  docker save "t:$w" | gzip -1 | wc -c > z; echo "IMAGE,$R,$w,$((e - s)) ms,exit $c,runs $k $(tail -1 log2),$(( $(docker image inspect -f '{{.Size}}' "t:$w") / 1000000 )) MB on disk,$(( $(cat z) / 1000000 )) MB packed"; [ $c = 0 ] || tail -5 log; done
