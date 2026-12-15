"""Produce a job matrix exclusively from reviewed configurations."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
SUITE = json.loads((ROOT / "suite.json").read_text())
PROFILES = {p: json.loads((ROOT / "providers" / (p + ".json")).read_text())
            for p in SUITE["providers"]}
WORKLOADS = {p: json.loads((ROOT / "workloads" / p / "workload.json").read_text())
             for p in SUITE["workloads"]}
TIMEOUT = 12


def select(value, allowed):
    if value == "all":
        return list(allowed)
    items = list(dict.fromkeys(x.strip() for x in value.split(",")))
    if not items or not set(items) <= set(allowed):
        raise ValueError(f"Unknown selection {value!r}. Choose from {list(allowed)}")
    return items


def reserved_units(profiles, jobs):
    # Every selected project makes two jobs. Round up an extra minute for cleanup.
    return sum((TIMEOUT + 1) * len(SUITE["cache_states"]) * jobs *
               PROFILES[k].get("allowance", {}).get("units_per_minute", 0) for k in profiles)


def prior_units(month):
    used = 0
    for path in (ROOT / "data/runs").glob(month + "-*.jsonl"):
        for line in path.read_text().splitlines():
            row = json.loads(line)
            if row["provider"] == "blacksmith":
                # Charge the full reservation even for failed or missing jobs.
                used += row["reserved_units"]
    return used


def plan(providers, projects, free_only=False, spent=0):
    profiles = select(providers, PROFILES)
    workloads = select(projects, WORKLOADS)
    reserve = reserved_units(profiles, len(workloads))
    if reserve and not free_only:
        raise ValueError("Blacksmith requires a verified free-only installation")
    if reserve and spent + reserve > PROFILES["blacksmith"]["allowance"]["monthly_minutes"]:
        profiles = [k for k in profiles if PROFILES[k]["provider"] != "blacksmith"]
        print("Skipping Blacksmith to preserve the monthly allowance", file=sys.stderr)
        if not profiles:
            raise ValueError("No profiles fit this month's remaining budget")
    return [dict(provider=p, label=PROFILES[p]["label"], project=w, timeout=TIMEOUT,
                 **{k: v for k, v in WORKLOADS[w].items()
                    if k in ("repository", "sha", "node", "pnpm", "rust")})
            for p in profiles for w in workloads]


if __name__ == "__main__":
    profiles = os.getenv("PROFILES") or "github"
    items = plan(profiles, os.getenv("WORKLOADS") or "all",
                 os.getenv("BLACKSMITH_FREE_ONLY") == "true",
                 prior_units(datetime.now(timezone.utc).strftime("%Y-%m")))
    print("pairs=" + json.dumps(items, separators=(",", ":")))
