"""Produce a job matrix exclusively from reviewed configurations."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
from decimal import Decimal
from collections import Counter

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


def reservation(profile, minutes):
    """Weighted minutes for minute plans, microdollars for credit plans."""
    allowance = profile.get("allowance", {})
    if "credit_usd" in allowance:
        rate = max(Decimal(r["usd_per_minute"]) for r in profile["rates"])
        return int((rate * minutes * 1_000_000).to_integral_value(rounding="ROUND_CEILING"))
    return minutes * allowance.get("units_per_minute", 0)


def prior_units(month, root=ROOT):
    used = Counter()
    for path in [*(root/"data/runs").glob("*.jsonl"), *(root/"data/experiments").glob("*.jsonl")]:
        for line in path.read_text().splitlines():
            row = json.loads(line)
            allowance = PROFILES.get(row["profile"], {}).get("allowance", {})
            if row["at"].startswith(month) or allowance.get("monthly") is False:
                used[row["provider"]] += row["reserved_units"]
    return used


def plan(providers, projects, free_only=(), spent=None, *, copies=None, timeout=TIMEOUT):
    profiles = select(providers, PROFILES)
    workloads = select(projects, WORKLOADS)
    # Reserve both jobs at the full timeout plus a minute per job for cleanup.
    # A provider's sizes draw from the same pool. Never silently omit a provider.
    reserved = Counter()
    for key in profiles:
        spec = PROFILES[key]
        vendor = spec["provider"]
        if vendor == "github":
            continue
        allowance = spec["allowance"]
        if vendor not in free_only:
            raise ValueError(f"{vendor} requires a verified free-only installation")
        limit = (allowance["credit_usd"] * 1_000_000 if "credit_usd" in allowance
                 else allowance["monthly_minutes"])
        reserved[vendor] += (reservation(spec, timeout + 1)
                             * (copies[key] if copies else len(SUITE["cache_states"])) * len(workloads))
        if (spent or {}).get(vendor, 0) + reserved[vendor] > limit:
            raise ValueError(f"Insufficient remaining allowance for {vendor}")
    return [dict(provider=p, label=PROFILES[p]["label"], project=w, timeout=timeout,
                 **{k: v for k, v in WORKLOADS[w].items()
                    if k in ("repository", "sha", "node", "pnpm", "rust")})
            for p in profiles for w in workloads]


if __name__ == "__main__":
    profiles = os.getenv("PROFILES") or "github"
    items = plan(profiles, os.getenv("WORKLOADS") or "all",
                 {p.strip() for p in os.getenv("FREE_ONLY_PROVIDERS", "").split(",")},
                 prior_units(datetime.now(timezone.utc).strftime("%Y-%m")))
    print("pairs=" + json.dumps(items, separators=(",", ":")))
