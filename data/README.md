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
