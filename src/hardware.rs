//! Standalone probe only. No synthetic tests run during application builds.
use super::*;
use flate2::{Compression, read::ZlibDecoder, write::ZlibEncoder};
use std::{
    hint::black_box,
    io::{Read, Write},
    process::Command,
    sync::Barrier,
    thread,
    time::Instant,
};
const MIB: usize = 1024 * 1024;
const ENDPOINTS: [(&str, &str, u64); 4] = [
    (
        "github",
        "https://github.com/jqlang/jq/releases/download/jq-1.7.1/jq-linux-amd64",
        2319424,
    ),
    (
        "npm",
        "https://registry.npmjs.org/typescript/-/typescript-5.8.3.tgz",
        4250436,
    ),
    (
        "crates",
        "https://static.crates.io/crates/syn/syn-2.0.100.crate",
        297947,
    ),
    (
        "pypi",
        "https://pypi.org/packages/source/p/packaging/packaging-24.2.tar.gz",
        163950,
    ),
];
pub fn known(name: &str) -> bool {
    matches!(
        name,
        "probe_ms"
            | "sha256_single_mib_s"
            | "sha256_all_mib_s"
            | "copy_mib_s"
            | "deflate_mib_s"
            | "inflate_mib_s"
            | "create_stat_delete_files_s"
            | "fsync_median_us"
            | "fsync_p95_us"
            | "direct_read_mib_s"
            | "direct_write_mib_s"
            | "random_read_iops"
            | "random_write_iops"
            | "openssl_major"
            | "zlib_major"
    ) || name.split_once('_').is_some_and(|(host, metric)| {
        ENDPOINTS.iter().any(|e| e.0 == host)
            && matches!(
                metric,
                "http"
                    | "dns_us"
                    | "connect_us"
                    | "tls_us"
                    | "first_byte_us"
                    | "total_us"
                    | "bytes"
            )
    })
}
fn throughput(
    ms: u128,
    units: u64,
    mut op: impl FnMut() -> std::io::Result<()>,
) -> std::io::Result<f64> {
    let start = Instant::now();
    let mut count = 0;
    loop {
        op()?;
        count += units;
        let elapsed = start.elapsed();
        if elapsed.as_millis() >= ms {
            return Ok((count as f64 / elapsed.as_secs_f64() * 100.).round() / 100.);
        }
    }
}
fn hashing(bytes: &[u8], threads: usize) -> Result<f64> {
    let barrier = Barrier::new(threads);
    thread::scope(|s| {
        let workers = (0..threads)
            .map(|_| {
                s.spawn(|| {
                    barrier.wait();
                    throughput(1500, 4, || {
                        black_box(Sha256::digest(black_box(bytes)));
                        Ok(())
                    })
                })
            })
            .collect::<Vec<_>>();
        let mut total = 0.;
        for worker in workers {
            total += worker
                .join()
                .map_err(|_| anyhow::anyhow!("Hash worker failed"))??;
        }
        Ok((total * 100.).round() / 100.)
    })
}
fn random(seed: &mut u64) -> u64 {
    *seed ^= *seed << 13;
    *seed ^= *seed >> 7;
    *seed ^= *seed << 17;
    *seed
}
#[cfg(target_os = "linux")]
fn direct(m: &mut V, path: &Path, bytes: &[u8]) -> std::io::Result<()> {
    use std::os::unix::fs::{FileExt, OpenOptionsExt};
    let f = fs::OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .mode(0o600)
        .custom_flags(libc::O_DIRECT)
        .open(path)?;
    // Align the buffer for direct I/O without falling back to cached reads.
    let mut buf = vec![0u8; MIB + 4096];
    let start = buf.as_ptr().align_offset(4096);
    let page = &mut buf[start..start + MIB];
    page.copy_from_slice(&bytes[..MIB]);
    for i in 0..64 {
        f.write_all_at(page, (i * MIB) as u64)?;
    }
    let mut seed = 42;
    for (size, kind, unit) in [(MIB, "direct", "mib_s"), (4096, "random", "iops")] {
        for action in ["read", "write"] {
            let mut pos = 0;
            let rate = throughput(800, 1, || {
                let offset = if size == 4096 {
                    random(&mut seed) % 16384 * 4096
                } else {
                    pos % 64 * MIB as u64
                };
                pos += 1;
                if action == "read" {
                    f.read_exact_at(&mut page[..size], offset)
                } else {
                    f.write_all_at(&page[..size], offset)
                }
            })?;
            m[format!("{kind}_{action}_{unit}")] = json!(rate);
        }
    }
    Ok(())
}
fn storage(m: &mut V, bytes: &[u8]) -> Result<()> {
    let dir = tempfile::tempdir_in(".")?;
    m["create_stat_delete_files_s"] = json!(throughput(400, 128, || {
        for i in 0..128 {
            let path = dir.path().join(i.to_string());
            fs::File::create_new(&path)?;
            fs::metadata(&path)?;
            fs::remove_file(path)?;
        }
        Ok(())
    })?);
    let mut file = fs::File::create_new(dir.path().join("sync"))?;
    let mut times = vec![];
    for _ in 0..64 {
        let start = Instant::now();
        file.write_all(&bytes[..4096])?;
        file.sync_all()?;
        times.push(start.elapsed().as_micros() as u64);
    }
    times.sort_unstable();
    m["fsync_median_us"] = json!((times[31] + times[32]) as f64 / 2.);
    m["fsync_p95_us"] = json!(times[60]);
    #[cfg(target_os = "linux")]
    if let Err(e) = direct(m, &dir.path().join("blocks"), bytes) {
        eprintln!("Direct I/O incomplete: {e}");
    }
    Ok(())
}
fn fetch(m: &mut V, host: &str, url: &str, bytes: u64) -> Result<()> {
    let fmt = "%{http_code} %{time_namelookup} %{time_connect} %{time_appconnect} %{time_starttransfer} %{time_total} %{size_download}";
    let out = Command::new("curl")
        .args([
            "-q",
            "-sL",
            "--proto",
            "=https",
            "--max-redirs",
            "5",
            "--max-time",
            "10",
            "--max-filesize",
            &bytes.to_string(),
            "-o",
            "/dev/null",
            "-w",
            fmt,
            url,
        ])
        .output()?;
    ensure!(out.status.success(), "curl failed");
    let stdout = String::from_utf8(out.stdout)?;
    let fields = stdout.split_whitespace().collect::<Vec<_>>();
    ensure!(fields.len() == 7, "Invalid timing");
    m[format!("{host}_http")] = json!(fields[0].parse::<u64>()?);
    ensure!(
        fields[0] == "200" && fields[6].parse::<u64>()? == bytes,
        "Unexpected response"
    );
    m[format!("{host}_bytes")] = json!(bytes);
    for (field, val) in ["dns", "connect", "tls", "first_byte", "total"]
        .iter()
        .zip(&fields[1..6])
    {
        m[format!("{host}_{field}_us")] = json!((val.parse::<f64>()? * 1e6).round() as u64);
    }
    Ok(())
}
fn compress(data: &[u8]) -> std::io::Result<Vec<u8>> {
    let mut encoder = ZlibEncoder::new(Vec::new(), Compression::new(3));
    encoder.write_all(data)?;
    encoder.finish()
}
pub fn probe() -> Result<V> {
    ensure!(
        !cfg!(debug_assertions),
        "Use a release build for hardware probes"
    );
    let start = Instant::now();
    let machine = telemetry::machine()?;
    let mut m = json!({});
    let mut bytes = vec![0; 4 * MIB];
    let mut seed = 1;
    for chunk in bytes.as_chunks_mut::<8>().0 {
        chunk.copy_from_slice(&random(&mut seed).to_le_bytes());
    }
    m["sha256_single_mib_s"] = json!(hashing(&bytes, 1)?);
    let n = machine["cores"].as_f64().context("No CPU count")? as usize;
    ensure!(n > 0, "Requires a full CPU");
    m["sha256_all_mib_s"] = json!(hashing(&bytes, n)?);
    {
        let a = vec![1u8; 128 * MIB];
        let mut b = a.clone();
        m["copy_mib_s"] = json!(throughput(800, 128, || {
            black_box(&mut b).copy_from_slice(black_box(&a));
            Ok(())
        })?);
    }
    let mut corpus = Vec::with_capacity(16 * MIB);
    for chunk in bytes.as_chunks::<1024>().0 {
        for _ in 0..4 {
            corpus.extend_from_slice(chunk);
        }
    }
    let packed = compress(&corpus)?;
    m["deflate_mib_s"] = json!(throughput(800, 16, || {
        black_box(compress(&corpus)?);
        Ok(())
    })?);
    m["inflate_mib_s"] = json!(throughput(800, 16, || {
        let mut restored = Vec::with_capacity(corpus.len());
        ZlibDecoder::new(packed.as_slice()).read_to_end(&mut restored)?;
        black_box(restored);
        Ok(())
    })?);
    storage(&mut m, &bytes)?;
    for (host, url, size) in ENDPOINTS {
        if let Err(e) = fetch(&mut m, host, url, size) {
            eprintln!("{host} unavailable: {e}")
        }
    }
    m["probe_ms"] = json!(start.elapsed().as_millis() as u64);
    Ok(json!({"machine":machine,"metrics":m}))
}
