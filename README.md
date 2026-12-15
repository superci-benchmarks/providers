![SuperCI Benchmarks — Which CI provider builds fastest?](assets/benchmarks.jpg)

# CI Provider Benchmarks

How long does a CI job take from start to finish? We build and test Vue and ripgrep
on fresh machines, once with an empty project cache and once with a verified
cache hit. Click a time in the latest job column to inspect the run.

[Methodology](methodology/README.md) · [Raw observations](data/runs) · [Latest JSON](data/latest.json) · [Workflow runs](https://github.com/superci-benchmarks/providers/actions/workflows/round.yml)

## Results

<!-- results:start -->
[Latest round · 2026-12-15 17:32 UTC](https://github.com/superci-benchmarks/providers/actions/runs/49603541394/attempts/1) · 1 round · 4 observations

| Project | Provider | Cache | Latest job | Median | Est. cost | Passed |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| ripgrep | GitHub · 4 vCPU | Cold | [67s](https://github.com/superci-benchmarks/providers/actions/runs/49603541394/job/152753234380) | 67s | $0 | 1/1 |
| ripgrep | GitHub · 4 vCPU | Warm | [50s](https://github.com/superci-benchmarks/providers/actions/runs/49603541394/job/152754317096) | 50s | $0 | 1/1 |
| Vue | GitHub · 4 vCPU | Cold | [80s](https://github.com/superci-benchmarks/providers/actions/runs/49603541394/job/152753234345) | 80s | $0 | 1/1 |
| Vue | GitHub · 4 vCPU | Warm | [74s](https://github.com/superci-benchmarks/providers/actions/runs/49603541394/job/152754317184) | 74s | $0 | 1/1 |
<!-- results:end -->

Job time includes checkout, setup, cache transfers, installation, build, tests
and cleanup. Queue time is recorded separately. Estimated cost uses the latest
job's list price before credits. GitHub's standard public Ubuntu jobs are free.

The median uses successful jobs from the last 20 comparable attempts. CPU
models can vary even at the same size. Treat a single pair as a baseline.

## What runs

| Project | Build and test | Restored on the second machine |
| --- | --- | --- |
| [Vue](workloads/vue/workload.json) | Build all packages and run the unit projects with Vitest | pnpm store |
| [ripgrep](workloads/ripgrep/workload.json) | Build in release mode and run the Rust workspace tests | Cargo registry and target directory |

Maintainers [start each round manually](https://github.com/superci-benchmarks/providers/actions/workflows/round.yml).
The [profiles](providers) cover GitHub, Blacksmith, Groundbox and Avrea at
4 vCPU and 16 GiB. Blacksmith also has a 2 vCPU profile with 8 GiB. Celesto
Standard has 2 vCPU and 4 GiB. Only measured configurations appear above.
Compare like sizes and cache states. A public GitHub job has different
resources and billing from a standard private job.

## Reproduce a workload

Use Python 3.10+, Git and the exact tool versions in the linked workload.
Run in a disposable environment. These commands build third-party code.

```sh
# Node 24.21.0 and pnpm 12.16.1
python3 tools/local.py vue

# Rust 1.98.0
python3 tools/local.py ripgrep
```

Local checks run natively on macOS or Linux with a fresh checkout for each job.
They copy the cache locally and write results under `.local/`. Nothing gets
submitted. This is a useful check of the workload and machine, without hosted
queue or network cache timings.

## Work with the data

Each [JSONL file](data/runs) contains one round. Each line is a
[measurement](schemas/observation.json), including failed attempts.
The workload revision, environment, pricing assumption and Actions job travel
with the measurement. Read [how we compare them](methodology/README.md).

```sh
python3 -m unittest discover -s tests -v
python3 tools/archive.py
```

To propose a provider, include its public pricing page, Linux label, CPU count,
memory, cache behavior and a way to cap spend. The maintainers review the
configuration before any jobs run.

Maintained by [SuperCI](https://superci.dev), an open-source CI router.
SuperCI benefits from this research. The workflow, samples and aggregation are
public so you can check our findings and report discrepancies in an issue.

[MIT](LICENSE) for code · [CC0](data/README.md) for measurements
