"""Check reviewed pilot profiles against an offline SuperCI provider export."""
import argparse
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import sys

from plan import PROFILES, SUITE
from collect import rate_at


def differences(catalog, observed):
    if catalog["schema"] != 1:
        raise ValueError("Unexpected catalog schema")
    for profile, spec in PROFILES.items():
        provider = catalog["providers"][spec["provider"]]
        matches = [p for p in provider["profiles"] if p["label"] == spec["label"]
                   and p["scope"] in ("public", "any")]
        if profile in SUITE.get("benchmark_only", ()):
            if matches:
                yield f"{profile}: now available in the router, review before removing benchmark_only"
            if any(spec["allowance"].get(k) != v for k, v in provider["allowance"].items()):
                yield f"{profile}: allowance changed"
            continue
        if len(matches) != 1:
            yield f"{profile}: expected one public profile for {spec['label']}"
            continue
        actual = matches[0]
        expected = dict(cores=spec["cores"], ram_gib=spec["ram_gib"],
                        arch={"x86_64": "x64", "aarch64": "arm64"}[spec["arch"]],
                        os=spec["os"].split("-")[0].replace("ubuntu", "linux"))
        for key, value in expected.items():
            if actual[key] != value:
                yield f"{profile}: {key} {value} differs from router {actual[key]}"
        rate = rate_at(spec, observed)
        if rate is None or Decimal(rate["usd_per_minute"]) != Decimal(actual["usd_per_minute"]):
            yield f"{profile}: check the price history for {observed}"
        if "allowance" in spec:
            free = spec["allowance"]
            if free["units_per_minute"] != actual["units_per_minute"]:
                yield f"{profile}: free minute weight changed"
            for key, value in provider["allowance"].items():
                if free.get(key) != value:
                    yield f"{profile}: {key} changed"


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("snapshot", type=Path, help="SuperCI providers/YYYY-MM-DD.json")
    args = cli.parse_args()
    raw = args.snapshot.read_bytes()
    diff = list(differences(json.loads(raw), args.snapshot.stem))
    if hashlib.sha256(raw).hexdigest() != SUITE["catalog_sha256"]:
        diff.append("Snapshot digest differs from suite.json. Review the export before repinning.")
    if diff:
        sys.exit("\n".join(diff))
    extra = SUITE.get("benchmark_only", [])
    print(f"{len(PROFILES) - len(extra)} profiles match the reviewed {args.snapshot.stem} "
          f"SuperCI catalog. Benchmark-only profiles: {', '.join(extra)}")
