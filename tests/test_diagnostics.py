import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from experiment import hardware, matrix
from telemetry import Monitor, totals
from plan import prior_units


class DiagnosticTests(unittest.TestCase):
    def test_scoped_plan(self):
        with self.assertRaises(ValueError):
            matrix("github,avrea", "hardware", [], {})
        with self.assertRaises(ValueError):
            matrix("blacksmith,blacksmith-2", "hardware", ["blacksmith"], {"blacksmith": 2989})
        self.assertEqual(matrix("github", "hardware", [], {})[0]["timeout"], 3)

    def test_summary(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root/"cpu.stat").write_text("usage_usec 1500\nnr_throttled 2")
            (root/"io.stat").write_text("8:0 wbytes=512 rios=2\n8:1 wbytes=1024")
            self.assertEqual(totals(root), {"cpu_usage_us": 1500, "throttled_periods": 2,
                                            "write_bytes": 1536, "read_ops": 2})
            self.assertGreaterEqual(Monitor().finish()["samples"], 2)

    def test_untrusted_receipt_and_reservations(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            pair = matrix("avrea", "hardware", ["avrea"], {})[0]
            job = dict(started_at="2026-12-15T12:00:00Z", completed_at="2026-12-15T12:00:20Z",
                       conclusion="success")
            file = root/"sample.json"
            raw = dict(machine=dict(arch="x86_64", kernel="linux", os="ubuntu-24.04", cpu="a",
                                    cores=4, ram_mib=15900, image="1", free_mib=4096),
                       metrics=dict(probe_ms=100, sha256_single_mib_s=10, sha256_all_mib_s=35))
            def submit():
                file.write_text(json.dumps(raw))
                return hardware(pair, job, file, dict(at=job["started_at"]))
            result = submit()
            self.assertEqual(result["status"], "success")
            folder = root/"data/experiments"
            folder.mkdir(parents=True)
            (folder/"test.jsonl").write_text(json.dumps(result))
            self.assertEqual(prior_units("2026-12", root)["avrea"], 32000)
            raw["metrics"]["unexpected"] = "ignore me"
            self.assertEqual(submit()["status"], "invalid")

    def test_cache_control_and_cross_provider(self):
        from experiment import cache_matrix
        pairs = cache_matrix("github", "avrea", "vue", True, ["avrea"], {})
        self.assertEqual([p["states"][0] for p in pairs],
                         ["seed", "disabled", "warm", "edit", "prefix", "disabled", "cross", "shared"])
        self.assertTrue(all(p["source"] == "github" for p in pairs))
        with self.assertRaises(ValueError):
            cache_matrix("github", "github", "vue", False, [], {})
        with self.assertRaises(ValueError):
            cache_matrix("github", "avrea", "vue", True, ["avrea"], {"avrea": 11_700_000})
        with self.assertRaises(ValueError):
            cache_matrix("github", "avrea", "vue", False, [], {})
        self.assertEqual(len(cache_matrix("github", "", "ripgrep", False, [], {})), 4)
