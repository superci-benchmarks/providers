use super::*;
use plan::{Budget, Catalog, Pair};
use std::collections::BTreeMap;

fn matrix(mode: &str, env: &[(&str, &str)], spent: &[(&str, u64)]) -> Result<Vec<V>> {
    Catalog::load()?.matrix(
        mode,
        &env.iter()
            .map(|(k, v)| (k.to_string(), v.to_string()))
            .collect::<BTreeMap<_, _>>(),
        spent
            .iter()
            .map(|(k, v)| (k.to_string(), *v))
            .collect::<Budget>(),
    )
}
#[test]
fn profiles_and_labels_are_reviewed() -> Result<()> {
    let cat = Catalog::load()?;
    cat.check()?;
    assert_eq!(matrix("round", &[], &[])?.len(), 2);
    assert_eq!(
        matrix(
            "round",
            &[
                ("PROFILES", "all"),
                ("FREE_ONLY_PROVIDERS", "avrea,blacksmith,groundbox,celesto")
            ],
            &[]
        )?
        .len(),
        16
    );
    for args in [
        [("PROFILES", "self-hosted")],
        [("WORKLOADS", "../vue")],
        [("PROFILES", "github,blacksmith")],
    ] {
        assert!(matrix("round", &args, &[]).is_err());
    }
    for k in ["blacksmith-2", "groundbox-2", "celesto-memory"] {
        let p = &cat.profiles[k];
        assert_eq!((p.cores, p.ram_gib), (2, 8));
    }
    for (p, n) in [
        ("avrea", 104000),
        ("groundbox", 26),
        ("celesto", 6500),
        ("celesto-memory", 8667),
    ] {
        assert_eq!(cat.profiles[p].reservation(13)?, n);
    }
    Ok(())
}
#[test]
fn superci_own_rows_are_measured_by_themselves_where_allowed() -> Result<()> {
    let cat = Catalog::load()?;
    // Each, a cloud of SuperCI's, its label SuperCI's for 4 CPUs, unpriced and costing no allowance.
    for k in ["superci-aws", "superci-cloudflare", "superci-modal"] {
        let p = &cat.profiles[k];
        assert!(p.own() && p.label.starts_with("superci/cpu=4/provider="), "{k}");
        assert_eq!((p.rate("2026-12-18"), p.reservation(13)?), (None, 0));
    }
    // Only where OWN_ROWS is set: both workloads, cold and warm, each short.
    let pairs = matrix("own", &[("OWN_ROWS", "true")], &[])?;
    assert_eq!(pairs.len(), 6);
    assert!(pairs.iter().all(|p| p["timeout"] == plan::OWN_TIMEOUT));
    assert_eq!(matrix("own", &[("OWN_ROWS", "true"), ("PROFILES", "superci-modal"), ("WORKLOADS", "vue")], &[])?.len(), 1);
    assert!(matrix("own", &[], &[]).is_err());
    // Never in a provider round, nor a provider in theirs.
    assert!(matrix("round", &[("PROFILES", "superci-aws")], &[]).is_err());
    assert!(matrix("own", &[("OWN_ROWS", "true"), ("PROFILES", "github")], &[]).is_err());
    Ok(())
}
#[test]
fn budgets_cover_all_sizes_and_cleanup() {
    let test = |p, spent| {
        matrix(
            "round",
            &[
                ("PROFILES", p),
                ("FREE_ONLY_PROVIDERS", "blacksmith,celesto,avrea"),
            ],
            &[
                ("blacksmith", spent),
                ("celesto", 4_960_000),
                ("avrea", 11_800_000),
            ],
        )
    };
    assert!(test("blacksmith", 2896).is_ok());
    assert!(test("blacksmith,blacksmith-2", 2896).is_err());
    assert!(test("celesto,celesto-memory", 0).is_err());
    assert!(test("avrea", 0).is_err());
    assert!(
        matrix(
            "hardware",
            &[
                ("PROFILES", "blacksmith,blacksmith-2"),
                ("FREE_ONLY_PROVIDERS", "blacksmith")
            ],
            &[("blacksmith", 2989)]
        )
        .is_err()
    );
    assert_eq!(matrix("hardware", &[], &[]).unwrap()[0]["timeout"], 3);
}
#[test]
fn trial_does_not_reset() -> Result<()> {
    let dir = tempfile::tempdir()?;
    for (vendor, folder) in [("celesto", "runs"), ("avrea", "experiments")] {
        let path = dir.path().join("data").join(folder);
        fs::create_dir_all(&path)?;
        fs::write(
            path.join("trial.jsonl"),
            json!({"at":"2026-12-01","profile":vendor,"provider":vendor,"reserved_units":500})
                .to_string(),
        )?;
    }
    let cat = Catalog::load()?;
    assert_eq!(cat.spent(dir.path(), "2026-12")?.len(), 2);
    assert_eq!(
        cat.spent(dir.path(), "2027-01")?,
        Budget::from([("celesto".into(), 500)])
    );
    Ok(())
}
#[test]
fn effective_dates_and_exact_pricing() -> Result<()> {
    // Each run at the price in effect on its day, from SuperCI's provider files: none before a provider's first row.
    let cat = Catalog::load()?;
    let bs = &cat.profiles["blacksmith"];
    assert!(bs.rate("2025-01-01").is_none());
    let rate = bs.rate("2026-12-31");
    assert_eq!(rate.as_ref().unwrap()["registry"], plan::REGISTRY);
    assert_eq!(plan::price(rate.as_ref(), Some(60000))?.unwrap(), "0.008");
    assert_eq!(plan::price(rate.as_ref(), Some(60001))?.unwrap(), "0.016");
    assert_eq!(plan::price(rate.as_ref(), None)?, None);
    // By the second; Groundbox's prices from 2026-12-01; an hourly price exact; GitHub's free in public repositories.
    assert_eq!(
        plan::price(
            cat.profiles["avrea"].rate("2026-12-15").as_ref(),
            Some(15000)
        )?
        .unwrap(),
        "0.002"
    );
    assert_eq!(
        plan::price(
            cat.profiles["groundbox"].rate("2026-12-15").as_ref(),
            Some(60000)
        )?
        .unwrap(),
        "0.007"
    );
    let memory = cat.profiles["celesto-memory"].rate("2026-12-15").unwrap();
    assert_eq!(
        (memory["amount"].as_str(), memory["per"].as_str()),
        (Some("0.04"), Some("hour"))
    );
    assert_eq!(
        plan::price(Some(&memory), Some(90000))?.unwrap(),
        "0.001333333333333333333333333333"
    );
    assert_eq!(
        plan::price(
            cat.profiles["github"].rate("2026-12-15").as_ref(),
            Some(60000)
        )?
        .unwrap(),
        "0"
    );
    // A run recorded before them keeps its own rate.
    assert_eq!(
        plan::price(
            Some(&json!({"usd_per_minute":"0.008","billing_increment_s":1})),
            Some(30000)
        )?
        .unwrap(),
        "0.004"
    );
    Ok(())
}
#[test]
fn cache_controls_and_shared_transfer() -> Result<()> {
    let args = [
        ("PROJECT", "vue"),
        ("SOURCE", "github"),
        ("DESTINATION", "avrea"),
        ("SHARED", "true"),
        ("FREE_ONLY_PROVIDERS", "avrea"),
    ];
    let rows = matrix("cache", &args, &[])?;
    assert_eq!(
        rows.iter().map(|r| &r["states"][0]).collect::<Vec<_>>(),
        [
            "seed", "disabled", "warm", "edit", "prefix", "disabled", "cross", "shared"
        ]
    );
    assert!(matrix("cache", &args[..4], &[]).is_err());
    assert!(matrix("cache", &args, &[("avrea", 11_700_000)]).is_err());
    assert!(matrix("cache", &[args[0], args[1], ("DESTINATION", "github")], &[]).is_err());
    assert_eq!(
        matrix("cache", &[("PROJECT", "ripgrep"), args[1]], &[])?.len(),
        4
    );
    Ok(())
}
fn fixture() -> Result<Vec<V>> {
    let data = archive::lines(Path::new("data/runs/2026-12-15T19-54-48Z.jsonl"))?;
    Ok(data
        .into_iter()
        .filter(|r| r["profile"] == "github" && r["project"] == "vue")
        .collect())
}
fn submit(mut data: Vec<V>, edit: impl FnOnce(&mut V), cold: bool) -> Result<Vec<V>> {
    let tmp = tempfile::tempdir()?;
    let mut jobs = vec![];
    edit(&mut data[1]["sample"]);
    for r in &data {
        let state = string(r, "state")?;
        if !cold && state == "cold" {
            continue;
        }
        let dir = tmp.path().join(format!("sample-1-github-vue-{state}"));
        fs::create_dir(&dir)?;
        write_json(dir.join("sample.json"), &r["sample"])?;
        jobs.push(json!({"name":format!("outer / bench-github-vue-{state}"),"id":r["job_id"],"html_url":r["job_url"],"conclusion":"success",
            "created_at":"2026-12-15T12:00:02Z","started_at":"2026-12-15T12:00:04Z","completed_at":"2026-12-15T12:01:05Z",
            "steps":[{"name":"Source","started_at":"2026-12-15T12:00:04Z","completed_at":"2026-12-15T12:00:06Z"}]}));
    }
    let pair: Pair =
        serde_json::from_value(matrix("round", &[("WORKLOADS", "vue")], &[])?[0].clone())?;
    collect::rows(
        &Catalog::load()?,
        &[pair],
        &jobs,
        &data[0],
        tmp.path(),
        &V::Null,
    )
}
#[test]
fn allowlisted_and_timed() -> Result<()> {
    for r in submit(fixture()?, |s| s["untrusted"] = json!("skip this"), true)? {
        assert_eq!(r["status"], "success");
        assert_eq!(r["steps_ms"], json!({"Source":2000}));
        assert_eq!(r["duration_ms"], 61000);
        assert_eq!(r["queue_ms"], 2000);
        assert_eq!(r["estimated_list_usd"], "0");
        assert!(!r.to_string().contains("untrusted"));
        let schema = read_json("schemas/observation.json")?;
        assert!(
            schema["required"]
                .as_array()
                .unwrap()
                .iter()
                .all(|k| r.get(k.as_str().unwrap()).is_some())
        );
        assert!(
            r.as_object()
                .unwrap()
                .keys()
                .all(|k| schema["properties"].get(k).is_some())
        );
    }
    Ok(())
}
#[test]
fn reject_tainted_and_unpaired_samples() -> Result<()> {
    for (pointer, value, status) in [
        ("/tests", json!(79), "unpaired"),
        ("/lock", json!("bad"), "invalid"),
        ("/restored", json!(false), "unverified-cache"),
        ("/machine/cores", json!(2), "size-mismatch"),
        ("/phases/test/exit", json!(2), "invalid"),
        ("/machine/image", json!("a\nb"), "invalid"),
        ("/phases/test/ms", json!(-1), "invalid"),
    ] {
        let rows = submit(
            fixture()?,
            |s| *s.pointer_mut(pointer).unwrap() = value,
            true,
        )?;
        assert_eq!(rows[1]["status"], status, "{pointer}");
    }
    let rows = submit(fixture()?, |_| {}, false)?;
    assert_eq!(rows[0]["status"], "missing");
    assert_eq!(rows[1]["status"], "unpaired");
    assert_eq!(
        submit(
            fixture()?,
            |s| s["phases"]["test"]["resources"] = json!({"unexpected":1}),
            true
        )?[1]["status"],
        "invalid"
    );
    Ok(())
}
#[test]
fn hardware_fields_are_validated() -> Result<()> {
    let dir = tempfile::tempdir()?;
    let receipt = dir.path().join("sample-1-github-hardware");
    fs::create_dir(&receipt)?;
    let pair: Pair = serde_json::from_value(matrix("hardware", &[], &[])?[0].clone())?;
    let row = fixture()?.remove(0);
    let job = json!({"name":"hardware-github","conclusion":"success","started_at":"2026-12-15T12:00:00Z","completed_at":"2026-12-15T12:00:20Z"});
    let mut sample = json!({"machine":row["sample"]["machine"],"metrics":{"probe_ms":42,"sha256_single_mib_s":3,"sha256_all_mib_s":8}});
    for status in ["success", "invalid"] {
        write_json(receipt.join("sample.json"), &sample)?;
        let result = collect::rows(
            &Catalog::load()?,
            std::slice::from_ref(&pair),
            std::slice::from_ref(&job),
            &row,
            dir.path(),
            &V::Null,
        )?;
        assert_eq!(result[0]["status"], status);
        sample["metrics"]["unexpected"] = json!(0);
    }
    Ok(())
}
#[test]
fn replay_collision_and_history() -> Result<()> {
    let dir = tempfile::tempdir()?;
    let root = dir.path();
    fs::copy("README.md", root.join("README.md"))?;
    let append = |rows: &[V]| -> Result<PathBuf> {
        let file = root.join("round.jsonl");
        fs::write(
            &file,
            rows.iter().map(V::to_string).collect::<Vec<_>>().join("\n"),
        )?;
        archive::append(root, &file)
    };
    let mut rows = fixture()?;
    let first = append(&rows)?;
    assert_eq!(append(&rows)?, first);
    rows[0]["duration_ms"] = json!(8000);
    assert!(append(&rows).is_err());
    for r in &mut rows {
        r["attempt"] = json!(2);
    }
    assert_ne!(append(&rows)?, first);
    for r in &mut rows {
        r["run_id"] = json!(99999999999_u64);
        r["status"] = json!("failure");
    }
    append(&rows)?;
    let cat = Catalog::load()?;
    let text = archive::rebuild(root, &cat, true)?;
    assert!(text.contains("2 rounds · 4 observations"));
    assert_eq!(
        read_json(root.join("data/latest.json"))?["series"][0]["median_ms"],
        8000
    );
    assert_eq!(text, archive::rebuild(root, &cat, true)?);
    for r in &mut rows {
        r["run_id"] = json!(100000000000_u64);
        r["methodology"] = json!(2);
    }
    append(&rows)?;
    archive::rebuild(root, &cat, true)?;
    assert_eq!(
        read_json(root.join("data/latest.json"))?["series"][0]["attempts"],
        1
    );
    Ok(())
}

#[test]
fn historical_costs_round_trip() -> Result<()> {
    for folder in ["data/runs", "data/experiments"] {
        for r in archive::ledger(Path::new(folder))? {
            if r["rate"].is_null() || r["duration_ms"].is_null() {
                continue;
            }
            let actual = plan::price(r.get("rate"), r["duration_ms"].as_u64())?.unwrap();
            assert_eq!(actual, r["estimated_list_usd"], "job {}", r["job_id"]);
        }
    }
    Ok(())
}

#[test]
fn routing_speeds_against_the_baseline() -> Result<()> {
    // The archive's routing.json: the baseline at 1, every profile with its speed, wait and failures.
    let r = read_json("data/routing.json")?;
    assert_eq!((r["schema"].as_u64(), r["baseline"].as_str()), (Some(1), Some(archive::BASELINE)));
    let profiles = r["profiles"].as_array().unwrap();
    let github = profiles.iter().find(|p| p["profile"] == archive::BASELINE).unwrap();
    assert_eq!(github["speed"], json!(1.0));
    for p in profiles {
        // (A profile none of whose runs counted, as one of the wrong size: no speed, said by its failures.)
        assert!(p["speed"].as_f64().is_some_and(|s| s > 0.0) || (p["speed"].is_null() && p["samples"] == 0 && p["failed"].as_u64() > Some(0)), "{p}");
        assert!(p["profile"] != "superci-modal" || p["failed"] == 0, "Modal's runs at the wrong size are not its failures: {p}");
        assert!(p["cpu_models"].is_array() && (p["threads_per_core"].is_null() || p["threads_per_core"].as_u64() > Some(0)), "{p}");
        assert!(p["attempts"].as_u64() >= p["samples"].as_u64());
        assert!(["x64", "arm64"].contains(&p["arch"].as_str().unwrap()));
    }
    Ok(())
}
#[test]
fn threads_per_core_are_read_from_the_kernels_sibling_lists() {
    use telemetry::siblings;
    assert_eq!(
        [siblings("0\n"), siblings("0,4"), siblings("0-1"), siblings("0-1,8-9")],
        [Some(1), Some(2), Some(2), Some(4)]
    );
    assert_eq!([siblings(""), siblings("x"), siblings("3-1")], [None, None, None]);
}
