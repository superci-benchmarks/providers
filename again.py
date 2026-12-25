"""again.py SUITE.json FOLDER   how often each test passed and failed, and what the collector logged"""
import collections
import json
import re
import sys

count, took = collections.Counter(), []
for line in open(sys.argv[1], encoding="utf-8", errors="replace"):
    try:
        e = json.loads(line)
    except ValueError:
        continue
    if e.get("Test") and e["Action"] in ("pass", "fail", "skip"):
        if "/" in e["Test"]:
            count[e["Action"], e["Test"].split("/", 1)[1]] += 1
        else:
            took.append((e["Action"], e.get("Elapsed")))
print("suites:", took)
for (what, name), n in sorted(count.items()):
    print(f"  {what} {n}  {name}")
lines = [x for x in open(sys.argv[2] + "/otel-collector.txt", encoding="utf-8", errors="replace").read().splitlines() if "No such container" not in x]
wrong = [x for x in lines if re.search(r"\t(warn|error)\t|fail|retry|drop|refused", x, re.I)]
print(f"\nThe collector's log: {len(lines)} lines, {len(wrong)} of them a warning, an error or about something that failed")
print("\n".join("  " + x[:400] for x in wrong[:60]))
print("\nIts first and last lines")
print("\n".join("  " + x[:230] for x in lines[:14] + ["..."] + lines[-14:]))
