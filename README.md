![SuperCI Benchmarks — Which CI provider builds fastest?](assets/benchmarks.jpg)

# CI Provider Benchmarks

How long does a CI job take from start to finish? We build and test Vue and ripgrep
on fresh machines, once with an empty project cache and once with a verified
cache hit. Click a time in the latest job column to inspect the run.

[Methodology](methodology/README.md) · [Raw observations](data/runs) · [Latest JSON](data/latest.json) · [Workflow runs](https://github.com/superci-benchmarks/providers/actions/workflows/round.yml)

## Results

<!-- results:start -->
[Latest round · 2026-12-15 19:54 UTC](https://github.com/superci-benchmarks/providers/actions/runs/49632961728/attempts/1) · 5 rounds · 56 observations

| Project | Provider | Cache | Latest job | Median | Est. cost | Passed |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| ripgrep | Avrea · 4 vCPU | Cold | [43s](https://github.com/superci-benchmarks/providers/actions/runs/49632961728/job/152858996416) | 43s | $0.005733 | 1/1 |
| ripgrep | Blacksmith · 4 vCPU | Cold | [64s](https://github.com/superci-benchmarks/providers/actions/runs/49632961728/job/152858996462) | 60s | $0.016 | 3/3 |
| ripgrep | GitHub · 4 vCPU | Cold | [71s](https://github.com/superci-benchmarks/providers/actions/runs/49632961728/job/152858996564) | 70.5s | $0 | 4/4 |
| ripgrep | Groundbox · 4 vCPU | Cold | [62s](https://github.com/superci-benchmarks/providers/actions/runs/49632961728/job/152858996315) | 58s | $0.007233 | 3/3 |
| ripgrep | Blacksmith · 2 vCPU | Cold | [126s](https://github.com/superci-benchmarks/providers/actions/runs/49626335415/job/152835187042) | 126s | $0.012 | 1/1 |
| ripgrep | Celesto · 2 vCPU | Cold | [92s](https://github.com/superci-benchmarks/providers/actions/runs/49626335415/job/152835187608) | 92s | $0.001022 | 1/1 |
| ripgrep | Groundbox · 2 vCPU | Cold | [93s](https://github.com/superci-benchmarks/providers/actions/runs/49626335415/job/152835186355) | 93s | $0.005425 | 1/1 |
| ripgrep | Avrea · 4 vCPU | Warm | [26s](https://github.com/superci-benchmarks/providers/actions/runs/49632961728/job/152860557910) | 26s | $0.003467 | 1/1 |
| ripgrep | Blacksmith · 4 vCPU | Warm | [45s](https://github.com/superci-benchmarks/providers/actions/runs/49632961728/job/152860557554) | 37s | $0.008 | 3/3 |
| ripgrep | GitHub · 4 vCPU | Warm | [48s](https://github.com/superci-benchmarks/providers/actions/runs/49632961728/job/152860557963) | 47.5s | $0 | 4/4 |
| ripgrep | Groundbox · 4 vCPU | Warm | [56s](https://github.com/superci-benchmarks/providers/actions/runs/49632961728/job/152860557603) | 42.5s | $0.006533 | 2/3 |
| ripgrep | Blacksmith · 2 vCPU | Warm | [72s](https://github.com/superci-benchmarks/providers/actions/runs/49626335415/job/152837406522) | 72s | $0.008 | 1/1 |
| ripgrep | Celesto · 2 vCPU | Warm | [42s](https://github.com/superci-benchmarks/providers/actions/runs/49626335415/job/152837406852) | 42s | $0.000467 | 1/1 |
| ripgrep | Groundbox · 2 vCPU | Warm | [66s](https://github.com/superci-benchmarks/providers/actions/runs/49626335415/job/152837406818) | 66s | $0.00385 | 1/1 |
| Vue | Avrea · 4 vCPU | Cold | [50s](https://github.com/superci-benchmarks/providers/actions/runs/49632961728/job/152858996391) | 50s | $0.006667 | 1/1 |
| Vue | Blacksmith · 4 vCPU | Cold | [84s](https://github.com/superci-benchmarks/providers/actions/runs/49632961728/job/152858996618) | 80s | $0.016 | 3/3 |
| Vue | GitHub · 4 vCPU | Cold | [76s](https://github.com/superci-benchmarks/providers/actions/runs/49632961728/job/152858996164) | 73s | $0 | 4/4 |
| Vue | Groundbox · 4 vCPU | Cold | [73s](https://github.com/superci-benchmarks/providers/actions/runs/49632961728/job/152858996967) | 71s | $0.008517 | 3/3 |
| Vue | Blacksmith · 2 vCPU | Cold | [168s](https://github.com/superci-benchmarks/providers/actions/runs/49626335415/job/152835186291) | 168s | $0.012 | 1/1 |
| Vue | Celesto · 2 vCPU | Cold | [129s](https://github.com/superci-benchmarks/providers/actions/runs/49626335415/job/152835186747) | 129s | $0.001433 | 1/1 |
| Vue | Groundbox · 2 vCPU | Cold | [138s](https://github.com/superci-benchmarks/providers/actions/runs/49626335415/job/152835186309) | 138s | $0.00805 | 1/1 |
| Vue | Avrea · 4 vCPU | Warm | [46s](https://github.com/superci-benchmarks/providers/actions/runs/49632961728/job/152860557536) | 46s | $0.006133 | 1/1 |
| Vue | Blacksmith · 4 vCPU | Warm | [68s](https://github.com/superci-benchmarks/providers/actions/runs/49632961728/job/152860557742) | 68s | $0.016 | 3/3 |
| Vue | GitHub · 4 vCPU | Warm | [90s](https://github.com/superci-benchmarks/providers/actions/runs/49632961728/job/152860557866) | 79s | $0 | 4/4 |
| Vue | Groundbox · 4 vCPU | Warm | [70s](https://github.com/superci-benchmarks/providers/actions/runs/49632961728/job/152860557475) | 55s | $0.008167 | 3/3 |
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
4 vCPU and 16 GB. At 2 vCPU and 8 GB we compare Blacksmith, Groundbox and
Celesto Memory. Celesto Standard has 2 vCPU and 4 GB. Only measured
configurations appear above. [Round notes](data/README.md#round-notes) explain
known setup delays and incomplete samples.
Compare like sizes and cache states. A public GitHub job has different
resources and billing from a standard private job.

## Reproduce a workload

Install the Rust CLI from this checkout on macOS or Linux.

```sh
cargo install --locked --path .
```

The CLI includes the pinned workload definitions. Use Git and the exact tool
versions below. Run in a disposable environment since these commands build
third-party code.

```sh
# Node 24.21.0 and pnpm 12.16.1
superci-benchmarks run vue

# Rust 1.98.0
superci-benchmarks run ripgrep
```

Local checks run natively on macOS or Linux with a fresh checkout for each job.
They copy the cache locally and write results under `.local/`. Nothing gets
submitted. This is a useful check of the workload and machine, without hosted
queue or network cache timings.

For a closer look at caching, run the seed, disabled, warm and edited cases.
Vue also tests a lockfile change. Hardware diagnostics run separately and use
curl for four small HTTPS downloads.

```sh
superci-benchmarks cache vue
superci-benchmarks hardware --output hardware.json
```

## Work with the data

Each [JSONL file](data/runs) contains one round. Each line is a
[measurement](schemas/observation.json), including failed attempts.
The workload revision, environment, pricing assumption and Actions job travel
with the measurement. Read [how we compare them](methodology/README.md).

```sh
superci-benchmarks compare          # Print the results from this checkout
superci-benchmarks archive          # Regenerate the README and data summaries
cargo test --locked
```

To propose a provider, include its public pricing page, Linux label, CPU count,
memory, cache behavior and a way to cap spend. The maintainers review the
configuration before any jobs run.

Maintained by [SuperCI](https://superci.dev), an open-source CI router.
SuperCI benefits from this research. The workflow, samples and aggregation are
public so you can check our findings and report discrepancies in an issue.

[MIT](LICENSE) for code · [CC0](data/README.md) for measurements

### Hardware diagnostics

[Run a hardware profile](https://github.com/superci-benchmarks/providers/actions/workflows/hardware.yml) independently of the builds. The [methodology](methodology/README.md#hardware-diagnostics-v1) describes the CPU, memory, compression, storage and download measurements.

### Cache experiments

[Compare cache strategies](https://github.com/superci-benchmarks/providers/actions/workflows/cache.yml) on fresh machines, including a disabled control, source and dependency edits, and optional cross-provider transfers. See the [experiment definitions](methodology/README.md#cache-experiments-v1) and [raw observations](data/experiments).
