# How we measure CI

## A round

A round selects provider profiles and pinned workloads. One pair runs per
combination. Each job gets a fresh checkout. The cold job starts without our
project cache and saves it. The warm job uses a unique key containing the
run, attempt, profile and project. We require an exact hit, the marker written
after the cold tests passed and the same number of passing tests. A cache miss
cannot count as a warm build. Global mirrors, preinstalled tools and caches
outside the project can still be warm.

The workflow uses the same actions/cache interface everywhere. A provider may
serve that interface from its own infrastructure. The interface alone does
not identify the physical backend. We include transfers in total job time.
Vue reuses the package store. Rust reuses Cargo downloads and compiler output
when Cargo considers them valid. Source timestamps in a fresh checkout can
cause recompilation. A restored directory never guarantees a faster build.

## Timing and reliability

- Job time comes from the Actions API, from job start through completion.
  Step times have second-level precision. Queue time is the interval from job
  creation to start where available. Workflow dependencies and the barrier
  between cold and warm matrices can affect scheduling. We never attribute the
  entire workflow wait to one provider.
- Install, build and test use a monotonic clock. CPU seconds, page faults,
  block operations and peak RSS come from wait4. Peak RSS does not sum concurrent
  processes. Linux network counters cover the whole VM during each phase.
- A successful observation requires the pinned commit, lockfile, toolchain,
  successful commands and tests, an expected OS, architecture and CPU count,
  an API duration and a matching cache state. We publish missing or failed jobs
  separately from successful durations. A cancelled workflow may have no report.
- We group by profile, workload revision, workload version, methodology,
  advertised resources and cache condition. The median covers up to 20 recent
  comparable attempts, successful timings only. Report sample sizes alongside it.
  Reruns stay in the archive and replace the same job in the rolling summary.
  For a new observation, dispatch another round. Use a full rerun when repairing
  an entire round since partial reruns cannot reliably reproduce a paired cache.
- Bump the workload version when its commands, cache contents or toolchain
  change. Bump the suite version for incompatible changes to measurement.
  Never silently merge incompatible series.

## Price

Profiles include dated USD rates, their source and billing increment.
An unknown effective date uses the first confirmed observation. Add new rates
and retain old entries. Each row snapshots the rate used. Estimate each job
separately, rounding up to the next billing increment. The estimate excludes
subscriptions, storage, transfer costs and account credits. It is not an invoice.
GitHub's standard public Linux job costs $0. Do not apply a private 2-core rate
to that 4-core measurement. [GitHub specifications](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)
and [Blacksmith pricing](https://www.blacksmith.sh/pricing).

## Operating the public pilot

1. Dispatch CI provider benchmarks on main. The default profile is
   `github`. Choose one project or both. Inspect the first report before
   setting the repository variable `WEEKLY_ENABLED=true` for Tuesday at 06:17 UTC.
2. Keep the public benchmark organization separate from other installations.
   Only enable Blacksmith after verifying this organization has a free-only
   account, no paid fallback and no unrelated usage. Set `BLACKSMITH_FREE_ONLY=true`
   and select `github,blacksmith,blacksmith-2` via dispatch or the
   `BENCHMARK_PROVIDERS` repository variable.
3. For each Blacksmith project the planner reserves two 12-minute timeouts
   plus a minute per job, weighted at two units for the four-core profile and
   one for two cores. It skips Blacksmith when reservations would exceed its
   shared monthly allowance. This ledger cannot see cancelled rounds or external
   billing. The provider-side stop is essential.
4. Only the trusted GitHub report job writes to main. Provider jobs get read
   access and no publishing secrets. The collector accepts a fixed set of fields
   and never runs files from the benchmark artifacts. Publication uses a normal
   fast-forward push. If main advanced, the report artifact can be replayed
   after review with `python3 tools/archive.py --append round.jsonl`.
5. Do not publish a winner based on one pair. Reproduce anomalies in separate
   rounds, report failures and note any differences in resources and pricing.

## Reviewing a catalog update

The pilot uses standalone provider profiles so each checkout can reproduce a
round offline from its own configuration. Each observation records the SHA-256
of the reviewed SuperCI catalog alongside its own pricing assumptions. To
compare the current profiles with a dated SuperCI export, run

```sh
python3 tools/check_catalog.py providers/catalog/2026-12-15.json
```

The check uses the public variant of GitHub's Ubuntu label. It reports changes
in cores, architecture, memory, prices and Blacksmith's shared allowance.
Review changes before updating the profile history and the digest in
`suite.json`. This check never enables a new provider.
