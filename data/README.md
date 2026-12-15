# Public observations

- [runs](runs) holds one UTF-8 JSONL file per round. UTC timestamps use
  `YYYY-MM-DDTHH-MM-SSZ`. In a tie, the second file adds the run ID and attempt.
- [latest.json](latest.json) contains the latest observation and rolling median
  per configuration, workload and cache state. Check each observation's own
  timestamp when comparing partial rounds.
- Per-profile files under `history/` begin with the first published sample.
  The source of truth is the raw ledger. Regenerate summaries with
  `python3 tools/archive.py`.

To the extent possible under law, the contributors waive copyright and related
rights in the measurements they publish here under
[CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/).
Third-party projects, trademarks and source material retain their own licenses.

## Round notes

- [December 15, 2026 at 19:15 UTC](https://github.com/superci-benchmarks/providers/actions/runs/49624935873).
  Both Groundbox cold jobs waited 202 seconds in the queue while we configured
  GitHub runner group access for this public repository. Exclude these two
  waits when estimating startup latency. Job durations exclude queue time.
- [December 15, 2026 at 19:29 UTC](https://github.com/superci-benchmarks/providers/actions/runs/49627841295).
  For ripgrep on Groundbox with 4 vCPU, the
  [cold job](https://github.com/superci-benchmarks/providers/actions/runs/49627841295/job/152840651276)
  reported a saved cache. The [warm job](https://github.com/superci-benchmarks/providers/actions/runs/49627841295/job/152841760984)
  could not find the same key. The harness stopped before running the build.
  The ledger retains the failed attempt. Its 13 seconds do not count as a
  warm timing. The logs do not establish why the key was unavailable.
