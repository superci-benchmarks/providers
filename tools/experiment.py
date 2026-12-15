"""Plan bounded manual experiments and import validated measurements separately."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path

from collect import milliseconds, number, price, rate_at, receipt
from hardware import METRICS
from plan import PROFILES, ROOT, SUITE, plan, prior_units, reservation, select


def matrix(profiles, mode, enabled, spent):
    keys = select(profiles, PROFILES)
    if mode != "hardware":
        raise ValueError("Unknown experiment")
    pairs = plan(profiles, "vue", enabled, spent, copies=dict.fromkeys(keys, 1), timeout=3)
    return [dict(provider=p["provider"], label=p["label"], project="hardware", timeout=3) for p in pairs]


def hardware(pair, job, path, run):
    key = pair["provider"]
    spec = PROFILES[key]
    duration = milliseconds(job.get("started_at"), job.get("completed_at"))
    status = job.get("conclusion") or "missing"
    sample = None
    if status == "success":
        try:
            machine = receipt(path, hardware_only=True)
            metrics = json.loads(path.read_text())["metrics"]
            if (not machine or not duration or not isinstance(metrics, dict) or set(metrics) - METRICS
                    or not {"probe_ms", "sha256_single_mib_s", "sha256_all_mib_s"} <= metrics.keys()
                    or not all(number(v) for v in metrics.values())):
                raise ValueError("Invalid probe")
            if any(machine[k] != spec[k] for k in ("os", "cores", "arch")):
                status = "size-mismatch"
            sample = dict(machine=machine, metrics=metrics)
        except (ValueError, KeyError, TypeError, OSError):
            status = "invalid"
    rate = rate_at(spec, run["at"][:10])
    return dict(**run, experiment="hardware", version=1, profile=key, provider=spec["provider"],
                label=spec["label"], cores=spec["cores"], ram_gib=spec["ram_gib"],
                sample=sample, job_id=job.get("id"), status=status, duration_ms=duration,
                queue_ms=milliseconds(job.get("created_at"), job.get("started_at")),
                started_at=job.get("started_at"), catalog_sha256=SUITE["catalog_sha256"],
                reserved_units=reservation(spec, pair["timeout"] + 1),
                rate=rate, estimated_list_usd=price(rate, duration))


def report(pairs):
    run = dict(run_id=int(os.environ["GITHUB_RUN_ID"]), attempt=int(os.environ["GITHUB_RUN_ATTEMPT"]),
               harness=os.environ["GITHUB_SHA"], at=os.environ["ROUND_AT"])
    jobs = [job for page in json.loads(Path("jobs.json").read_text()) for job in page["jobs"]]
    rows = []
    for pair in pairs:
        key = pair["provider"]
        job = next((j for j in jobs if j["name"] == "hardware-" + key), {})
        path = Path("receipts") / f"sample-{run['attempt']}-{key}-hardware" / "sample.json"
        rows.append(hardware(pair, job, path, run))
    output = "".join(json.dumps(r, separators=(",", ":"), allow_nan=False)+"\n" for r in rows)
    Path("round.jsonl").write_text(output)
    folder = ROOT/"data/experiments"
    folder.mkdir(exist_ok=True)
    file = folder / f"{run['at'].replace(':','-')}-{run['run_id']}-{run['attempt']}.jsonl"
    with file.open("x") as stream:
        stream.write(output)
    for row in rows:
        print(row["profile"], row["status"])


if __name__ == "__main__":
    if "PAIRS" in os.environ:
        report(json.loads(os.environ["PAIRS"]))
    else:
        pairs = matrix(os.environ["PROFILES"], os.environ["MODE"],
                       os.environ.get("FREE_ONLY_PROVIDERS", "").split(","),
                       prior_units(datetime.now(timezone.utc).strftime("%Y-%m")))
        print("pairs="+json.dumps(pairs, separators=(",", ":")))
