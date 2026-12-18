mod archive;
mod collect;
mod hardware;
mod measure;
mod plan;
mod telemetry;
use anyhow::{Context, Result, ensure};
use clap::{Parser, Subcommand};
use serde::Deserialize;
use serde_json::{Value as V, json};
use sha2::{Digest, Sha256};
use std::{
    fs,
    path::{Path, PathBuf},
};

#[derive(Parser)]
#[command(version, about)]
struct Cli {
    #[command(subcommand)]
    command: Cmd,
}
#[derive(Subcommand)]
enum Cmd {
    /// Build and test a pinned project twice using an empty and a restored cache.
    Run {
        #[arg(value_parser = ["vue","ripgrep"])]
        project: String,
    },
    /// Compare a cache seed, disabled cache, exact hit, source edit and Vue lockfile change.
    Cache {
        #[arg(value_parser = ["vue","ripgrep"])]
        project: String,
    },

    /// Measure local hardware and HTTPS downloads without running an application build.
    Hardware {
        #[arg(long)]
        output: Option<PathBuf>,
    },
    /// Print the latest comparison from a benchmark repository checkout.
    Compare,
    /// Rebuild the public summaries, optionally appending a reviewed attempt.
    Archive {
        #[arg(long)]
        append: Option<PathBuf>,
    },
    /// Check each profile is a machine of SuperCI's provider files (at the pinned commit) with a price today.
    CheckCatalog,
    /// Print a validated Actions matrix without starting jobs.
    Plan {
        #[arg(default_value = "round")]
        mode: String,
    },
    /// Join Actions API timings with validated job receipts.
    Collect,
    /// Require every observation to have succeeded.
    Verify {
        #[arg(default_value = "round.jsonl")]
        file: PathBuf,
    },
    /// Execute a single Actions job in a prepared checkout.
    #[command(hide = true)]
    Measure {
        project: String,
        state: String,
        cache_id: String,
    },
}

fn main() -> Result<()> {
    let root = Path::new(".");
    match Cli::parse().command {
        Cmd::Collect => collect::collect(&plan::Catalog::load()?),
        Cmd::Hardware { output } => {
            let sample = hardware::probe()?;
            if let Some(path) = output {
                write_json(path, &sample)?;
            } else {
                println!("{}", serde_json::to_string_pretty(&sample)?);
            }
            Ok(())
        }
        Cmd::Compare => {
            println!(
                "{}",
                archive::rebuild(root, &plan::Catalog::load()?, false)?
            );
            Ok(())
        }
        Cmd::Archive { append } => {
            let cat = plan::Catalog::load()?;
            if let Some(path) = append {
                archive::append(root, &path)?;
            }
            println!("{}", archive::rebuild(root, &cat, true)?);
            Ok(())
        }
        Cmd::CheckCatalog => plan::Catalog::load()?.check(),
        Cmd::Plan { mode } => plan::Catalog::load()?.plan(&mode),
        Cmd::Verify { file } => {
            let rows = archive::lines(&file)?;
            ensure!(
                !rows.is_empty() && rows.iter().all(|r| r["status"] == "success"),
                "Incomplete round"
            );
            Ok(())
        }
        Cmd::Run { project } => measure::local(&project, false),
        Cmd::Cache { project } => measure::local(&project, true),
        Cmd::Measure {
            project,
            state,
            cache_id,
        } => measure::ci(&project, &state, &cache_id),
    }
}
const PHASES: [&str; 3] = ["install", "build", "test"];
const RESTORES: [&str; 5] = ["warm", "prefix", "edit", "cross", "shared"];
const PREVIOUS_LOCK: &str = "1d492523389adb227689f3492098ecb477292b499f6a43a6dccf36fe8c658753";
#[derive(Deserialize)]
struct Workload {
    repository: String,
    sha: String,
    lock: String,
    lock_sha256: String,
    version: u64,
    node: Option<String>,
    pnpm: Option<String>,
    rust: Option<String>,
    install: Vec<String>,
    build: Vec<String>,
    test: Vec<String>,
}
fn workload(key: &str) -> Result<Workload> {
    let data = match key {
        "vue" => include_str!("../workloads/vue/workload.json"),
        "ripgrep" => include_str!("../workloads/ripgrep/workload.json"),
        _ => anyhow::bail!("Unknown project {key}. Choose vue or ripgrep."),
    };
    Ok(serde_json::from_str(data)?)
}
fn digest(p: &Path) -> Result<String> {
    Ok(format!("{:x}", Sha256::digest(fs::read(p)?)))
}
fn read_json(p: impl AsRef<Path>) -> Result<V> {
    let path = p.as_ref();
    serde_json::from_slice(&fs::read(path).with_context(|| path.display().to_string())?)
        .with_context(|| path.display().to_string())
}
fn write_json(p: impl AsRef<Path>, v: &V) -> Result<()> {
    fs::write(p, format!("{}\n", serde_json::to_string_pretty(v)?))?;
    Ok(())
}
fn pick(r: &V, keys: &[&str]) -> V {
    let mut out = json!({});
    for k in keys {
        out[*k] = r[*k].clone();
    }
    out
}
fn valid_key(k: &str) -> bool {
    !k.is_empty() && k.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'-')
}
fn num(r: &V, key: &str) -> Result<u64> {
    r[key]
        .as_u64()
        .with_context(|| format!("Expected integer {key}"))
}
fn string<'a>(r: &'a V, key: &str) -> Result<&'a str> {
    r[key]
        .as_str()
        .with_context(|| format!("Expected string {key}"))
}
fn timestamp(s: &str) -> Result<chrono::DateTime<chrono::Utc>> {
    Ok(chrono::DateTime::parse_from_rfc3339(s)?.to_utc())
}

#[cfg(test)]
mod tests;
