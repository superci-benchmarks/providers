![SuperCI Benchmarks — Which CI provider builds fastest?](assets/benchmarks.jpg)

# CI Provider Benchmarks

How long does a CI job take from start to finish? We build and test Vue and ripgrep
on fresh machines, once with an empty project cache and once with a verified
cache hit. Click a time in the latest job column to inspect the run.

[Methodology](methodology/README.md) · [Raw observations](data/runs) · [Latest JSON](data/latest.json) · [Workflow runs](https://github.com/superci-benchmarks/providers/actions/workflows/round.yml)

## Results

<!-- results:start -->
[Latest round · 2026-12-15 19:22 UTC](https://github.com/superci-benchmarks/providers/actions/runs/49626335415/attempts/1) · 3 rounds · 28 observations

| Project | Provider | Cache | Latest job | Median | Est. cost | Passed |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| ripgrep | Blacksmith · 4 vCPU | Cold | [58s](https://github.com/superci-benchmarks/providers/actions/runs/49624935873/job/152830124340) | 58s | $0.008 | 1/1 |
| ripgrep | GitHub · 4 vCPU | Cold | [70s](https://github.com/superci-benchmarks/providers/actions/runs/49624935873/job/152830124306) | 68.5s | $0 | 2/2 |
| ripgrep | Groundbox · 4 vCPU | Cold | [58s](https://github.com/superci-benchmarks/providers/actions/runs/49624935873/job/152830124545) | 58s | $0.006767 | 1/1 |
| ripgrep | Blacksmith · 2 vCPU | Cold | [126s](https://github.com/superci-benchmarks/providers/actions/runs/49626335415/job/152835187042) | 126s | $0.012 | 1/1 |
| ripgrep | Celesto · 2 vCPU | Cold | [92s](https://github.com/superci-benchmarks/providers/actions/runs/49626335415/job/152835187608) | 92s | $0.001022 | 1/1 |
| ripgrep | Groundbox · 2 vCPU | Cold | [93s](https://github.com/superci-benchmarks/providers/actions/runs/49626335415/job/152835186355) | 93s | $0.005425 | 1/1 |
| ripgrep | Blacksmith · 4 vCPU | Warm | [32s](https://github.com/superci-benchmarks/providers/actions/runs/49624935873/job/152833487933) | 32s | $0.008 | 1/1 |
| ripgrep | GitHub · 4 vCPU | Warm | [43s](https://github.com/superci-benchmarks/providers/actions/runs/49624935873/job/152833487682) | 46.5s | $0 | 2/2 |
| ripgrep | Groundbox · 4 vCPU | Warm | [29s](https://github.com/superci-benchmarks/providers/actions/runs/49624935873/job/152833487605) | 29s | $0.003383 | 1/1 |
| ripgrep | Blacksmith · 2 vCPU | Warm | [72s](https://github.com/superci-benchmarks/providers/actions/runs/49626335415/job/152837406522) | 72s | $0.008 | 1/1 |
| ripgrep | Celesto · 2 vCPU | Warm | [42s](https://github.com/superci-benchmarks/providers/actions/runs/49626335415/job/152837406852) | 42s | $0.000467 | 1/1 |
| ripgrep | Groundbox · 2 vCPU | Warm | [66s](https://github.com/superci-benchmarks/providers/actions/runs/49626335415/job/152837406818) | 66s | $0.00385 | 1/1 |
| Vue | Blacksmith · 4 vCPU | Cold | [77s](https://github.com/superci-benchmarks/providers/actions/runs/49624935873/job/152830124283) | 77s | $0.016 | 1/1 |
| Vue | GitHub · 4 vCPU | Cold | [70s](https://github.com/superci-benchmarks/providers/actions/runs/49624935873/job/152830124239) | 75s | $0 | 2/2 |
| Vue | Groundbox · 4 vCPU | Cold | [71s](https://github.com/superci-benchmarks/providers/actions/runs/49624935873/job/152830124189) | 71s | $0.008283 | 1/1 |
| Vue | Blacksmith · 2 vCPU | Cold | [168s](https://github.com/superci-benchmarks/providers/actions/runs/49626335415/job/152835186291) | 168s | $0.012 | 1/1 |
| Vue | Celesto · 2 vCPU | Cold | [129s](https://github.com/superci-benchmarks/providers/actions/runs/49626335415/job/152835186747) | 129s | $0.001433 | 1/1 |
| Vue | Groundbox · 2 vCPU | Cold | [138s](https://github.com/superci-benchmarks/providers/actions/runs/49626335415/job/152835186309) | 138s | $0.00805 | 1/1 |
| Vue | Blacksmith · 4 vCPU | Warm | [47s](https://github.com/superci-benchmarks/providers/actions/runs/49624935873/job/152833487785) | 47s | $0.008 | 1/1 |
| Vue | GitHub · 4 vCPU | Warm | [84s](https://github.com/superci-benchmarks/providers/actions/runs/49624935873/job/152833487685) | 79s | $0 | 2/2 |
| Vue | Groundbox · 4 vCPU | Warm | [53s](https://github.com/superci-benchmarks/providers/actions/runs/49624935873/job/152833487420) | 53s | $0.006183 | 1/1 |
| Vue | Blacksmith · 2 vCPU | Warm | [203s](https://github.com/superci-benchmarks/providers/actions/runs/49626335415/job/152837406838) | 203s | $0.016 | 1/1 |
| Vue | Celesto · 2 vCPU | Warm | [118s](https://github.com/superci-benchmarks/providers/actions/runs/49626335415/job/152837406770) | 118s | $0.001311 | 1/1 |
| Vue | Groundbox · 2 vCPU | Warm | [140s](https://github.com/superci-benchmarks/providers/actions/runs/49626335415/job/152837407643) | 140s | $0.008167 | 1/1 |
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
