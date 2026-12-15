"""Append an attempt once and regenerate all public views from the ledger."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
from statistics import median

from collect import timestamp
from plan import PROFILES, ROOT

BEGIN = "<!-- results:start -->"
END = "<!-- results:end -->"


def load(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def append(root, source):
    batch = load(source)
    if not batch:
        raise ValueError("Empty round")
    first = batch[0]
    key = first["run_id"], first["attempt"]
    names = set()
    for row in batch:
        if (row["run_id"], row["attempt"]) != key or row["at"] != first["at"]:
            raise ValueError("Mixed attempts")
        name = row["profile"], row["project"], row["state"]
        if name in names:
            raise ValueError("Duplicate sample")
        names.add(name)
    stamp = timestamp(first["at"]).strftime("%Y-%m-%dT%H-%M-%SZ")
    folder = root / "data/runs"
    folder.mkdir(exist_ok=True, parents=True)
    target = folder / f"{stamp}.jsonl"
    if target.exists() and load(target) != batch:
        previous = load(target)[0]
        if (previous["run_id"], previous["attempt"]) == key:
            raise ValueError("Cannot replace an archived attempt")
        target = folder / f"{stamp}-{key[0]}-{key[1]}.jsonl"
    if target.exists():
        if load(target) != batch:
            raise ValueError("Cannot replace an archived attempt")
    else:
        with target.open("x") as f:
            f.write(source.read_text())
    return target


def grouped(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["profile"], row["project"], row["state"]].append(row)
    for _, series in sorted(groups.items()):
        r = series[-1]
        # Never combine results across changes to the experiment or offering.
        fields = ("profile", "provider", "label", "cores", "ram_gib", "project",
                  "revision", "workload_version", "methodology", "state")
        identity = {k: r[k] for k in fields}
        current = [s for s in series if all(s[k] == v for k, v in identity.items())][-20:]
        good = [s for s in current if s["status"] == "success"]
        durations = [s["duration_ms"] for s in good]
        yield dict(identity, at=r["at"], status=r["status"], url=r["job_url"],
                   successful=len(good), attempts=len(current),
                   median_ms=median(durations) if durations else None,
                   latest_ms=r["duration_ms"] if r["status"] == "success" else None,
                   latest_list_usd=r["estimated_list_usd"] if r["status"] == "success" else None)


def seconds(value):
    return "—" if value is None else f"{value / 1000:g}s"


def table(summary):
    if not summary["series"]:
        return "**Awaiting the first public round.** Local checks are kept out of this table."
    date = timestamp(summary["at"]).strftime("%Y-%m-%d %H:%M UTC")
    count = summary["rounds"]
    rounds = "1 round" if count == 1 else f"{count:,} rounds"
    lines = [f"[Latest round · {date}]({summary['url']}) · "
             f"{rounds} · {summary['observations']:,} observations",
             "", "| Project | Provider | Cache | Latest job | Median | Est. cost | Passed |",
             "| --- | --- | --- | ---: | ---: | ---: | ---: |"]
    # Show matching cache states and machine sizes together as providers join.
    order = lambda s: (s["project"], s["state"], -s["cores"], s["profile"])
    for s in sorted(summary["series"], key=order):
        project = "Vue" if s["project"] == "vue" else s["project"]
        provider = PROFILES.get(s["profile"], {}).get("name", s["profile"])
        latest = seconds(s["latest_ms"]) if s["latest_ms"] is not None else s["status"]
        if s["url"]:
            latest = f"[{latest}]({s['url']})"
        usd = s["latest_list_usd"]
        cost = "—" if usd is None else "$" + f"{float(usd):.6f}".rstrip("0").rstrip(".")
        lines.append(f"| {project} | {provider} · {s['cores']} vCPU | {s['state'].title()} | "
                     f"{latest} | {seconds(s['median_ms'])} | {cost} | "
                     f"{s['successful']}/{s['attempts']} |")
    return "\n".join(lines)


def rebuild(root):
    files = sorted((root / "data/runs").glob("*.jsonl"))
    rows = [r for f in files for r in load(f)]
    rows.sort(key=lambda r: (r["at"], r["run_id"], r["attempt"]))
    # Retain reruns in the ledger but count only the latest attempt for each job.
    unique = {}
    for r in rows:
        unique[r["run_id"], r["profile"], r["project"], r["state"]] = r
    results = sorted(unique.values(), key=lambda r: (r["at"], r["run_id"], r["attempt"]))
    summary = dict(schema=1, at=None, url=None, observations=len(results),
                   rounds=len({r["run_id"] for r in results}), series=list(grouped(results)))
    if results:
        last = results[-1]
        summary.update(at=last["at"], url="https://github.com/superci-benchmarks/providers/"
                       f"actions/runs/{last['run_id']}/attempts/{last['attempt']}")
    dest = root / "data"
    (dest / "history").mkdir(parents=True, exist_ok=True)
    (dest / "latest.json").write_text(json.dumps(summary, indent=2) + "\n")
    history = defaultdict(list)
    for r in results:
        history[r["profile"]].append({k: r[k] for k in
            ("at", "run_id", "attempt", "project", "revision", "workload_version", "methodology",
             "label", "state", "status", "queue_ms", "duration_ms", "estimated_list_usd", "job_url")})
    for profile, items in history.items():
        (dest / "history" / (profile + ".json")).write_text(json.dumps(items, indent=2) + "\n")
    readme = root / "README.md"
    before, body = readme.read_text().split(BEGIN)
    _, after = body.split(END)
    readme.write_text(before + BEGIN + "\n" + table(summary) + "\n" + END + after)
    return summary


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--append", type=Path)
    args = cli.parse_args()
    if args.append:
        print(append(ROOT, args.append))
    print(table(rebuild(ROOT)))
