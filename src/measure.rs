use super::*;
use std::{
    io::{Read, Seek, Write},
    os::unix::process::ExitStatusExt,
    process::Command,
    time::Instant,
};

fn execute(cmd: &mut Command) -> Result<()> {
    let status = cmd
        .status()
        .with_context(|| format!("Starting {:?}", cmd.get_program()))?;
    ensure!(
        status.success(),
        "{:?} exited with {status}",
        cmd.get_program()
    );
    Ok(())
}
fn stdout(cmd: &mut Command) -> Result<String> {
    let out = cmd
        .output()
        .with_context(|| format!("Starting {:?}", cmd.get_program()))?;
    ensure!(
        out.status.success(),
        "{:?}: {}",
        cmd.get_program(),
        String::from_utf8_lossy(&out.stderr)
    );
    Ok(String::from_utf8(out.stdout)?.trim().to_string())
}
fn secs(tv: libc::timeval) -> f64 {
    (tv.tv_sec as f64 * 1000.0 + tv.tv_usec as f64 / 1000.0).round() / 1000.0
}
fn phase(cmd: &mut Command) -> Result<(V, String)> {
    let mut log = tempfile::tempfile()?;
    cmd.stdout(log.try_clone()?).stderr(log.try_clone()?);
    let ((mut p, before, after), resources) = telemetry::observe(|| {
        let before = telemetry::traffic();
        let start = Instant::now();
        let child = cmd.spawn().context("Starting workload")?;
        let mut status = 0;
        let mut usage = std::mem::MaybeUninit::uninit();
        loop {
            // SAFETY: this is our own child. wait4 fills status and usage when the child exits.
            if unsafe { libc::wait4(child.id() as _, &mut status, 0, usage.as_mut_ptr()) } >= 0 {
                break;
            }
            let e = std::io::Error::last_os_error();
            if e.kind() != std::io::ErrorKind::Interrupted {
                return Err(e.into());
            }
        }
        let ms = (start.elapsed().as_secs_f64() * 1000.).round() as u64;
        let after = telemetry::traffic();
        // SAFETY: wait4 completed successfully above.
        let u = unsafe { usage.assume_init() };
        let result = std::process::ExitStatus::from_raw(status);
        let code = result
            .code()
            .unwrap_or_else(|| -result.signal().unwrap_or(1));
        let rss = if cfg!(target_os = "macos") {
            u.ru_maxrss / 1024
        } else {
            u.ru_maxrss
        };
        Ok((
            json!({"user_s":secs(u.ru_utime),"sys_s":secs(u.ru_stime),"rss_kib":rss,
            "blocks_in":u.ru_inblock,"blocks_out":u.ru_oublock,"major_faults":u.ru_majflt,"minor_faults":u.ru_minflt,
            "ms":ms,"exit":code}),
            before,
            after,
        ))
    })?;
    p["resources"] = resources;
    for (i, key) in ["rx_bytes", "tx_bytes"].iter().enumerate() {
        p[*key] = json!(before.zip(after).map(|(a, b)| b[i].saturating_sub(a[i])));
    }
    log.rewind()?;
    let mut buf = Vec::new();
    log.read_to_end(&mut buf)?;
    Ok((p, String::from_utf8_lossy(&buf).into_owned()))
}
fn test_count(key: &str, log: &str) -> Result<u64> {
    if key == "vue" {
        return read_json("tests.json")?["numPassedTests"]
            .as_u64()
            .context("Missing Vue results");
    }
    Ok(log
        .lines()
        .filter_map(|line| {
            line.strip_prefix("test result: ok. ")?
                .split_once(" passed")?
                .0
                .parse::<u64>()
                .ok()
        })
        .sum())
}
fn run(work: &Workload, key: &str, state: &str, id: &str, record: &mut V) -> Result<()> {
    let source = Path::new("source");
    let payload = std::env::current_dir()?.join("payload");
    let marker = payload.join("completed");
    if RESTORES.contains(&state) {
        ensure!(
            std::env::var("CACHE_HIT").as_deref() == Ok("true")
                && !id.is_empty()
                && fs::read_to_string(&marker).is_ok_and(|s| s.trim() == id),
            "Missing or incomplete paired cache"
        );
        record["restored"] = json!(true);
    } else {
        ensure!(
            matches!(state, "cold" | "disabled" | "seed") && !payload.exists(),
            "Cold run requires an empty workspace"
        );
        fs::create_dir(&payload)?;
    }
    ensure!(
        stdout(
            Command::new("git")
                .args(["rev-parse", "HEAD"])
                .current_dir(source)
        )? == work.sha,
        "Wrong checkout"
    );
    let lock = source.join(&work.lock);
    record["lock"] = json!(digest(&lock)?);
    ensure!(record["lock"] == work.lock_sha256, "Unexpected lockfile");
    if state == "prefix" {
        ensure!(key == "vue", "Vue only");
        let mut patch = tempfile::NamedTempFile::new()?;
        patch.write_all(include_bytes!("../workloads/vue/previous-lock.patch"))?;
        execute(
            Command::new("patch")
                .args(["--batch", "-p0", "-i"])
                .arg(patch.path())
                .current_dir(source),
        )?;
        record["lock"] = json!(digest(&lock)?);
        ensure!(
            record["lock"] == PREVIOUS_LOCK,
            "Unexpected dependency variant"
        );
    }
    if state == "edit" {
        let file = if key == "vue" {
            "packages/vue/src/index.ts"
        } else {
            "crates/core/main.rs"
        };
        fs::OpenOptions::new()
            .append(true)
            .open(source.join(file))?
            .write_all(b"\n// SuperCI incremental build fixture\n")?;
    }
    let mut host = "";
    let version;
    if let Some(rust) = &work.rust {
        version = stdout(Command::new("rustc").arg("-vV"))?;
        ensure!(
            version.split_whitespace().nth(1) == Some(rust.as_str()),
            "Expected Rust {rust}"
        );
        host = version
            .lines()
            .find_map(|s| s.strip_prefix("host: "))
            .context("Missing host")?;
    } else {
        for (tool, expected) in [("node", &work.node), ("pnpm", &work.pnpm)] {
            let expected = expected.as_deref().context("Missing tool version")?;
            let actual = stdout(Command::new(tool).arg("--version"))?;
            ensure!(
                actual.trim_start_matches('v') == expected,
                "Expected {tool} {expected}, found {actual}"
            );
        }
    }
    for (name, args) in PHASES
        .into_iter()
        .zip([&work.install, &work.build, &work.test])
    {
        let mut cmd = Command::new(&args[0]);
        cmd.args(args[1..].iter().map(|s| s.replace("{host}", host)))
            .current_dir(source);
        if work.rust.is_some() {
            cmd.env("CARGO_HOME", payload.join("cargo"))
                .env("CARGO_TARGET_DIR", payload.join("target"));
        }
        let (p, log) = phase(&mut cmd)?;
        println!("{name} {} ms", p["ms"]);
        record["phases"][name] = p;
        if record["phases"][name]["exit"] != 0 {
            let tail = log.chars().rev().take(4000).collect::<Vec<_>>();
            anyhow::bail!(
                "Failed at {name}\n{}",
                tail.into_iter().rev().collect::<String>()
            )
        }
        if name == "test" {
            let n = test_count(key, &log)?;
            ensure!(n > 0, "Missing test results");
            record["tests"] = json!(n);
        }
    }
    ensure!(record["lock"] == digest(&lock)?, "Lockfile changed");
    record["cache_kib"] = json!(
        stdout(Command::new("du").arg("-sk").arg(payload))?
            .split_whitespace()
            .next()
            .context("No disk usage")?
            .parse::<u64>()?
    );
    fs::write(marker, id)?;
    Ok(())
}
pub fn ci(key: &str, state: &str, id: &str) -> Result<()> {
    let mut record = json!({"machine":telemetry::machine()?,"phases":{},"restored":false,"tests":0,"cache_kib":0});
    let result = run(&workload(key)?, key, state, id, &mut record);
    write_json("sample.json", &record)?;
    result
}
pub fn local(key: &str, cache: bool) -> Result<()> {
    let w = workload(key)?;
    let temp = tempfile::Builder::new().prefix("superci-").tempdir()?;
    let base = temp.path();
    let id = base.file_name().unwrap().to_string_lossy();
    let mut states = if cache {
        vec!["seed", "disabled", "warm", "edit"]
    } else {
        vec!["cold", "warm"]
    };
    if cache && key == "vue" {
        states.push("prefix")
    }
    let seed = base.join(states[0]);
    let mut samples = json!({});
    let mut count = None;
    for state in states {
        println!("{key} · {state}");
        let dir = base.join(state);
        fs::create_dir(&dir)?;
        let git = || {
            let mut cmd = Command::new("git");
            cmd.args(["-c", "advice.detachedHead=false"])
                .current_dir(&dir);
            cmd
        };
        if dir == seed {
            execute(git().args(["init", "--quiet", "source"]))?;
            execute(git().args([
                "-C",
                "source",
                "fetch",
                "--quiet",
                "--depth=1",
                "--no-tags",
                &format!("https://github.com/{}.git", w.repository),
                &w.sha,
            ]))?;
            execute(git().args([
                "-C",
                "source",
                "checkout",
                "--quiet",
                "--detach",
                "FETCH_HEAD",
            ]))?;
        } else {
            execute(
                git()
                    .args(["clone", "--quiet", "--no-local"])
                    .arg(seed.join("source"))
                    .arg("source"),
            )?;
        }
        let restore = RESTORES.contains(&state);
        if restore {
            execute(
                Command::new("cp")
                    .arg("-RP")
                    .arg(seed.join("payload"))
                    .arg(dir.join("payload")),
            )?;
        }
        execute(
            Command::new(std::env::current_exe()?)
                .args(["measure", key, state, &id])
                .current_dir(&dir)
                .env("CI", "true")
                .env("PUPPETEER_SKIP_DOWNLOAD", "true")
                .env("CACHE_HIT", restore.to_string()),
        )?;
        let sample = read_json(dir.join("sample.json"))?;
        let n = sample["tests"].as_u64().context("Missing test count")?;
        ensure!(*count.get_or_insert(n) == n, "Test count changed");
        samples[state] = sample;
        if dir != seed {
            fs::remove_dir_all(dir)?;
        }
    }
    fs::create_dir_all(".local")?;
    let path = format!(".local/{key}-{id}.json");
    write_json(
        &path,
        &json!({"project":key,"revision":w.sha,"execution":"native","concurrency":1,"cache":"local-copy","samples":samples}),
    )?;
    println!("{} tests passed per job. Saved {path}", count.unwrap());
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn actual_child_exit_and_counters() -> Result<()> {
        let (p, log) = phase(Command::new("sh").args([
            "-c",
            "echo 'test result: ok. 21 passed'; echo 'test result: ok. 3 passed'; exit 7",
        ]))?;
        assert_eq!(p["exit"], 7);
        assert!(p["resources"]["samples"].as_u64().unwrap() >= 2);
        assert_eq!(test_count("ripgrep", &log)?, 24);
        Ok(())
    }
}
