"""Hands the build's output on line by line and stops the build when the first step inside the container starts."""

import subprocess
import sys

stopped = False
for raw in sys.stdin.buffer:
    if not stopped:
        sys.stdout.buffer.write(raw)
        sys.stdout.buffer.flush()
        if raw.startswith(b"::group::Clock drift check"):
            box = subprocess.run(["docker", "ps", "-q", "--filter", "ancestor=rust-ci"],
                                 capture_output=True, text=True).stdout.split()
            subprocess.run(["docker", "kill", box[0]])
            stopped = True
sys.exit(0 if stopped else "the container never started")
