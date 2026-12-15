![SuperCI Benchmarks — Which CI provider builds fastest?](assets/benchmarks.jpg)

# CI Provider Benchmarks

We time real builds and tests on different CI providers. Each project runs
twice at the same commit, first with an empty cache and then on a fresh
machine with the cache restored. Every result links to the job that produced it.

[Methodology](methodology/README.md) · [Raw observations](data/runs) · [Latest JSON](data/latest.json) · [Workflow runs](https://github.com/superci-benchmarks/providers/actions/workflows/round.yml)

## Results

<!-- results:start -->
Last round [**2026-12-15T17:32:11Z**](https://github.com/superci-benchmarks/providers/actions/runs/49603541394/attempts/1) · 1 rounds · 4 observations

| Project | Provider | Cache | Latest job | Median | Passed |
| --- | --- | --- | ---: | ---: | ---: |
| ripgrep | github · 4 vCPU | cold | [67s](https://github.com/superci-benchmarks/providers/actions/runs/49603541394/job/152753234380) | 67s | 1/1 |
| ripgrep | github · 4 vCPU | warm | [50s](https://github.com/superci-benchmarks/providers/actions/runs/49603541394/job/152754317096) | 50s | 1/1 |
| vue | github · 4 vCPU | cold | [80s](https://github.com/superci-benchmarks/providers/actions/runs/49603541394/job/152753234345) | 80s | 1/1 |
| vue | github · 4 vCPU | warm | [74s](https://github.com/superci-benchmarks/providers/actions/runs/49603541394/job/152754317184) | 74s | 1/1 |
<!-- results:end -->

Job time includes checkout, tool setup, cache transfers, installation, build,
tests and job cleanup. Queue time is separate. The median uses successful jobs
among the last 20 comparable observations per configuration. Each link opens
the underlying job. Small samples are preliminary.

## What runs

| Project | Build and test | Restored on the second machine |
| --- | --- | --- |
| [Vue](workloads/vue/workload.json) | Build all packages and run the unit projects with Vitest | pnpm store |
| [ripgrep](workloads/ripgrep/workload.json) | Build in release mode and run the Rust workspace tests | Cargo registry and target directory |

The pilot starts with GitHub's standard public Ubuntu 24.04 environment.
[Provider profiles](providers) also describe two optional Blacksmith sizes.
Only configurations with actual observations appear above. Compare like sizes
and cache states. A public GitHub job has different resources and billing from
a standard private job.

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
