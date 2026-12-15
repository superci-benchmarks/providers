"""Join read-only benchmark receipts to the Actions attempt, including missing jobs."""
from datetime import datetime, timezone
from decimal import Decimal
import json
import math
import os
from pathlib import Path

from plan import PROFILES, SUITE, WORKLOADS, reservation
from measure import PHASES, PREVIOUS_LOCK, RESTORES
from telemetry import COUNTERS

NUMBERS = {"user_s", "sys_s", "rss_kib", "blocks_in", "blocks_out", "major_faults",
           "minor_faults", "ms", "rx_bytes", "tx_bytes", "exit"}


def number(n):
    return type(n) in (float, int) and 0 <= n < 2**53


def receipt(path, hardware_only=False):
    if not path.exists():
        return None
    if path.is_symlink() or path.stat().st_size > 16384:
        raise ValueError("Unexpected receipt")
    raw = json.loads(path.read_text())
    m = raw["machine"]
    hardware = {k: m[k] for k in ("arch", "kernel", "image", "cpu", "os")}
    if any(type(s) is not str or len(s) > 160 or not s.isprintable() for s in hardware.values()):
        raise ValueError("Invalid machine description")
    hardware.update({k: m[k] for k in ("ram_mib", "free_mib", "cores")})
    if not all(number(hardware[k]) for k in ("ram_mib", "free_mib", "cores")):
        raise ValueError("Invalid machine counters")
    if hardware_only:
        return hardware
    if any(type(raw[k]) is not int or not number(raw[k]) for k in ("tests", "cache_kib")):
        raise ValueError("Invalid counters")
    if type(raw["restored"]) is not bool:
        raise ValueError("Invalid cache status")
    phases = {}
    for key in PHASES:
        if key in raw["phases"]:
            p = raw["phases"][key]
            counters = p.pop("resources", {})
            if not isinstance(counters, dict) or set(counters) - COUNTERS or not all(
                    type(v) is int and number(v) for v in counters.values()):
                raise ValueError("Invalid resource counters")
            if set(p) != NUMBERS or not all(number(v) or (k == "exit" and type(v) is int)
                                            for k, v in p.items()):
                raise ValueError("Invalid phase counters")
            if counters:
                p["resources"] = counters
            phases[key] = p
    if raw.get("lock") is not None and raw["lock"] not in [PREVIOUS_LOCK, *(w["lock_sha256"] for w in WORKLOADS.values())]:
        raise ValueError("Unrecognized lockfile")
    return dict(machine=hardware, phases=phases, lock=raw.get("lock"), tests=raw["tests"],
                cache_kib=raw["cache_kib"], restored=raw["restored"])


def timestamp(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)


def milliseconds(start, end):
    if start and end:
        delta = (timestamp(end) - timestamp(start)).total_seconds()
        if delta >= 0:
            return round(delta * 1000)


def rate_at(profile, date):
    choices = [r for r in profile["rates"] if r["observed_on"] <= date and
               (r["effective_from"] or r["observed_on"]) <= date]
    return max(choices, key=lambda r: (r["effective_from"] or r["observed_on"], r["observed_on"]),
               default=None)


def price(rate, duration_ms):
    if rate is None or duration_ms is None:
        return None
    seconds = rate["billing_increment_s"]
    units = math.ceil(duration_ms / (1000 * seconds))
    return str(Decimal(rate["usd_per_minute"]) * units * seconds / 60)


def outcome(job, sample, spec, work, state):
    if not job:
        return "missing"
    if job.get("conclusion") != "success":
        return job.get("conclusion") or "incomplete"
    if not sample or sample.get("lock") != (PREVIOUS_LOCK if state == "prefix" else work["lock_sha256"]) or sample["tests"] == 0:
        return "invalid"
    if sample["restored"] != (state in RESTORES):
        return "unverified-cache"
    if any(sample["phases"].get(s, {}).get("exit") != 0 for s in PHASES):
        return "invalid"
    if any(sample["machine"][k] != spec[k] for k in ("cores", "arch", "os")):
        return "size-mismatch"
    return "success"


def collect(pairs, jobs, run, folder):
    indexed = {}
    for j in jobs:
        # A reusable workflow prefixes the job name with the calling matrix job.
        name = j["name"].rsplit(" / ", 1)[-1]
        if name.startswith("bench-"):
            if name in indexed:
                raise ValueError("Ambiguous job " + name)
            indexed[name] = j
    rows = []
    for pair in pairs:
        key, project = pair["provider"], pair["project"]
        spec, work = PROFILES[key], WORKLOADS[project]
        for state in pair.get("states", SUITE["cache_states"]):
            name = f"bench-{key}-{project}-{state}"
            job = indexed.get(name, {})
            sample_path = folder / f"sample-{run['attempt']}-{key}-{project}-{state}" / "sample.json"
            try:
                sample = receipt(sample_path)
                status = outcome(job, sample, spec, work, state)
            except (ValueError, KeyError, TypeError, OSError):
                sample, status = None, "invalid"
            if state in RESTORES and status == "success":
                cold = rows[0] if "states" in pair else rows[-1]
                if cold["status"] != "success" or cold["sample"]["tests"] != sample["tests"]:
                    status = "unpaired"
            started, ended = job.get("started_at"), job.get("completed_at")
            elapsed = milliseconds(started, ended)
            if elapsed is None and status == "success":
                status = "invalid"
            steps = {s["name"]: milliseconds(s.get("started_at"), s.get("completed_at"))
                     for s in job.get("steps", []) if s["name"] in
                     ("Source", "Toolchain", "Restore", "Save", "Workload", "Node", "Pack", "Upload", "Download", "Extract")
                     and s.get("conclusion") != "skipped"}
            rate = rate_at(spec, (started or run["at"])[:10])
            rows.append(dict(
                **run, schema=1, catalog_sha256=SUITE["catalog_sha256"], methodology=SUITE["version"], provider=spec["provider"],
                profile=key, label=spec["label"], cores=spec["cores"], ram_gib=spec["ram_gib"],
                project=project, revision=work["sha"], workload_version=work["version"],
                state=state, cache_action="actions/cache", status=status,
                job_id=job.get("id"), job_url=job.get("html_url"), started_at=started,
                queue_ms=milliseconds(job.get("created_at"), started), duration_ms=elapsed,
                steps_ms=steps, rate=rate, estimated_list_usd=price(rate, elapsed),
                reserved_units=reservation(spec, pair["timeout"] + 1),
                sample=sample))
    return rows


if __name__ == "__main__":
    run = dict(run_id=int(os.environ["GITHUB_RUN_ID"]), attempt=int(os.environ["GITHUB_RUN_ATTEMPT"]),
               harness=os.environ["GITHUB_SHA"], at=os.environ["ROUND_AT"])
    pages = json.loads(Path("jobs.json").read_text())
    rows = collect(json.loads(os.environ["PAIRS"]), [j for pg in pages for j in pg["jobs"]],
                   run, Path("receipts"))
    Path("round.jsonl").write_text("".join(json.dumps(r, separators=(",", ":"), allow_nan=False)
                                           + "\n" for r in rows))
    for row in rows:
        print(row["profile"], row["project"], row["state"], row["status"])
