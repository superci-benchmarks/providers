"""times.py SUITE.json FOLDER   prints where a suite's time went: per test, starting Tempo, waiting for it, the test, stopping it"""
import datetime as dt
import json
import os
import re
import sys

SUITE = "TestTracingSuite"


def at(text):
    text = re.sub(r"(\.\d{6})\d+", r"\1", text.replace("Z", "+00:00"))
    return dt.datetime.fromisoformat(text).timestamp()


tests, order, suite = {}, [], {"out": []}
for line in open(sys.argv[1], encoding="utf-8", errors="replace"):
    try:
        e = json.loads(line)
    except ValueError:
        continue
    name = e.get("Test", "")
    if not name.startswith(SUITE):
        continue
    if name == SUITE:
        t = suite
    else:
        name = name.split("/", 1)[1]
        if name not in tests:
            tests[name] = {"out": []}
            order.append(name)
        t = tests[name]
    if e["Action"] == "run":
        t["run"] = at(e["Time"])
    elif e["Action"] == "output":
        t["out"].append((at(e["Time"]), e["Output"].rstrip("\n")))
    elif e["Action"] in ("pass", "fail", "skip"):
        # Go reports the parts of a suite when the suite is over, each with its own seconds
        t.update(end=t["run"] + e.get("Elapsed", 0), result=e["Action"], took=e.get("Elapsed"))


def first(lines, pattern, after):
    return next(((when, text) for when, text in lines if when >= after and re.search(pattern, text)), None)


good = sum(tests[n].get("result") == "pass" for n in order)
print(f"{SUITE}: {suite.get('result')}, {suite.get('took')} s, {good} of {len(order)} tests passed\n")
print(f"{'test':<56}{'result':>7}{'all':>7}{'start':>7}{'ready':>7}{'tries':>6}{'test':>7}{'stop':>7}{'rest':>6}")
sums = [0.0] * 6
for n in order:
    t = tests[n]
    row, ready, tries, stopping, stopped = t["out"], None, "", None, None
    started = first(row, "Container started", t["run"])
    if started:
        ready = first(row, r"^\**\+\s*$", started[0])
    if ready:
        tries = ready[1].count("*") or 1
        stopping = first(row, "Stopping container", ready[0])
    if stopping:
        stopped = first(row, "Container stopped", stopping[0])
    if not stopped:
        print(f"{n:<56}{t.get('result', '?'):>7}{t.get('took') or 0:>7.1f}  (not read)")
        continue
    marks = [t["run"], started[0], ready[0], stopping[0], stopped[0], t["end"]]
    parts = [b - a for a, b in zip(marks, marks[1:])]
    for i, v in enumerate([marks[-1] - marks[0]] + parts):
        sums[i] += v
    print(f"{n:<56}{t['result']:>7}{marks[-1] - marks[0]:>7.1f}{parts[0]:>7.1f}{parts[1]:>7.1f}{tries:>6}{parts[2]:>7.1f}{parts[3]:>7.1f}{parts[4]:>6.1f}")
print(f"{'all':<63}{sums[0]:>7.1f}{sums[1]:>7.1f}{sums[2]:>7.1f}{'':>6}{sums[3]:>7.1f}{sums[4]:>7.1f}{sums[5]:>6.1f}")
if order and "run" in suite and "end" in suite:
    print(f"before the first test {tests[order[0]]['run'] - suite['run']:.1f} s, after the last {suite['end'] - tests[order[-1]]['end']:.1f} s")

seen = sys.argv[2]


def read(name):
    path = os.path.join(seen, name)
    return open(path, encoding="utf-8", errors="replace").read().splitlines() if os.path.exists(path) else []


print("\nTempo's container: started, told to stop, ended")
rows, start, told = [], None, None
for line in read("events.txt"):
    f = line.split()
    if len(f) < 3 or f[1] != "tempo":
        continue
    when = int(f[0]) / 1e9
    if f[2] == "start":
        start, told = when, []
    elif f[2] == "kill" and start:
        told.append((when, f[3]))
    elif f[2] == "die" and start:
        rows.append((start, told, when, f[-1]))
        signals = ", ".join(f"signal {s} after {w - start:.1f} s" for w, s in told)
        print(f"  {signals}, ended after {when - start:.1f} s with code {f[-1]}")



def told(name, since, until, start):
    for line in read(name):
        head, _, rest = line.partition(" ")
        try:
            when = at(head)
        except ValueError:
            continue
        if since <= when <= until:
            yield f"  {when - start:6.2f}  {rest[:260]}"


for i in (1, 7):
    if len(rows) > i:
        start, signals, end, _ = rows[i]
        print(f"\nTempo's log in test {i + 1}, seconds since its start: the first second, then from the stop on")
        print("\n".join(list(told("tempo.txt", start - 0.2, start + 1, start))[:40]))
        print("  ...")
        print("\n".join(list(told("tempo.txt", (signals[0][0] if signals else end) - 0.2, end + 0.3, start))[:60]))

lines = read("otel-collector.txt")
wrong = [x for x in lines if re.search(r"\t(warn|error)\t|[Ff]ailed|[Rr]etry|dropp", x)]
print(f"\nThe collector's log: {len(lines)} lines, {len(wrong)} of them about something that failed")
print("\n".join("  " + x[:330] for x in wrong[:40]))
