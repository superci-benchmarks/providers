//! Rebuild public views from immutable attempts.
use super::*;
use std::collections::{BTreeMap, BTreeSet};
use std::fmt::Write as _;
use std::io::Write;
const BEGIN: &str = "<!-- results:start -->";
const END: &str = "<!-- results:end -->";
pub fn lines(path: &Path) -> Result<Vec<V>> {
    fs::read_to_string(path)?
        .lines()
        .map(|line| serde_json::from_str(line).with_context(|| path.display().to_string()))
        .collect()
}
pub fn ledger(dir: &Path) -> Result<Vec<V>> {
    let mut files = vec![];
    if dir.try_exists()? {
        for entry in fs::read_dir(dir)? {
            let path = entry?.path();
            if path.extension().is_some_and(|s| s == "jsonl") {
                files.push(path);
            }
        }
    }
    files.sort();
    let mut out = vec![];
    for file in files {
        out.extend(lines(&file)?);
    }
    Ok(out)
}
pub fn append(root: &Path, path: &Path) -> Result<PathBuf> {
    let rows = lines(path)?;
    let first = rows.first().context("Empty round")?;
    let run = num(first, "run_id")?;
    let attempt = num(first, "attempt")?;
    let at = timestamp(string(first, "at")?)?.format("%Y-%m-%dT%H-%M-%SZ");
    let mut names = BTreeSet::new();
    for row in &rows {
        ensure!(
            row["at"] == first["at"] && row["run_id"] == run && row["attempt"] == attempt,
            "Mixed attempts"
        );
        ensure!(
            row.get("experiment").is_none(),
            "Experiments belong in data/experiments"
        );
        let p = string(row, "profile")?;
        ensure!(
            valid_key(p) && names.insert((p, string(row, "project")?, string(row, "state")?)),
            "Invalid or duplicate sample"
        );
    }
    let dir = root.join("data/runs");
    fs::create_dir_all(&dir)?;
    let mut target = dir.join(format!("{at}.jsonl"));
    if target.exists() {
        let prev = lines(&target)?;
        if prev == rows {
            return Ok(target);
        }
        ensure!(
            !prev
                .iter()
                .any(|r| r["run_id"] == run && r["attempt"] == attempt),
            "Cannot replace an archived attempt"
        );
        target = dir.join(format!("{at}-{run}-{attempt}.jsonl"));
    }
    if target.exists() {
        ensure!(
            lines(&target)? == rows,
            "Cannot replace an archived attempt"
        );
    } else {
        let bytes = fs::read(path)?;
        fs::File::create_new(&target)?.write_all(&bytes)?;
    }
    Ok(target)
}
fn median(mut times: Vec<u64>) -> V {
    times.sort_unstable();
    let i = times.len() / 2;
    if times.is_empty() {
        V::Null
    } else if times.len().is_multiple_of(2) {
        json!((times[i - 1] as f64 + times[i] as f64) / 2.)
    } else {
        json!(times[i])
    }
}
/// The baseline profile speeds are measured against.
pub const BASELINE: &str = "github";
/// How many of a series' latest comparable attempts its numbers come from.
const RECENT: usize = 20;

/// What SuperCI's router reads (built into each release): for each profile, how fast it ran the standard workloads
/// against the baseline (the geometric mean, over the workloads and cache states both ran, of the baseline's median
/// time over its own), how much its times spread (the median of each series' standard deviation of log time), its
/// median wait for a machine, and how many of its recent attempts failed.
fn routing(rows: &[&V], cat: &plan::Catalog) -> Result<V> {
    // (Each profile's recent attempts, by workload and cache state, its newest last.)
    let mut series: BTreeMap<&str, BTreeMap<(&str, &str), Vec<&V>>> = BTreeMap::new();
    // (A run on a machine of another size measured something else than its profile: not its row's, nor a failure.)
    for &r in rows.iter().filter(|r| r["status"] != "size-mismatch") {
        series
            .entry(string(r, "profile")?)
            .or_default()
            .entry((string(r, "project")?, string(r, "state")?))
            .or_default()
            .push(r);
    }
    fn recent<'a>(all: &[&'a V]) -> Vec<&'a V> {
        let last = all.last().unwrap();
        all.iter()
            .rev()
            .filter(|r| {
                r["workload_version"] == last["workload_version"]
                    && r["methodology"] == last["methodology"]
            })
            .take(RECENT)
            .copied()
            .collect()
    }
    let times = |rs: &[&V]| -> Vec<f64> {
        rs.iter()
            .filter(|r| r["status"] == "success")
            .filter_map(|r| r["duration_ms"].as_u64())
            .map(|ms| ms as f64)
            .collect()
    };
    let mid = |mut v: Vec<f64>| -> Option<f64> {
        v.sort_by(f64::total_cmp);
        let n = v.len();
        (n > 0).then(|| {
            if n % 2 == 0 {
                (v[n / 2 - 1] + v[n / 2]) / 2.
            } else {
                v[n / 2]
            }
        })
    };
    let base: BTreeMap<(&str, &str), f64> = series
        .get(BASELINE)
        .into_iter()
        .flatten()
        .filter_map(|(k, all)| Some((*k, mid(times(&recent(all)))?)))
        .collect();
    let mut profiles = vec![];
    for (profile, by) in &series {
        let Some(spec) = cat.profiles.get(*profile) else {
            continue;
        };
        let (mut logs, mut spreads, mut waits, mut samples, mut failed, mut attempts) =
            (vec![], vec![], vec![], 0, 0, 0);
        // (The processors its recent runs had, as they said them: a cloud's row may get any of several.)
        let (mut models, mut threads) = (BTreeSet::new(), BTreeSet::new());
        for (k, all) in by {
            let rs = recent(all);
            let t = times(&rs);
            attempts += rs.len();
            for r in &rs {
                let m = &r["sample"]["machine"];
                if let Some(c) = m["cpu"].as_str().filter(|c| *c != "unknown") {
                    models.insert(c.to_string());
                }
                if let Some(t) = m["threads_per_core"].as_u64() {
                    threads.insert(t);
                }
            }
            failed += rs.iter().filter(|r| r["status"] != "success").count();
            samples += t.len();
            waits.extend(
                rs.iter()
                    .filter_map(|r| r["queue_ms"].as_u64())
                    .map(|ms| ms as f64),
            );
            if t.len() > 1 {
                let ln: Vec<f64> = t.iter().map(|x| x.ln()).collect();
                let mean = ln.iter().sum::<f64>() / ln.len() as f64;
                spreads.push(
                    (ln.iter().map(|x| (x - mean).powi(2)).sum::<f64>() / (ln.len() - 1) as f64)
                        .sqrt(),
                );
            }
            if let (Some(b), Some(m)) = (base.get(k), mid(t)) {
                logs.push((b / m).ln())
            }
        }
        let round = |x: f64, places: i32| {
            let f = 10f64.powi(places);
            (x * f).round() / f
        };
        let arch = if spec.arch == "aarch64" {
            "arm64"
        } else {
            "x64"
        };
        profiles.push(json!({
            "profile": profile, "provider": spec.provider, "label": spec.label, "cores": spec.cores, "ram_gib": spec.ram_gib, "arch": arch,
            "speed": (!logs.is_empty()).then(|| round((logs.iter().sum::<f64>() / logs.len() as f64).exp(), 3)),
            "workloads": logs.len(), "spread": mid(spreads).map(|s| round(s, 3)), "samples": samples,
            "queue_ms": mid(waits).map(|w| w.round() as u64), "failed": failed, "attempts": attempts,
            "cpu_models": models, "threads_per_core": (threads.len() == 1).then(|| threads.first().copied()).flatten(),
        }));
    }
    let at = rows
        .iter()
        .filter_map(|r| r["at"].as_str())
        .max()
        .unwrap_or_default();
    Ok(json!({"schema": 1, "at": at, "baseline": BASELINE, "recent": RECENT, "profiles": profiles}))
}
fn summarize(rows: &[&V]) -> Result<V> {
    const ID: &[&str] = &[
        "profile",
        "provider",
        "label",
        "cores",
        "ram_gib",
        "project",
        "revision",
        "workload_version",
        "methodology",
        "state",
    ];
    let mut groups = BTreeMap::new();
    for &r in rows {
        groups
            .entry((
                string(r, "profile")?,
                string(r, "project")?,
                string(r, "state")?,
            ))
            .or_insert_with(Vec::new)
            .push(r);
    }
    let mut series = vec![];
    for group in groups.values() {
        let last = group.last().unwrap();
        let mut item = pick(last, ID);
        let current = group
            .iter()
            .rev()
            .filter(|r| ID.iter().all(|k| r[*k] == last[*k]))
            .take(20)
            .collect::<Vec<_>>();
        let times = current
            .iter()
            .filter(|r| r["status"] == "success")
            .map(|r| num(r, "duration_ms"))
            .collect::<Result<Vec<_>>>()?;
        let ok = last["status"] == "success";
        item["at"] = last["at"].clone();
        item["status"] = last["status"].clone();
        item["url"] = last["job_url"].clone();
        item["successful"] = json!(times.len());
        item["attempts"] = json!(current.len());
        item["median_ms"] = median(times);
        item["latest_ms"] = if ok {
            last["duration_ms"].clone()
        } else {
            V::Null
        };
        item["latest_list_usd"] = if ok {
            last["estimated_list_usd"].clone()
        } else {
            V::Null
        };
        series.push(item);
    }
    let rounds = rows
        .iter()
        .map(|r| num(r, "run_id"))
        .collect::<Result<BTreeSet<_>>>()?
        .len();
    let mut summary = json!({"schema":1,"at":null,"url":null,"observations":rows.len(),"rounds":rounds,"series":series});
    if let Some(last) = rows.last() {
        summary["at"] = last["at"].clone();
        // (Its run where it ran: a round of SuperCI's own rows runs in a repository its control plane serves.)
        let run = last["job_url"]
            .as_str()
            .and_then(|u| u.split_once("/job/"))
            .map(|(run, _)| run.to_string())
            .unwrap_or_else(|| {
                format!(
                    "https://github.com/superci-benchmarks/providers/actions/runs/{}",
                    last["run_id"]
                )
            });
        summary["url"] = json!(format!("{run}/attempts/{}", last["attempt"]));
    }
    Ok(summary)
}
fn seconds(v: &V) -> String {
    v.as_f64()
        .map(|n| format!("{}s", n / 1000.))
        .unwrap_or_else(|| "—".into())
}
fn table(summary: &V, cat: &plan::Catalog) -> Result<String> {
    let mut rows = summary["series"]
        .as_array()
        .context("No series")?
        .iter()
        .collect::<Vec<_>>();
    if rows.is_empty() {
        return Ok(
            "**Awaiting the first public round.** Local checks are kept out of this table.".into(),
        );
    }
    let stamp = timestamp(string(summary, "at")?)?.format("%Y-%m-%d %H:%M UTC");
    let n = num(summary, "rounds")?;
    let mut text = format!(
        "[Latest round · {stamp}]({}) · {n} round{} · {} observations\n\n| Project | Provider | Cache | Latest job | Median | Est. cost | Passed |\n| --- | --- | --- | ---: | ---: | ---: | ---: |",
        string(summary, "url")?,
        if n == 1 { "" } else { "s" },
        summary["observations"]
    );
    rows.sort_by_key(|s| {
        (
            s["project"].as_str(),
            s["state"].as_str(),
            std::cmp::Reverse(s["cores"].as_u64()),
            s["profile"].as_str(),
        )
    });
    for s in rows {
        let name = string(s, "profile")?;
        let vendor = cat.profiles.get(name).map_or(name, |p| p.name.as_str());
        let project = match string(s, "project")? {
            "vue" => "Vue",
            p => p,
        };
        let state = match string(s, "state")? {
            "cold" => "Cold",
            "warm" => "Warm",
            other => other,
        };
        let mut latest = if s["latest_ms"].is_null() {
            string(s, "status")?.to_owned()
        } else {
            seconds(&s["latest_ms"])
        };
        if let Some(url) = s["url"].as_str() {
            latest = format!("[{latest}]({url})");
        }
        let price = if let Some(v) = s["latest_list_usd"].as_str() {
            format!("{}{:.6}", '$', v.parse::<f64>()?)
                .trim_end_matches('0')
                .trim_end_matches('.')
                .to_string()
        } else {
            "—".to_string()
        };
        write!(
            text,
            "\n| {project} | {vendor} · {} vCPU | {state} | {latest} | {} | {price} | {}/{} |",
            s["cores"],
            seconds(&s["median_ms"]),
            s["successful"],
            s["attempts"]
        )?;
    }
    Ok(text)
}
pub fn rebuild(root: &Path, cat: &plan::Catalog, write: bool) -> Result<String> {
    let all = ledger(&root.join("data/runs"))?;
    let mut unique = BTreeMap::new();
    for (index, row) in all.iter().enumerate() {
        let k = (
            num(row, "run_id")?,
            string(row, "profile")?,
            string(row, "project")?,
            string(row, "state")?,
        );
        let previous = unique.entry(k).or_insert(index);
        if num(row, "attempt")? > num(&all[*previous], "attempt")? {
            *previous = index;
        }
    }
    // Preserve job order inside an attempt.
    let mut indices = unique.into_values().collect::<Vec<_>>();
    indices.sort_by_key(|&i| {
        let r = &all[i];
        (
            r["at"].as_str(),
            r["run_id"].as_u64(),
            r["attempt"].as_u64(),
            i,
        )
    });
    let rows = indices.into_iter().map(|i| &all[i]).collect::<Vec<_>>();
    let summary = summarize(&rows)?;
    let output = table(&summary, cat)?;
    if !write {
        return Ok(output);
    }
    let readme = root.join("README.md");
    let contents = fs::read_to_string(&readme)?;
    let (before, tail) = contents.split_once(BEGIN).context("Missing start marker")?;
    let (_, after) = tail.split_once(END).context("Missing end marker")?;
    let mut history = BTreeMap::new();
    for r in &rows {
        let p = string(r, "profile")?;
        ensure!(valid_key(p), "Invalid profile");
        history.entry(p).or_insert_with(Vec::new).push(pick(
            r,
            &[
                "at",
                "run_id",
                "attempt",
                "project",
                "revision",
                "workload_version",
                "methodology",
                "label",
                "state",
                "status",
                "queue_ms",
                "duration_ms",
                "estimated_list_usd",
                "job_url",
            ],
        ));
    }
    let dest = root.join("data/history");
    fs::create_dir_all(&dest)?;
    for (p, items) in history {
        write_json(dest.join(format!("{p}.json")), &V::Array(items))?;
    }
    write_json(root.join("data/latest.json"), &summary)?;
    write_json(root.join("data/routing.json"), &routing(&rows, cat)?)?;
    fs::write(readme, format!("{before}{BEGIN}\n{output}\n{END}{after}"))?;
    Ok(output)
}
