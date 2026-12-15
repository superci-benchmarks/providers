import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from archive import append, rebuild
from collect import NUMBERS, collect, price, rate_at
from plan import PROFILES, ROOT, WORKLOADS, plan, prior_units, reservation


class Pilot(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "README.md").write_text((ROOT / "README.md").read_text())
        self.run_info = dict(at="2026-12-15T12:00:00Z", run_id=404, attempt=1, harness="a" * 40)
        self.jobs = []
        self.pairs = plan("github", "vue")
        self.paths = []
        for i, cache in enumerate(("cold", "warm")):
            self.jobs.append(dict(name=f"{cache} (Vue) / bench-github-vue-{cache}",
                                  id=i + 1, html_url=f"https://github.com/example/example/actions/runs/404/job/{i+1}",
                                  conclusion="success", created_at="2026-12-15T12:00:02Z",
                                  started_at="2026-12-15T12:00:04Z", completed_at="2026-12-15T12:01:05Z",
                                  steps=[dict(name="Source", started_at="2026-12-15T12:00:04Z",
                                              completed_at="2026-12-15T12:00:06Z")]))
            path = self.root / f"sample-1-github-vue-{cache}" / "sample.json"
            path.parent.mkdir()
            path.write_text(json.dumps(dict(
                machine=dict(cpu="CPU", cores=4, arch="x86_64", kernel="linux", image="test",
                             free_mib=8192, ram_mib=15900, os="ubuntu-24.04"),
                restored=bool(i), lock=WORKLOADS["vue"]["lock_sha256"], tests=80, cache_kib=50,
                phases={s: dict.fromkeys(NUMBERS, 0) for s in ("install", "build", "test")},
                untrusted="must never be archived")))
            self.paths.append(path)

    def adjust(self, **kw):
        raw = json.loads(self.paths[1].read_text())
        raw.update(kw)
        self.paths[1].write_text(json.dumps(raw))

    def rows(self):
        return collect(self.pairs, self.jobs, self.run_info, self.root)

    def archive(self, rows):
        path = self.root / "round.jsonl"
        path.write_text("".join(json.dumps(r) + "\n" for r in rows))
        return append(self.root, path)

    def test_pilot_sizes(self):
        self.assertEqual(len(plan("github", "all")), 2)
        enabled = {"blacksmith", "groundbox", "avrea", "celesto"}
        self.assertEqual(len(plan("all", "all", enabled)), 16)
        self.assertEqual(reservation(PROFILES["groundbox"], 13), 26)
        self.assertEqual(reservation(PROFILES["avrea"], 13), 104000)
        self.assertEqual(reservation(PROFILES["celesto"], 13), 6500)
        with self.assertRaises(ValueError):
            plan("self-hosted", "vue")
        with self.assertRaises(ValueError):
            plan("github", "../some-workload")

    def test_default_deny_and_shared_budget(self):
        with self.assertRaises(ValueError):
            plan("blacksmith", "all")
        with self.assertRaises(ValueError):
            plan("github,groundbox", "all", {"blacksmith"})
        plan("blacksmith,groundbox", "all", {"blacksmith", "groundbox"}, {"blacksmith": 2896})
        with self.assertRaises(ValueError):
            plan("blacksmith,blacksmith-2", "all", {"blacksmith"}, {"blacksmith": 2896})
        with self.assertRaises(ValueError):
            plan("avrea", "vue", {"avrea"}, {"avrea": 11_800_000})

    def test_two_core_comparison(self):
        names = "blacksmith-2,groundbox-2,celesto-memory"
        pairs = plan(names, "all", {"blacksmith", "groundbox", "celesto"})
        self.assertEqual(len(pairs), 6)
        for key in names.split(","):
            spec = PROFILES[key]
            self.assertEqual((spec["cores"], spec["ram_gib"]), (2, 8))
        self.assertEqual(reservation(PROFILES["celesto-memory"], 13), 8667)
        with self.assertRaises(ValueError):
            plan("celesto,celesto-memory", "all", {"celesto"}, {"celesto": 4_960_000})

    def test_trial_does_not_reset(self):
        rows = [dict(self.rows()[0], profile=k, provider=k, reserved_units=500)
                for k in ("avrea", "celesto")]
        self.archive(rows)
        self.assertEqual(prior_units("2026-12", self.root), {"avrea": 500, "celesto": 500})
        self.assertEqual(prior_units("2027-01", self.root), {"celesto": 500})
        self.assertEqual(price(PROFILES["avrea"]["rates"][0], 15000), "0.002")

    def test_pricing_at_the_time(self):
        spec = PROFILES["blacksmith"]
        old = spec["rates"][0]
        self.assertEqual(price(old, 60000), "0.008")
        self.assertEqual(price(old, 60001), "0.016")
        self.assertIsNone(price(old, None))
        future = dict(old, effective_from="2027-01-01", usd_per_minute="0.006")
        rate = lambda date: rate_at(dict(rates=[old, future]), date)
        self.assertIsNone(rate("2025-01-01"))
        self.assertEqual(rate("2026-12-30"), old)
        self.assertEqual(rate("2027-01-01"), future)

    def test_allowlisted_and_timed(self):
        rows = self.rows()
        self.assertNotIn("untrusted", json.dumps(rows))
        for row in rows:
            self.assertEqual(row["status"], "success")
            self.assertEqual(row["duration_ms"], 61000)
            self.assertEqual(row["queue_ms"], 2000)
            self.assertEqual(row["steps_ms"], {"Source": 2000})
            self.assertEqual(row["estimated_list_usd"], "0")

    def test_missing_and_failed(self):
        self.jobs[0]["conclusion"] = "failure"
        self.paths[0].unlink()
        self.assertEqual([r["status"] for r in self.rows()], ["failure", "unpaired"])
        self.jobs.pop()
        self.assertEqual(self.rows()[1]["status"], "missing")

    def test_false_hit_and_test_mismatch(self):
        self.adjust(restored=False)
        self.assertEqual(self.rows()[1]["status"], "unverified-cache")
        self.adjust(restored=True, tests=79)
        self.assertEqual(self.rows()[1]["status"], "unpaired")

    def test_bad_receipts(self):
        self.adjust(lock="x")
        self.assertEqual(self.rows()[1]["status"], "invalid")
        self.paths[1].write_text("not JSON")
        self.assertEqual(self.rows()[1]["status"], "invalid")
        self.paths[1].unlink()
        self.assertEqual(self.rows()[1]["status"], "invalid")

    def test_machine_mismatch(self):
        raw = json.loads(self.paths[1].read_text())
        self.adjust(machine=dict(raw["machine"], cores=2))
        self.assertEqual(self.rows()[1]["status"], "size-mismatch")

    def test_readable_public_results(self):
        rows = self.rows()
        self.archive(rows)
        rebuild(self.root)
        markdown = (self.root / "README.md").read_text()
        self.assertIn("· 1 round · 2 observations", markdown)
        self.assertIn("| Vue | GitHub · 4 vCPU | Cold | [61s]", markdown)
        self.assertIn("| 61s | $0 | 1/1 |", markdown)
        self.assertIn(rows[1]["job_url"], markdown)

    def test_multiple_rounds_collision_and_replay(self):
        batch = self.rows()
        path = self.archive(batch)
        self.assertEqual(path.name, "2026-12-15T12-00-00Z.jsonl")
        self.assertEqual(path, self.archive(batch))
        with self.assertRaises(ValueError):
            self.archive([dict(r, duration_ms=13) for r in batch])
        self.assertNotEqual(path, self.archive([dict(r, run_id=405) for r in batch]))
        self.archive([dict(r, run_id=406, at="2026-12-15T14:00:00Z") for r in batch])
        self.assertEqual(rebuild(self.root)["observations"], 6)
        before = (self.root / "README.md").read_bytes()
        rebuild(self.root)
        self.assertEqual(before, (self.root / "README.md").read_bytes())

    def test_history_excludes_retries_failures_and_changed_method(self):
        rows = self.rows()
        self.archive(rows)
        self.archive([dict(r, attempt=2, duration_ms=8000) for r in rows])
        self.archive([dict(r, run_id=405, status="failure") for r in rows])
        result = rebuild(self.root)
        self.assertEqual(result["observations"], 4)
        self.assertEqual(result["series"][0]["median_ms"], 8000)
        self.assertEqual(result["series"][0]["successful"], 1)
        self.archive([dict(r, run_id=406, methodology=2) for r in rows])
        self.assertEqual(rebuild(self.root)["series"][0]["attempts"], 1)

    def test_schema_when_available(self):
        try:
            import jsonschema
        except ImportError:
            self.skipTest("Optional jsonschema dependency")
        schema = json.loads((ROOT / "schemas/observation.json").read_text())
        jsonschema.Draft202012Validator.check_schema(schema)
        for row in self.rows():
            jsonschema.validate(row, schema)
        self.jobs.clear()
        for row in self.rows():
            jsonschema.validate(row, schema)
