//! Treat receipts as untrusted. Only the Actions API and reviewed plan supply job identity.
use super::*;
use plan::{Catalog, Pair, Profile};
use std::{collections::BTreeMap, env, io::Write};

fn number(n: &V) -> bool {
    n.as_f64()
        .is_some_and(|v| (0.0..9007199254740992.0).contains(&v))
}
fn integer(n: &V) -> bool {
    number(n) && n.is_u64()
}
fn receipt(path: &Path, hardware: bool, w: Option<&Workload>) -> Result<V> {
    let meta = path.symlink_metadata()?;
    ensure!(
        meta.is_file() && meta.len() <= 16384 && !path.parent().unwrap().is_symlink(),
        "Unexpected receipt"
    );
    let raw = read_json(path)?;
    let m = &raw["machine"];
    for field in ["arch", "kernel", "image", "cpu", "os"] {
        let text = string(m, field)?;
        ensure!(
            text.len() <= 160 && text.chars().all(|c| !c.is_control()),
            "Invalid machine description"
        );
    }
    ensure!(
        integer(&m["ram_mib"]) && integer(&m["free_mib"]) && number(&m["cores"]),
        "Invalid hardware"
    );
    let machine = pick(
        m,
        &[
            "arch", "kernel", "image", "cpu", "os", "ram_mib", "free_mib", "cores",
        ],
    );
    if hardware {
        let metrics = raw["metrics"].as_object().context("Missing metrics")?;
        ensure!(
            metrics.iter().all(|(k, v)| hardware::known(k) && number(v))
                && ["probe_ms", "sha256_single_mib_s", "sha256_all_mib_s"]
                    .iter()
                    .all(|k| metrics.contains_key(*k)),
            "Invalid metrics"
        );
        return Ok(json!({"machine":machine,"metrics":metrics}));
    }
    let work = w.context("Workload required")?;
    ensure!(
        integer(&raw["tests"]) && integer(&raw["cache_kib"]) && raw["restored"].is_boolean(),
        "Invalid counters"
    );
    ensure!(
        raw["lock"].is_null() || raw["lock"] == work.lock_sha256 || raw["lock"] == PREVIOUS_LOCK,
        "Unknown lock"
    );
    let mut phases = json!({});
    for (stage, p) in raw["phases"].as_object().context("Missing phases")? {
        ensure!(PHASES.contains(&stage.as_str()), "Unexpected phase");
        let counters = p.as_object().context("Invalid phase")?;
        let fields = [
            "user_s",
            "sys_s",
            "rss_kib",
            "blocks_in",
            "blocks_out",
            "major_faults",
            "minor_faults",
            "ms",
            "rx_bytes",
            "tx_bytes",
            "exit",
        ];
        ensure!(
            counters.len() == fields.len() + usize::from(counters.contains_key("resources")),
            "Unexpected phase counters"
        );
        for key in fields {
            let valid = match key {
                "user_s" | "sys_s" => number(&p[key]),
                "exit" => p[key].is_i64(),
                _ => integer(&p[key]),
            };
            ensure!(valid, "Invalid counter {key}");
        }
        if let Some(res) = p.get("resources") {
            ensure!(
                res.as_object().is_some_and(|o| o
                    .iter()
                    .all(|(k, v)| telemetry::COUNTERS.contains(&k.as_str()) && integer(v))),
                "Invalid resource counters"
            );
        }
        phases[stage] = p.clone();
    }
    Ok(
        json!({"machine":machine,"phases":phases,"lock":raw["lock"],"tests":raw["tests"],"cache_kib":raw["cache_kib"],"restored":raw["restored"]}),
    )
}
fn ms(start: &V, end: &V) -> Option<u64> {
    let delta = timestamp(end.as_str()?).ok()? - timestamp(start.as_str()?).ok()?;
    if delta < chrono::Duration::zero() {
        return None;
    }
    Some(delta.num_milliseconds() as u64)
}
fn matches_machine(sample: &V, p: &Profile) -> bool {
    let m = &sample["machine"];
    m["cores"].as_f64() == Some(p.cores as f64)
        && m["arch"] == p.arch
        && m["os"] == p.os
        && (p.threads_per_core.is_none()
            || m["threads_per_core"].is_null()
            || m["threads_per_core"].as_u64() == p.threads_per_core)
}
fn status<'a>(
    job: &'a V,
    s: &V,
    p: &Profile,
    work: &Workload,
    state: &str,
    seed: Option<&V>,
) -> &'a str {
    if job.is_null() {
        return "missing";
    }
    if job["conclusion"] != "success" {
        if job["conclusion"] == "failure"
            && matches!(state, "cross" | "prefix" | "warm" | "edit")
            && s["restored"] == false
            && s["phases"] == json!({})
            && seed.is_some_and(|v| v["state"] == "seed")
        {
            return "unverified-restore";
        }
        return job["conclusion"].as_str().unwrap_or("incomplete");
    }
    let lock = if state == "prefix" {
        PREVIOUS_LOCK
    } else {
        &work.lock_sha256
    };
    if s["lock"] != lock || s["tests"] == 0 {
        return "invalid";
    }
    if s["restored"] != RESTORES.contains(&state) {
        return "unverified-cache";
    }
    if PHASES.iter().any(|k| s["phases"][*k]["exit"] != 0) {
        return "invalid";
    }
    if !matches_machine(s, p) {
        return "size-mismatch";
    }
    if RESTORES.contains(&state)
        && !seed.is_some_and(|v| v["status"] == "success" && v["sample"]["tests"] == s["tests"])
    {
        return "unpaired";
    }
    if state == "disabled"
        && seed.is_some_and(|v| v["status"] == "success" && v["sample"]["tests"] != s["tests"])
    {
        return "unpaired";
    }
    "success"
}
fn steps(job: &V) -> V {
    let mut times = json!({});
    for step in job["steps"].as_array().into_iter().flatten() {
        if let Some(
            name @ ("Harness" | "Source" | "Toolchain" | "Restore" | "Save" | "Workload" | "Node"
            | "Pack" | "Upload" | "Download" | "Extract"),
        ) = step["name"].as_str()
            && step["conclusion"] != "skipped"
        {
            times[name] = json!(ms(&step["started_at"], &step["completed_at"]));
        }
    }
    times
}
pub fn rows(
    cat: &Catalog,
    pairs: &[Pair],
    jobs: &[V],
    run: &V,
    folder: &Path,
    sizes: &V,
) -> Result<Vec<V>> {
    let attempt = num(run, "attempt")?;
    let run_id = num(run, "run_id")?;
    let mut index = BTreeMap::new();
    for job in jobs {
        let name = string(job, "name")?.rsplit(" / ").next().unwrap();
        if name.starts_with("bench-") || name.starts_with("hardware-") {
            ensure!(index.insert(name, job).is_none(), "Ambiguous job {name}");
        }
    }
    let mut out: Vec<V> = vec![];
    for pair in pairs {
        let key = &pair.provider;
        let p = cat.profiles.get(key).context("Unknown profile")?;
        let project = &pair.project;
        let hardware = project == "hardware";
        let work = if hardware {
            None
        } else {
            Some(workload(project)?)
        };
        let states = if hardware {
            vec![String::new()]
        } else {
            pair.states
                .clone()
                .unwrap_or_else(|| cat.suite.cache_states.clone())
        };
        let base = if pair.source.is_some() { 0 } else { out.len() };
        for state in states {
            ensure!(hardware || valid_key(&state), "Invalid state");
            let (name, suffix) = if hardware {
                (format!("hardware-{key}"), format!("{key}-hardware"))
            } else {
                let suffix = format!("{key}-{project}-{state}");
                (format!("bench-{suffix}"), suffix)
            };
            let job = index.get(name.as_str()).copied().unwrap_or(&V::Null);
            let start = &job["started_at"];
            let duration = ms(start, &job["completed_at"]);
            let at = string(run, "at")?;
            let when = if hardware {
                at
            } else {
                start.as_str().unwrap_or(at)
            };
            let rate = p.rate(when.get(..10).context("Invalid start time")?);
            let path = folder.join(format!("sample-{attempt}-{suffix}/sample.json"));
            let sample = if hardware && job["conclusion"] != "success" {
                V::Null
            } else {
                match receipt(&path, hardware, work.as_ref()) {
                    Ok(v) => v,
                    Err(e) => {
                        eprintln!("{name}: {e}");
                        V::Null
                    }
                }
            };
            let mut row = json!({"run_id":run_id,"attempt":attempt,"harness":run["harness"],"at":at,
                "registry":plan::REGISTRY,"provider":p.provider,"profile":key,"label":p.label,"cores":p.cores,"ram_gib":p.ram_gib,
                "job_id":job["id"],"started_at":start,"queue_ms":ms(&job["created_at"],start),"duration_ms":duration,
                "rate":rate,"estimated_list_usd":plan::price(rate.as_ref(),duration)?,"reserved_units":p.reservation(pair.timeout+1)?});
            let mut outcome;
            if let Some(work) = &work {
                outcome = status(job, &sample, p, work, &state, out.get(base));
                row["schema"] = json!(1);
                row["methodology"] = json!(cat.suite.version);
                row["project"] = json!(project);
                row["revision"] = json!(work.sha);
                row["workload_version"] = json!(work.version);
                row["state"] = json!(state);
                row["cache_action"] = json!("actions/cache");
                row["job_url"] = job["html_url"].clone();
                row["steps_ms"] = steps(job);
                if let Some(src) = &pair.source {
                    row["experiment"] = json!("cache");
                    row["version"] = json!(1);
                    row["source_profile"] = json!(src);
                    row["cache_action"] = json!(match state.as_str() {
                        "disabled" => "none",
                        "shared" => "actions/artifact",
                        "seed" if pair.shared => "actions/cache+artifact",
                        _ => "actions/cache",
                    });
                    let cache_key = format!("sci-{run_id}-{attempt}-{src}-{project}");
                    row["github_cache_bytes"] = V::Null;
                    if !matches!(state.as_str(), "disabled" | "shared")
                        && let Some(item) = sizes["actions_caches"]
                            .as_array()
                            .into_iter()
                            .flatten()
                            .find(|r| r["key"] == cache_key && integer(&r["size_in_bytes"]))
                    {
                        row["github_cache_bytes"] = item["size_in_bytes"].clone();
                    }
                }
            } else {
                row["experiment"] = json!("hardware");
                row["version"] = json!(1);
                row["probe_revision"] = json!(2);
                outcome = job["conclusion"].as_str().unwrap_or("missing");
                if outcome == "success" {
                    if sample.is_null() || duration == Some(0) {
                        outcome = "invalid"
                    } else if !matches_machine(&sample, p) {
                        outcome = "size-mismatch"
                    }
                }
            }
            if outcome == "success" && duration.is_none() {
                outcome = "invalid"
            }
            row["status"] = json!(outcome);
            row["sample"] = sample;
            out.push(row);
        }
    }
    ensure!(!out.is_empty(), "No observations");
    Ok(out)
}
pub fn collect(cat: &Catalog) -> Result<()> {
    let at = timestamp(&env::var("ROUND_AT")?)?.to_rfc3339_opts(chrono::SecondsFormat::Secs, true);
    let id = env::var("GITHUB_RUN_ID")?.parse::<u64>()?;
    let attempt = env::var("GITHUB_RUN_ATTEMPT")?.parse::<u64>()?;
    let run = json!({"run_id":id,"attempt":attempt,"harness":env::var("GITHUB_SHA")?,"at":at});
    let pairs = serde_json::from_str::<Vec<Pair>>(&env::var("PAIRS")?)?;
    let mut jobs = vec![];
    for page in read_json("jobs.json")?
        .as_array()
        .context("Invalid jobs pages")?
    {
        jobs.extend_from_slice(page["jobs"].as_array().context("Missing jobs")?);
    }
    let sizes = if Path::new("sizes.json").exists() {
        read_json("sizes.json")?
    } else {
        V::Null
    };
    let rows = rows(cat, &pairs, &jobs, &run, Path::new("receipts"), &sizes)?;
    let mut bytes = vec![];
    for row in &rows {
        serde_json::to_writer(&mut bytes, row)?;
        bytes.push(b'\n');
        println!(
            "{} {} {}",
            string(row, "profile")?,
            row["state"].as_str().unwrap_or("hardware"),
            string(row, "status")?
        );
    }
    fs::write("round.jsonl", &bytes)?;
    if rows[0].get("experiment").is_some() {
        fs::create_dir_all("data/experiments")?;
        fs::File::create_new(format!(
            "data/experiments/{}-{id}-{attempt}.jsonl",
            at.replace(':', "-")
        ))?
        .write_all(&bytes)?;
    }
    Ok(())
}
