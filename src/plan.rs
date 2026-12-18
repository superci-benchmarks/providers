//! Only reviewed profiles can produce workflow labels. Budgets are shared by vendor. Prices, billing and free
//! amounts are SuperCI's provider files (`providers/<id>/provider.json` in supercorp-ai/superci), built into
//! `superci-core` at the commit `Cargo.toml` pins: a run is priced by the rows in effect on its day, as SuperCI prices
//! a job, for a public repository.
use super::*;
use chrono::Utc;
use rust_decimal::{Decimal, prelude::ToPrimitive};
use std::collections::BTreeMap;

#[derive(Deserialize)]
pub struct Suite {
    pub version: u64,
    pub cache_states: Vec<String>,
    providers: Vec<String>,
    workloads: Vec<String>,
    /// SuperCI's own rows (its clouds, run by a SuperCI control plane): measured only where `OWN_ROWS` is set, in a
    /// repository whose jobs that control plane runs, and not priced here (SuperCI prices its own rows itself).
    #[serde(default)]
    pub own_rows: Vec<String>,
}

/// The SuperCI commit whose provider files price the runs (the `rev` of `superci-core` in Cargo.toml).
pub const REGISTRY: &str = "ab79556e36cbaf272fdb95d65490d48f99f1a9a8";
#[derive(Deserialize)]
pub struct Profile {
    pub name: String,
    pub label: String,
    pub provider: String,
    pub cores: u64,
    pub ram_gib: u64,
    pub arch: String,
    pub os: String,
    /// Threads a physical core gives, where its provider says or it was measured: checked against each run.
    #[serde(default)]
    pub threads_per_core: Option<u64>,
    /// Its free amount, from its provider's file (credit_usd and monthly, or monthly_minutes; units_per_minute).
    #[serde(skip)]
    allowance: V,
}
#[derive(Deserialize)]
pub struct Pair {
    pub provider: String,
    pub project: String,
    pub timeout: u64,
    pub states: Option<Vec<String>>,
    pub source: Option<String>,
    #[serde(default)]
    pub shared: bool,
}
pub struct Catalog {
    pub suite: Suite,
    pub profiles: BTreeMap<String, Profile>,
}
/// A rate's price and the seconds it is for: `usd_per_minute` (as runs recorded before SuperCI's provider files),
/// or its `amount` for each `per` (`second`, `minute`, `hour`).
fn unit(v: &V) -> Result<(Decimal, u64)> {
    let dec = |k: &str| -> Result<Decimal> {
        v[k].as_str()
            .context("Missing price")?
            .parse()
            .ok()
            .context("Invalid price")
    };
    if v.get("usd_per_minute").is_some() {
        return Ok((dec("usd_per_minute")?, 60));
    }
    let per = match v["per"].as_str().context("Missing per")? {
        "second" => 1,
        "minute" => 60,
        "hour" => 3600,
        p => anyhow::bail!("Unknown per {p}"),
    };
    Ok((dec("amount")?, per))
}
/// A rate's price for a minute.
fn usd(v: &V) -> Result<Decimal> {
    let (amount, per) = unit(v)?;
    Ok(amount * Decimal::from(60) / Decimal::from(per))
}
/// A day as milliseconds since 1970.
fn day_ms(date: &str) -> Option<u64> {
    let d = chrono::NaiveDate::parse_from_str(date, "%Y-%m-%d").ok()?;
    u64::try_from(d.and_hms_opt(0, 0, 0)?.and_utc().timestamp_millis()).ok()
}
/// Nano-dollars as an exact decimal.
fn decimal(nano: u64) -> String {
    Decimal::from_i128_with_scale(nano as i128, 9)
        .normalize()
        .to_string()
}
/// The longest an own row's job may take (minutes): its cost kept small whatever the cloud.
pub const OWN_TIMEOUT: u64 = 8;
impl Profile {
    /// Whether it is one of SuperCI's own rows: a cloud of SuperCI's provider files, its label SuperCI's.
    pub fn own(&self) -> bool {
        superci_core::catalog::provider(&self.provider)
            .is_some_and(|p| p.kind == superci_core::catalog::Kind::Cloud)
    }
    /// Its provider's machine for its label.
    fn machine(
        &self,
    ) -> Option<(
        &'static superci_core::catalog::Provider,
        &'static superci_core::catalog::Machine,
    )> {
        let p = superci_core::catalog::provider(&self.provider)?;
        Some((
            p,
            p.labeled()
                .find(|m| m.label == self.label || m.aliases.contains(&self.label.as_str()))?,
        ))
    }
    /// Its price and billing rule on a day, from its provider's file: the price row for its machine in a public
    /// repository, and how time is rounded.
    pub fn rate(&self, date: &str) -> Option<V> {
        use superci_core::catalog::{Ctx, Meter, Repos};
        let (p, m) = self.machine()?;
        let at = day_ms(date)? + 86_399_999;
        let c = Ctx {
            machine: Some(m),
            repos: Some(Repos::Public),
            ..Default::default()
        };
        let row = p.price(Meter::Machine, &c, at)?;
        // (A row in effect that day, not only the first to come.)
        if row.from_ms > at {
            return None;
        }
        let billing = p.billing(Meter::Machine, &c, at);
        let source = p
            .sources
            .iter()
            .find(|s| s.id == row.source)
            .map_or("", |s| s.url);
        let per = format!("{:?}", row.per).to_lowercase();
        Some(
            json!({"amount":decimal(row.amount),"per":per,"billing_increment_s":billing.increment_ms.div_ceil(1000),"source":source,"registry":REGISTRY}),
        )
    }
    pub fn reservation(&self, minutes: u64) -> Result<u64> {
        if self.provider == "github" || self.own() {
            return Ok(0);
        }
        if self.allowance["credit_usd"].is_number() {
            let today = Utc::now().format("%Y-%m-%d").to_string();
            let rate = usd(&self.rate(&today).context("No price")?)?;
            return (rate * Decimal::from(minutes) * Decimal::from(1_000_000))
                .ceil()
                .to_u64()
                .context("Invalid credit rate");
        }
        Ok(minutes
            * self.allowance["units_per_minute"]
                .as_u64()
                .context("No minute weight")?)
    }
}
pub fn price(rate: Option<&V>, ms: Option<u64>) -> Result<Option<String>> {
    let (Some(rate), Some(ms)) = (rate, ms) else {
        return Ok(None);
    };
    let inc = rate["billing_increment_s"]
        .as_u64()
        .filter(|n| *n > 0)
        .context("Billing increment")?;
    let seconds = ms.div_ceil(1000 * inc) * inc;
    // The original ledger uses 28 significant digits. Decimal supports only
    // 28 fractional places, so shift sub-cent prices before dividing by the
    // seconds a price is for.
    let (rate, per) = unit(rate)?;
    let mut amount = rate * Decimal::from(seconds);
    ensure!(!amount.is_sign_negative(), "Negative rate");
    if amount.is_zero() {
        return Ok(Some("0".into()));
    }
    let mut shift = 0;
    while amount * Decimal::TEN < Decimal::from(per) {
        amount *= Decimal::TEN;
        shift += 1;
    }
    let value = (amount / Decimal::from(per))
        .round_sf(28)
        .context("Price overflow")?
        .normalize()
        .to_string();
    if shift == 0 {
        return Ok(Some(value));
    }
    let digits = value.strip_prefix("0.").context("Unexpected scaled rate")?;
    Ok(Some(format!("0.{}{digits}", "0".repeat(shift))))
}
fn select<'a>(input: &str, allowed: &'a [String]) -> Result<Vec<&'a str>> {
    if input == "all" {
        return Ok(allowed.iter().map(String::as_str).collect());
    }
    let mut keys = vec![];
    for key in input.split(',').map(str::trim) {
        let key = allowed
            .iter()
            .find(|k| **k == key)
            .with_context(|| format!("Unknown selection {key}"))?
            .as_str();
        if !keys.contains(&key) {
            keys.push(key)
        }
    }
    Ok(keys)
}
pub type Budget = BTreeMap<String, u64>;
impl Catalog {
    pub fn load() -> Result<Self> {
        let suite: Suite = serde_json::from_value(read_json("suite.json")?)?;
        let mut profiles = BTreeMap::new();
        for key in suite.providers.iter().chain(&suite.own_rows) {
            let mut p: Profile =
                serde_json::from_value(read_json(format!("providers/{key}.json"))?)?;
            p.allowance = allowance(&p)?;
            profiles.insert(key.clone(), p);
        }
        Ok(Self { suite, profiles })
    }
    /// Each profile is a machine of its provider's file, as it says (GitHub's in a public repository: its bigger
    /// size there), with a price in effect today.
    pub fn check(&self) -> Result<()> {
        let today = Utc::now().format("%Y-%m-%d").to_string();
        for (k, spec) in &self.profiles {
            if spec.own() {
                ensure!(
                    self.suite.own_rows.contains(k),
                    "{k}: a cloud's profile is one of own_rows"
                );
                let want = format!("superci/cpu={}/provider={}/", spec.cores, spec.provider);
                ensure!(
                    spec.label.starts_with(&want) && spec.arch == "x86_64",
                    "{k}: its label is {want}…"
                );
                continue;
            }
            ensure!(!self.suite.own_rows.contains(k), "{k}: not a cloud of SuperCI's");
            let (_, m) = spec.machine().with_context(|| {
                format!("{k}: {} is no machine of {}", spec.label, spec.provider)
            })?;
            let arch = match spec.arch.as_str() {
                "x86_64" => "x64",
                "aarch64" => "arm64",
                _ => anyhow::bail!("Unknown arch"),
            };
            let os = spec
                .os
                .split('-')
                .next()
                .unwrap()
                .replace("ubuntu", "linux");
            let (cpu, ram) = m.public.unwrap_or((m.cpu, m.ram_gb));
            ensure!(
                (cpu as u64, ram as u64, m.os, m.arch)
                    == (spec.cores, spec.ram_gib, os.as_str(), arch),
                "{k}: machine changed"
            );
            ensure!(spec.rate(&today).is_some(), "{k}: no price today");
        }
        for key in &self.suite.workloads {
            workload(key)?;
        }
        println!(
            "Verified {} profiles against SuperCI's provider files at {REGISTRY}",
            self.profiles.len()
        );
        Ok(())
    }
    pub fn spent(&self, root: &Path, month: &str) -> Result<Budget> {
        let mut used = Budget::new();
        for folder in ["runs", "experiments"] {
            for r in archive::ledger(&root.join("data").join(folder))? {
                let p = string(&r, "profile")?;
                let trial = self
                    .profiles
                    .get(p)
                    .is_some_and(|s| s.allowance["monthly"] == false);
                if trial || string(&r, "at")?.starts_with(month) {
                    *used.entry(string(&r, "provider")?.into()).or_default() +=
                        num(&r, "reserved_units")?;
                }
            }
        }
        Ok(used)
    }
    pub fn matrix(
        &self,
        mode: &str,
        env: &BTreeMap<String, String>,
        mut spent: Budget,
    ) -> Result<Vec<V>> {
        let get = |key: &str| env.get(key).map(|s| s.trim()).unwrap_or("");
        let enabled = get("FREE_ONLY_PROVIDERS")
            .split(',')
            .map(str::trim)
            .collect::<Vec<_>>();
        let mut pairs = vec![];
        let mut add = |p: &str, w: &str, state: Option<&str>| -> Result<()> {
            let spec = self
                .profiles
                .get(p)
                .with_context(|| format!("Unknown profile {p}"))?;
            let vendor = &spec.provider;
            ensure!(
                spec.own() == (mode == "own"),
                "{p}: SuperCI's own rows are measured by themselves (own)"
            );
            let timeout = if mode == "hardware" {
                3
            } else if mode == "own" {
                OWN_TIMEOUT
            } else {
                12
            };
            let copies = if mode == "round" || mode == "own" {
                self.suite.cache_states.len() as u64
            } else {
                1
            };
            if mode == "own" {
                ensure!(get("OWN_ROWS") == "true", "SuperCI's own rows need OWN_ROWS");
            } else if vendor != "github" {
                ensure!(
                    enabled.contains(&vendor.as_str()),
                    "{vendor} requires a verified free-only installation"
                );
                let a = &spec.allowance;
                let limit = match a["credit_usd"].as_u64() {
                    Some(n) => n * 1_000_000,
                    None => num(a, "monthly_minutes")?,
                };
                let used = spent.entry(vendor.clone()).or_default();
                *used += spec.reservation(timeout + 1)? * copies;
                ensure!(
                    *used <= limit,
                    "Insufficient remaining allowance for {vendor}"
                );
            }
            let mut pair = json!({"provider":p,"label":spec.label,"project":w,"timeout":timeout});
            if w != "hardware" {
                ensure!(
                    self.suite.workloads.iter().any(|key| key == w),
                    "Unknown workload"
                );
                let work = workload(w)?;
                pair["repository"] = json!(work.repository);
                pair["sha"] = json!(work.sha);
                for (name, value) in [
                    ("node", work.node),
                    ("pnpm", work.pnpm),
                    ("rust", work.rust),
                ] {
                    if let Some(v) = value {
                        pair[name] = json!(v)
                    }
                }
            }
            if let Some(state) = state {
                pair["states"] = json!([state]);
                pair["source"] = json!(get("SOURCE"));
                pair["shared"] = json!(get("SHARED") == "true");
            }
            pairs.push(pair);
            Ok(())
        };
        match mode {
            "round" | "hardware" => {
                let profiles = match get("PROFILES") {
                    "" => "github",
                    p => p,
                };
                for p in select(profiles, &self.suite.providers)? {
                    if mode == "hardware" {
                        add(p, "hardware", None)?;
                        continue;
                    }
                    for w in select(
                        match get("WORKLOADS") {
                            "" => "all",
                            s => s,
                        },
                        &self.suite.workloads,
                    )? {
                        add(p, w, None)?;
                    }
                }
            }
            "own" => {
                for p in select(
                    match get("PROFILES") {
                        "" => "all",
                        p => p,
                    },
                    &self.suite.own_rows,
                )? {
                    for w in select(
                        match get("WORKLOADS") {
                            "" => "all",
                            s => s,
                        },
                        &self.suite.workloads,
                    )? {
                        add(p, w, None)?;
                    }
                }
            }
            "cache" => {
                let (src, dst, w) = (get("SOURCE"), get("DESTINATION"), get("PROJECT"));
                ensure!(
                    self.suite.workloads.iter().any(|k| k == w),
                    "Choose one workload"
                );
                ensure!(
                    src != dst && (!dst.is_empty() || get("SHARED") != "true"),
                    "Select a different target profile"
                );
                for s in ["seed", "disabled", "warm", "edit"] {
                    add(src, w, Some(s))?
                }
                if w == "vue" {
                    add(src, w, Some("prefix"))?
                }
                if !dst.is_empty() {
                    for s in ["disabled", "cross"] {
                        add(dst, w, Some(s))?
                    }
                    if get("SHARED") == "true" {
                        add(dst, w, Some("shared"))?
                    }
                }
            }
            _ => anyhow::bail!("Unknown experiment {mode}"),
        }
        ensure!(!pairs.is_empty(), "No jobs");
        Ok(pairs)
    }
    pub fn plan(&self, mode: &str) -> Result<()> {
        let spent = self.spent(Path::new("."), &Utc::now().format("%Y-%m").to_string())?;
        let pairs = self.matrix(mode, &std::env::vars().collect(), spent)?;
        if mode == "cache" {
            println!("seed={}\nvariants={}", pairs[0], json!(&pairs[1..]));
        }
        println!("pairs={}", json!(pairs));
        Ok(())
    }
}

/// A profile's free amount from its provider's file: a credit (and whether it is monthly) or monthly minutes, and
/// how many of them a minute of its machine uses.
fn allowance(p: &Profile) -> Result<V> {
    use superci_core::catalog::{Ctx, Free, Resets};
    if p.provider == "github" || p.own() {
        return Ok(V::Null);
    }
    let (provider, m) = p
        .machine()
        .with_context(|| format!("{} is no machine of {}", p.label, p.provider))?;
    let at = day_ms(&Utc::now().format("%Y-%m-%d").to_string()).context("today")?;
    let c = Ctx::machine(m);
    // (A whole number of units a minute, as budgets count them.)
    let units = m.units_per_minute(m.cpu).ceil() as u64;
    let monthly = provider
        .free_row(&c, at)
        .is_some_and(|r| r.resets != Resets::Never);
    Ok(match provider.free(&c, at) {
        Free::Credit { usd } => {
            json!({"credit_usd": usd / 1_000_000_000, "monthly": monthly, "units_per_minute": units})
        }
        Free::Minutes(n) => json!({"monthly_minutes": n, "units_per_minute": units}),
        f => anyhow::bail!(
            "{}: a free amount the benchmarks do not count ({f:?})",
            p.provider
        ),
    })
}
