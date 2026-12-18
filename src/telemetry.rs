//! Aggregate counters only. Never export process names, paths or environment.
use super::*;
use std::{collections::BTreeMap, process::Command, sync::mpsc, thread, time::Duration};

pub const COUNTERS: &[&str] = &[
    "samples",
    "observer_cpu_us",
    "cpu_usage_us",
    "throttled_us",
    "throttled_periods",
    "oom_kills",
    "cpu_stall_us",
    "io_stall_us",
    "memory_stall_us",
    "memory_start_kib",
    "memory_peak_kib",
    "anon_peak_kib",
    "swap_peak_kib",
    "disk_growth_kib",
    "disk_free_min_kib",
    "read_bytes",
    "write_bytes",
    "read_ops",
    "write_ops",
    "vm_available_min_kib",
];
type Stats = BTreeMap<&'static str, u64>;
fn read(p: impl AsRef<Path>) -> String {
    fs::read_to_string(p).unwrap_or_default()
}
fn group() -> PathBuf {
    let base = PathBuf::from("/sys/fs/cgroup");
    for line in read("/proc/self/cgroup").lines() {
        if let Some(rel) = line.strip_prefix("0::") {
            let path = base.join(rel.trim_start_matches('/'));
            if !rel.contains("..") && path.join("cpu.stat").is_file() {
                return path;
            }
        }
    }
    base
}
fn free() -> Option<u64> {
    let mut stat = std::mem::MaybeUninit::uninit();
    // SAFETY: statvfs initializes the provided buffer on success.
    let s = unsafe {
        if libc::statvfs(c".".as_ptr(), stat.as_mut_ptr()) != 0 {
            return None;
        }
        stat.assume_init()
    };
    Some((s.f_bavail as u128 * s.f_frsize as u128 / 1024) as u64)
}
fn output(cmd: &str, args: &[&str]) -> Result<String> {
    let o = Command::new(cmd).args(args).output()?;
    ensure!(o.status.success(), "{cmd} failed");
    Ok(String::from_utf8(o.stdout)?.trim().to_owned())
}
fn field<'a>(s: &'a str, key: &str) -> Option<&'a str> {
    s.lines().find_map(|l| l.strip_prefix(key).map(str::trim))
}
pub fn machine() -> Result<V> {
    let mut m = json!({"arch":std::env::consts::ARCH,"kernel":output("uname",&["-r"])?,
        "image":std::env::var("ImageVersion").unwrap_or_else(|_|"unknown".into()),
        "free_mib":free().context("Missing disk counters")?/1024});
    if cfg!(target_os = "macos") {
        let sys = |name: &str| output("sysctl", &["-n", name]);
        m["os"] = json!(format!(
            "macos-{}",
            output("sw_vers", &["-productVersion"])?
        ));
        m["model"] = json!(sys("hw.model")?);
        m["cpu"] = json!(sys("machdep.cpu.brand_string")?);
        m["cores"] = json!(sys("hw.logicalcpu")?.parse::<u64>()?);
        if let (Ok(l), Ok(p)) = (sys("hw.logicalcpu"), sys("hw.physicalcpu"))
            && let (Ok(l), Ok(p)) = (l.parse::<u64>(), p.parse::<u64>())
            && p > 0
        {
            m["threads_per_core"] = json!(l / p);
        }
        m["ram_mib"] = json!(sys("hw.memsize")?.parse::<u64>()? / 1048576);
    } else {
        let root = group();
        let os = read("/etc/os-release");
        let value = |k| field(&os, k).unwrap_or("unknown").trim_matches('"');
        m["os"] = json!(format!("{}-{}", value("ID="), value("VERSION_ID=")));
        let cpu = read("/proc/cpuinfo");
        m["cpu"] = json!(
            field(&cpu, "model name")
                .and_then(|v| v.split_once(':'))
                .map(|(_, v)| v.trim())
                .unwrap_or("unknown")
                .chars()
                .take(100)
                .collect::<String>()
        );
        let mut cores = thread::available_parallelism()?.get() as f64;
        let quota = read(root.join("cpu.max"));
        if let Some((a, b)) = quota.trim().split_once(' ')
            && a != "max"
        {
            cores = cores.min(a.parse::<f64>()? / b.parse::<f64>()?);
        }
        m["cores"] = if cores.fract() == 0.0 {
            json!(cores as u64)
        } else {
            json!(cores)
        };
        let ram = field(&read("/proc/meminfo"), "MemTotal:")
            .and_then(|s| s.split_whitespace().next())
            .context("Missing MemTotal")?
            .parse::<u64>()?
            / 1024;
        let limit = read(root.join("memory.max"))
            .trim()
            .parse::<u64>()
            .unwrap_or(u64::MAX);
        m["ram_mib"] = json!(ram.min(limit / 1048576));
        // Threads a physical core gives, as the kernel says them (none said: not known here).
        if let Some(n) = siblings(&read("/sys/devices/system/cpu/cpu0/topology/thread_siblings_list")) {
            m["threads_per_core"] = json!(n);
        }
    }
    Ok(m)
}

/// How many CPUs a sibling list names (`0`, `0,4`, `0-1`): none when it is empty or unread.
pub fn siblings(list: &str) -> Option<u64> {
    let mut n = 0;
    for part in list.trim().split(',').filter(|p| !p.is_empty()) {
        n += match part.split_once('-') {
            Some((a, b)) => b.parse::<u64>().ok()?.checked_sub(a.parse::<u64>().ok()?)? + 1,
            None => part.parse::<u64>().map(|_| 1).ok()?,
        };
    }
    (n > 0).then_some(n)
}

pub fn traffic() -> Option<[u64; 2]> {
    read("/proc/net/dev")
        .lines()
        .filter_map(|line| {
            let (iface, values) = line.split_once(':')?;
            if iface.trim() == "lo" {
                return None;
            }
            let mut v = values.split_whitespace();
            Some([
                v.next()?.parse::<u64>().ok()?,
                v.nth(7)?.parse::<u64>().ok()?,
            ])
        })
        .reduce(|a, b| [a[0] + b[0], a[1] + b[1]])
}
fn totals(root: &Path) -> Stats {
    let mut out = Stats::new();
    for (file, field_name, name) in [
        ("cpu.stat", "usage_usec ", "cpu_usage_us"),
        ("cpu.stat", "throttled_usec ", "throttled_us"),
        ("cpu.stat", "nr_throttled ", "throttled_periods"),
        ("memory.events", "oom_kill ", "oom_kills"),
    ] {
        if let Some(v) = field(&read(root.join(file)), field_name).and_then(|v| v.parse().ok()) {
            out.insert(name, v);
        }
    }
    for (k, name) in [
        ("cpu", "cpu_stall_us"),
        ("io", "io_stall_us"),
        ("memory", "memory_stall_us"),
    ] {
        if let Some(v) = field(&read(root.join(format!("{k}.pressure"))), "some ")
            .and_then(|v| v.split_once("total=")?.1.parse().ok())
        {
            out.insert(name, v);
        }
    }
    for w in read(root.join("io.stat")).split_whitespace() {
        let Some((k, v)) = w.split_once('=') else {
            continue;
        };
        let name = match k {
            "rbytes" => "read_bytes",
            "wbytes" => "write_bytes",
            "rios" => "read_ops",
            "wios" => "write_ops",
            _ => continue,
        };
        if let Ok(n) = v.parse::<u64>() {
            *out.entry(name).or_default() += n;
        }
    }
    out
}
fn sample(root: &Path, s: &mut Stats) {
    *s.entry("samples").or_default() += 1;
    for (file, key) in [
        ("memory.current", "memory_peak_kib"),
        ("memory.swap.current", "swap_peak_kib"),
        ("memory.stat", "anon_peak_kib"),
    ] {
        let raw = read(root.join(file));
        let v = if file == "memory.stat" {
            field(&raw, "anon ").unwrap_or("")
        } else {
            raw.trim()
        };
        if let Ok(bytes) = v.parse::<u64>() {
            let kib = bytes / 1024;
            if file == "memory.current" {
                s.entry("memory_start_kib").or_insert(kib);
            }
            s.entry(key)
                .and_modify(|n| *n = (*n).max(kib))
                .or_insert(kib);
        }
    }
    let mem = field(&read("/proc/meminfo"), "MemAvailable:")
        .and_then(|v| v.split_whitespace().next()?.parse().ok());
    for (key, n) in [("vm_available_min_kib", mem), ("disk_free_min_kib", free())] {
        if let Some(v) = n {
            s.entry(key).and_modify(|n| *n = (*n).min(v)).or_insert(v);
        }
    }
}
fn cpu_us() -> Option<u64> {
    let mut t = std::mem::MaybeUninit::uninit();
    // SAFETY: clock_gettime initializes t on success.
    unsafe {
        if libc::clock_gettime(libc::CLOCK_THREAD_CPUTIME_ID, t.as_mut_ptr()) != 0 {
            return None;
        }
        let t = t.assume_init();
        Some(t.tv_sec as u64 * 1_000_000 + t.tv_nsec as u64 / 1000)
    }
}
pub fn observe<T>(task: impl FnOnce() -> Result<T>) -> Result<(T, V)> {
    let root = group();
    let before = totals(&root);
    let mut s = Stats::new();
    sample(&root, &mut s);
    let disk = s.get("disk_free_min_kib").copied();
    let (tx, rx) = mpsc::channel::<()>();
    let result = thread::scope(|scope| {
        scope.spawn(|| {
            let rx = rx;
            let start = cpu_us();
            while matches!(
                rx.recv_timeout(Duration::from_millis(500)),
                Err(mpsc::RecvTimeoutError::Timeout)
            ) {
                sample(&root, &mut s);
            }
            if let Some((a, b)) = start.zip(cpu_us()) {
                s.insert("observer_cpu_us", b.saturating_sub(a));
            }
        });
        let result = task();
        drop(tx);
        result
    })?;
    sample(&root, &mut s);
    if let Some((a, b)) = disk.zip(s.get("disk_free_min_kib")) {
        s.insert("disk_growth_kib", a.saturating_sub(*b));
    }
    for (k, v) in totals(&root) {
        if let Some(delta) = before.get(k).and_then(|n| v.checked_sub(*n)) {
            s.insert(k, delta);
        }
    }
    Ok((result, json!(s)))
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn aggregate() {
        let d = tempfile::tempdir().unwrap();
        fs::write(d.path().join("cpu.stat"), "usage_usec 1500\nnr_throttled 2").unwrap();
        fs::write(
            d.path().join("io.stat"),
            "8:0 wbytes=512 rios=2\n8:1 wbytes=1024",
        )
        .unwrap();
        assert_eq!(
            json!(totals(d.path())),
            json!({"cpu_usage_us":1500,"throttled_periods":2,"write_bytes":1536,"read_ops":2})
        );
        assert!(observe(|| Ok(())).unwrap().1["samples"].as_u64().unwrap() >= 2);
    }
}
