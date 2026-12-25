#!/usr/bin/env bash
# The writer's three questions for idea 21, on GitHub's free machine
set -u; cd /tmp || exit 1
C=https://download.pytorch.org/whl/cpu; t='import torch, torchvision; print(torch.__version__, torchvision.__version__, torchvision.ops.nms(torch.tensor([[0.,0.,1.,1.]]), torch.tensor([1.]), 0.5))'
echo "== 1a torchvision from PyPI next to torch's CPU build"; python3 -m venv a; a/bin/pip install -q torch --index-url $C; a/bin/pip install -q torchvision; a/bin/python -c "$t" 2>&1 | tail -3
echo "== 1b both from one index"; python3 -m venv b; b/bin/pip install -q torch torchvision --index-url $C; b/bin/python -c "$t" 2>&1 | tail -3
echo "== 1c uv, one variable"; b/bin/pip install -q uv; export PATH=$PWD/b/bin:$PATH; uv --version; uv venv -q c; UV_TORCH_BACKEND=cpu uv pip install -q --python c torchvision; c/bin/python -c "$t" 2>&1 | tail -3
echo "== 2 uv.lock: export, leave NVIDIA out, install"; mkdir -p p; cd p
printf '[project]\nname = "x"\nversion = "0"\nrequires-python = ">=3.12"\ndependencies = ["sentence-transformers", "torch"]\n' > pyproject.toml; uv lock -q; uv venv -q
time (uv export --frozen --no-hashes --no-emit-project 2>/dev/null | grep -vE '^(nvidia|cuda|triton)' | UV_TORCH_BACKEND=cpu uv pip install -q -r -)
uv run --no-sync python -c 'import torch; print(torch.__version__)'; echo "nvidia packages: $(uv pip list 2>/dev/null | grep -ic nvidia)"; cd ..
echo "== 3 the image without and with compiled files"
for e in "" " UV_COMPILE_BYTECODE=1"; do
  printf "FROM python:3.13-slim\nCOPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv\nENV UV_TORCH_BACKEND=cpu$e\nRUN uv pip install --system --no-cache -q sentence-transformers\n" > f
  s=$(date +%s%3N); docker build -q --no-cache -t i -f f . >/dev/null; echo "IMAGE compiled='${e# }' build $(( $(date +%s%3N) - s )) ms, $(docker save i | gzip -1 | wc -c) bytes packed"
  for n in 1 2 3; do s=$(date +%s%3N); docker run --rm i python -c 'import torch, sentence_transformers'; echo "CONTAINER compiled='${e# }' import $(( $(date +%s%3N) - s )) ms, exit $?"; done; done
