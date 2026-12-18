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

## The benchmark CLI

The planning job builds one static Linux x86-64 binary from the same commit
as the workload definitions. It checks the provider profiles and passes the
binary’s SHA-256 digest directly to the measured jobs and the report job.
Each job checks that digest before running the downloaded CLI. Compilation
is outside the measured job. Checkout and CLI download count toward total
job time. The Harness step records download and verification time separately.

For new rounds, suite version 2 separates these setup costs from version 1.
The pinned workload commands and timing boundaries are unchanged.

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

1. Start each round manually on main. The default profile is `github`.
   Choose one project or both. The benchmark workflow has no schedule.
2. Install each provider app only on this repository. Verify usable free credit
   and no paid fallback in its console before adding its key to the comma-separated
   repository variable `FREE_ONLY_PROVIDERS`. Remove it on expiry or plan changes.
   Example for a matched 4 vCPU, 16 GiB comparison once those accounts are ready:

   ```sh
   gh workflow run round.yml --ref main -f profiles=github,blacksmith,groundbox,avrea -f workloads=all
   ```

   For 2 vCPU and 8 GB, select `blacksmith-2,groundbox-2,celesto-memory`.
   [Celesto Memory](https://celesto.ai/ci) shares the trial credit with the 4 GB
   `celesto` profile. Minimal images may need a pinned rustup bootstrap.
   This counts toward setup time. GitHub public Linux has no matched 2-core
   baseline in this suite.
3. The planner reserves 13 minutes per job, including one minute for cleanup.
   Blacksmith and [Groundbox](https://groundbox.dev/docs/ci/labels) reserve
   weighted 2-vCPU minutes. [Avrea](https://avrea.com/pricing) and
   [Celesto](https://celesto.ai/ci) reserve millionths of a dollar. The latter's
   trial is one-time, expires after 30 days and covers at most two CPUs.
   Celesto cost uses job seconds as a proxy for runtime. Preparation and
   cleanup can increase the actual bill. The ledger cannot see cancelled
   rounds, external usage or expired credits. The provider-side stop is essential.
4. Only the trusted GitHub report job writes to main. Provider jobs get read
   access and no publishing secrets. The collector accepts a fixed set of fields
   and never runs files from the benchmark artifacts. Publication uses a normal
   fast-forward push. If main advanced, the report artifact can be replayed
   after review with `superci-benchmarks archive --append round.jsonl`.
5. Do not publish a winner based on one pair. Reproduce anomalies in separate
   rounds, report failures and note any differences in resources and pricing.

## Prices

A profile names only the machine it measures: its label, cores, memory, system
and architecture. Prices, billing increments and free amounts come from
SuperCI's provider files (`providers/<id>/provider.json` in
[supercorp-ai/superci](https://github.com/supercorp-ai/superci)), the same
files SuperCI prices jobs with. `Cargo.toml` pins the commit. Each run is priced
by the row in effect on the day it started, for a public repository, and its
observation records that row and the commit (`registry`). Runs recorded before
then keep the rate they were recorded with. To check that every profile is still
a machine of those files, with a price today, run

```sh
superci-benchmarks check-catalog
```

The check uses the public size of GitHub's Ubuntu label. A price change is a
new dated row in SuperCI's files; moving the pin picks it up. This check never
enables a new provider.

## Routing data

`superci-benchmarks archive` also writes `data/routing.json`, which SuperCI's
router builds into each release. For each profile it gives:
- its speed against GitHub's 4-vCPU runner: the geometric mean, over the
  workloads and cache states both ran, of GitHub's median time over its own;
- how much its times spread (the median standard deviation of log time);
- its median wait for a machine;
- how many of its last 20 comparable attempts failed.

SuperCI uses these only where a CI's own jobs have not yet run on a provider.
A CI's own runs never come back here.

## Hardware diagnostics v1

The hardware record format stays at version 1. Rust records carry
`probe_revision: 2`. Earlier records without that field use revision 1.
Revision 2 uses RustCrypto SHA-256, flate2 with its Rust backend and a
deterministic xorshift corpus. Compare only readings from the same probe
revision, since the libraries, input bytes and I/O loop affect throughput.

The manual [diagnostics workflow](../.github/workflows/hardware.yml) uses a separate fresh job per profile. Its results go to `data/experiments/` and count against the same free allowance as builds. No probes run in a build job.

* SHA-256 on a fixed 4 MiB buffer in one and then all CPU threads measures hashing throughput, which depends on instruction support. Memory copy uses two 128 MiB buffers. DEFLATE level 3 and inflate use the same seeded 16 MiB corpus.
* The workspace test times small file creation, stat and deletion, 64 synchronous 4 KiB writes, then queue-depth-one direct reads and writes in a private temporary 64 MiB file. Sequential blocks are 1 MiB, random blocks 4 KiB. Direct operations bypass the guest page cache. Host caches can still matter. Unsupported operations are omitted.
* One HTTPS GET per destination measures cumulative curl timings in microseconds from request start, including redirects. Responses must match HTTP 200 and expected length. These are small real downloads, sensitive to setup latency, CDN locality and redirects. A missing metric means unavailable. Each endpoint has a ten-second timeout. No downloads are executed.
* The [probe](../src/hardware.rs) is a short diagnostic, not a sustained throughput or reliability test. Compare the same metric and version on matched profiles. Never add unlike units into a composite score.

Build phases optionally include `resources` counters. Boundary reads track cgroup v2 CPU usage, throttling, I/O, OOM kills and pressure stall time. At each boundary and every 500 ms between them we sample cgroup current, anonymous and swap memory, free workspace capacity and VM available memory. Peaks are sampled lower bounds and can include other processes and file cache. The periodic sampler reports its own thread CPU microseconds. Missing counters are unavailable. Original wait4 counters and timing boundaries are retained.

## Cache experiments v1

The [manual cache workflow](../.github/workflows/cache.yml) runs a single project. First a seed saves its payload. The remaining jobs run one at a time in fresh workspaces. This fixed order is a diagnostic, not a randomized trial. Pick a source profile, optionally a destination profile and a shared transfer. Every leg consumes the corresponding profile's allowance.

| State | What changes |
| --- | --- |
| seed | Empty project cache. Save using actions/cache. With shared transfer enabled this leg also packs and uploads an artifact, so never compare its whole-job time as a simple cold start. |
| disabled | No project restore or save. Each selected profile has its own control. |
| warm | Restore the exact key and check the seed marker. |
| edit | Restore the exact key, append a source comment, rebuild and test. |
| prefix | Vue only. Request a new key with a prefix fallback. Switch source-map-js references from 1.2.2 back to 1.2.1 using the reverse of vuejs/core@9f9b71c. Verify the resulting lock digest before installing. |
| cross | Try the source key through actions/cache on a different profile. An unverified restore stops before timing the build. |
| shared | Download the same seed payload as a tar.zst GitHub artifact, unpack and verify it on the target. This is a portable control, not a measurement of SuperCI's own cache. |

Each record includes the source profile, destination profile, job and step timing, payload disk usage and the compressed cache size when visible to GitHub. Missing sizes are unknown. Restore time includes decompression unless separately measured in the shared control. A verified marker proves transfer, not compiler reuse. Provider-managed mirrors can still be active. A failed transfer does not establish a provider policy. Keep these records separate from ordinary rounds.
