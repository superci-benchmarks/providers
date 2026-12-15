"""Reproduce a pair on this machine. Never upload local observations."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile
import uuid

from plan import ROOT, WORKLOADS, SUITE


def run(key):
    work = WORKLOADS[key]
    pair = uuid.uuid4().hex
    env = dict(os.environ, CI="true", PUPPETEER_SKIP_DOWNLOAD="true")
    samples = {}
    with tempfile.TemporaryDirectory(prefix="superci-") as root:
        base = Path(root)
        for state in SUITE["cache_states"]:
            folder = base / state
            folder.mkdir()
            src = folder / "source"

            def git(*args):
                sp.run(["git", "-c", "advice.detachedHead=false", *args], cwd=folder, check=True)

            if state == "cold":
                git("init", "--quiet", "source")
                git("-C", "source", "fetch", "--quiet", "--depth=1", "--no-tags",
                    "https://github.com/" + work["repository"] + ".git", work["sha"])
                git("-C", "source", "checkout", "--quiet", "--detach", "FETCH_HEAD")
            else:
                git("clone", "--quiet", "--no-local", str(base / "cold/source"), str(src))
                shutil.copytree(base / "cold/payload", folder / "payload", symlinks=True)
                env["CACHE_HIT"] = "true"
            print(f"{key} · {state}", flush=True)
            sp.run([sys.executable, ROOT / "tools/measure.py", key, state, pair],
                   cwd=folder, env=env, check=True)
            samples[state] = json.loads((folder / "sample.json").read_text())
    if samples["cold"]["tests"] != samples["warm"]["tests"]:
        raise RuntimeError("Test count changed")
    result = dict(project=key, revision=work["sha"], execution="native", concurrency=1,
                  cache="local-copy", samples=samples)
    output = ROOT / ".local" / f"{key}-{pair}.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n")
    print(f"{samples['cold']['tests']} tests passed in both conditions. Saved {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", choices=WORKLOADS)
    run(parser.parse_args().project)
