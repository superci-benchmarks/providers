![SuperCI Benchmarks — Which CI provider builds fastest?](assets/benchmarks.jpg)

# CI Provider Benchmarks

How long does a CI job take from start to finish? We build and test Vue and ripgrep
on fresh machines, once with an empty project cache and once with a verified
cache hit. Click a time in the latest job column to inspect the run.

[Methodology](methodology/README.md) · [Raw observations](data/runs) · [Latest JSON](data/latest.json) · [Workflow runs](https://github.com/superci-benchmarks/providers/actions/workflows/round.yml)

## Results

<!-- results:start -->
[Latest round · 2026-12-18 03:13 UTC](https://github.com/future-framework/superci-own-rows/actions/runs/50215326063/attempts/1) · 8 rounds · 104 observations

| Project | Provider | Cache | Latest job | Median | Est. cost | Passed |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| ripgrep | Avrea · 4 vCPU | Cold | [44s](https://github.com/superci-benchmarks/providers/actions/runs/49651215004/job/152924914769) | 44s | $0.005867 | 1/1 |
| ripgrep | Blacksmith · 4 vCPU | Cold | [77s](https://github.com/superci-benchmarks/providers/actions/runs/49651215004/job/152924914702) | 77s | $0.016 | 1/1 |
| ripgrep | GitHub · 4 vCPU | Cold | [66s](https://github.com/superci-benchmarks/providers/actions/runs/49651215004/job/152924916137) | 66s | $0 | 1/1 |
| ripgrep | Groundbox · 4 vCPU | Cold | [70s](https://github.com/superci-benchmarks/providers/actions/runs/49651215004/job/152924915044) | 70s | $0.008167 | 1/1 |
| ripgrep | SuperCI · AWS spot · 4 vCPU | Cold | [53s](https://github.com/future-framework/superci-own-rows/actions/runs/50207891690/job/154845562351) | 53s | — | 1/1 |
| ripgrep | SuperCI · Cloudflare · 4 vCPU | Cold | [failure](https://github.com/future-framework/superci-own-rows/actions/runs/50215326063/job/154870206049) | — | — | 0/1 |
| ripgrep | SuperCI · Modal · 4 vCPU | Cold | [89s](https://github.com/future-framework/superci-own-rows/actions/runs/50215326063/job/154870206024) | 89s | — | 1/2 |
| ripgrep | Blacksmith · 2 vCPU | Cold | [95s](https://github.com/superci-benchmarks/providers/actions/runs/49651215004/job/152924914990) | 95s | $0.008 | 1/1 |
| ripgrep | Celesto · 2 vCPU | Cold | [119s](https://github.com/superci-benchmarks/providers/actions/runs/49651215004/job/152924914693) | 119s | $0.000992 | 1/1 |
| ripgrep | Celesto · 2 vCPU | Cold | [110s](https://github.com/superci-benchmarks/providers/actions/runs/49651215004/job/152924916202) | 110s | $0.001222 | 1/1 |
| ripgrep | Groundbox · 2 vCPU | Cold | [88s](https://github.com/superci-benchmarks/providers/actions/runs/49651215004/job/152924914764) | 88s | $0.005133 | 1/1 |
| ripgrep | Avrea · 4 vCPU | Warm | [31s](https://github.com/superci-benchmarks/providers/actions/runs/49651215004/job/152927539524) | 31s | $0.004133 | 1/1 |
| ripgrep | Blacksmith · 4 vCPU | Warm | [35s](https://github.com/superci-benchmarks/providers/actions/runs/49651215004/job/152927539635) | 35s | $0.008 | 1/1 |
| ripgrep | GitHub · 4 vCPU | Warm | [43s](https://github.com/superci-benchmarks/providers/actions/runs/49651215004/job/152927539569) | 43s | $0 | 1/1 |
| ripgrep | Groundbox · 4 vCPU | Warm | [47s](https://github.com/superci-benchmarks/providers/actions/runs/49651215004/job/152927539584) | 47s | $0.005483 | 1/1 |
| ripgrep | SuperCI · AWS spot · 4 vCPU | Warm | [32s](https://github.com/future-framework/superci-own-rows/actions/runs/50207891690/job/154846811127) | 32s | — | 1/1 |
| ripgrep | SuperCI · Cloudflare · 4 vCPU | Warm | [failure](https://github.com/future-framework/superci-own-rows/actions/runs/50215326063/job/154870980796) | — | — | 0/1 |
| ripgrep | SuperCI · Modal · 4 vCPU | Warm | [55s](https://github.com/future-framework/superci-own-rows/actions/runs/50215326063/job/154870980697) | 55s | — | 1/2 |
| ripgrep | Blacksmith · 2 vCPU | Warm | [40s](https://github.com/superci-benchmarks/providers/actions/runs/49651215004/job/152927539903) | 40s | $0.004 | 1/1 |
| ripgrep | Celesto · 2 vCPU | Warm | [62s](https://github.com/superci-benchmarks/providers/actions/runs/49651215004/job/152927539796) | 62s | $0.000517 | 1/1 |
| ripgrep | Celesto · 2 vCPU | Warm | [55s](https://github.com/superci-benchmarks/providers/actions/runs/49651215004/job/152927540392) | 55s | $0.000611 | 1/1 |
| ripgrep | Groundbox · 2 vCPU | Warm | [53s](https://github.com/superci-benchmarks/providers/actions/runs/49651215004/job/152927540352) | 53s | $0.003092 | 1/1 |
| Vue | Avrea · 4 vCPU | Cold | [49s](https://github.com/superci-benchmarks/providers/actions/runs/49651215004/job/152924915355) | 49s | $0.006533 | 1/1 |
| Vue | Blacksmith · 4 vCPU | Cold | [57s](https://github.com/superci-benchmarks/providers/actions/runs/49651215004/job/152924914646) | 57s | $0.008 | 1/1 |
| Vue | GitHub · 4 vCPU | Cold | [77s](https://github.com/superci-benchmarks/providers/actions/runs/49651215004/job/152924915057) | 77s | $0 | 1/1 |
| Vue | Groundbox · 4 vCPU | Cold | [72s](https://github.com/superci-benchmarks/providers/actions/runs/49651215004/job/152924914830) | 72s | $0.0084 | 1/1 |
| Vue | SuperCI · AWS spot · 4 vCPU | Cold | [71s](https://github.com/future-framework/superci-own-rows/actions/runs/50207891690/job/154845562148) | 71s | — | 1/1 |
| Vue | SuperCI · Cloudflare · 4 vCPU | Cold | [93s](https://github.com/future-framework/superci-own-rows/actions/runs/50215326063/job/154870206043) | 93s | — | 1/1 |
| Vue | SuperCI · Modal · 4 vCPU | Cold | [97s](https://github.com/future-framework/superci-own-rows/actions/runs/50215326063/job/154870205929) | 97s | — | 1/2 |
| Vue | Blacksmith · 2 vCPU | Cold | [103s](https://github.com/superci-benchmarks/providers/actions/runs/49651215004/job/152924915109) | 103s | $0.008 | 1/1 |
| Vue | Celesto · 2 vCPU | Cold | [216s](https://github.com/superci-benchmarks/providers/actions/runs/49651215004/job/152924914895) | 216s | $0.0018 | 1/1 |
| Vue | Celesto · 2 vCPU | Cold | [191s](https://github.com/superci-benchmarks/providers/actions/runs/49651215004/job/152924916109) | 191s | $0.002122 | 1/1 |
| Vue | Groundbox · 2 vCPU | Cold | [119s](https://github.com/superci-benchmarks/providers/actions/runs/49651215004/job/152924916012) | 119s | $0.006942 | 1/1 |
| Vue | Avrea · 4 vCPU | Warm | [49s](https://github.com/superci-benchmarks/providers/actions/runs/49651215004/job/152927540474) | 49s | $0.006533 | 1/1 |
| Vue | Blacksmith · 4 vCPU | Warm | [81s](https://github.com/superci-benchmarks/providers/actions/runs/49651215004/job/152927539756) | 81s | $0.016 | 1/1 |
| Vue | GitHub · 4 vCPU | Warm | [85s](https://github.com/superci-benchmarks/providers/actions/runs/49651215004/job/152927539932) | 85s | $0 | 1/1 |
| Vue | Groundbox · 4 vCPU | Warm | [82s](https://github.com/superci-benchmarks/providers/actions/runs/49651215004/job/152927540259) | 82s | $0.009567 | 1/1 |
| Vue | SuperCI · AWS spot · 4 vCPU | Warm | [61s](https://github.com/future-framework/superci-own-rows/actions/runs/50207891690/job/154846811138) | 61s | — | 1/1 |
| Vue | SuperCI · Cloudflare · 4 vCPU | Warm | [80s](https://github.com/future-framework/superci-own-rows/actions/runs/50215326063/job/154870980809) | 80s | — | 1/1 |
| Vue | SuperCI · Modal · 4 vCPU | Warm | [91s](https://github.com/future-framework/superci-own-rows/actions/runs/50215326063/job/154870980945) | 91s | — | 1/2 |
| Vue | Blacksmith · 2 vCPU | Warm | [127s](https://github.com/superci-benchmarks/providers/actions/runs/49651215004/job/152927540212) | 127s | $0.012 | 1/1 |
| Vue | Celesto · 2 vCPU | Warm | [160s](https://github.com/superci-benchmarks/providers/actions/runs/49651215004/job/152927539766) | 160s | $0.001333 | 1/1 |
| Vue | Celesto · 2 vCPU | Warm | [155s](https://github.com/superci-benchmarks/providers/actions/runs/49651215004/job/152927539611) | 155s | $0.001722 | 1/1 |
| Vue | Groundbox · 2 vCPU | Warm | [150s](https://github.com/superci-benchmarks/providers/actions/runs/49651215004/job/152927540154) | 150s | $0.00875 | 1/1 |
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
