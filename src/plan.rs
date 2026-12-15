//! Only reviewed profiles can produce workflow labels. Budgets are shared by vendor.
use super::*;
use chrono::Utc;
use rust_decimal::{Decimal, prelude::ToPrimitive};
use std::collections::BTreeMap;

#[derive(Deserialize)]
pub struct Suite {
    pub version: u64,
    pub catalog_sha256: String,
    pub cache_states: Vec<String>,
    providers: Vec<String>,
    workloads: Vec<String>,
    benchmark_only: Vec<String>,
}
#[derive(Deserialize)]
pub struct Profile {
    pub name: String,
    pub label: String,
    pub provider: String,
    pub cores: u64,
    pub ram_gib: u64,
    pub arch: String,
    pub os: String,
    rates: Vec<V>,
    #[serde(default)]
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
fn usd(v: &V) -> Result<Decimal> {
    v["usd_per_minute"]
        .as_str()
        .context("Missing price")?
        .parse()
        .ok()
        .context("Invalid price")
}
impl Profile {
    pub fn rate(&self, date: &str) -> Option<&V> {
        self.rates
            .iter()
            .filter_map(|r| {
                let observed = r["observed_on"].as_str()?;
                let effective = r["effective_from"].as_str().unwrap_or(observed);
                (observed <= date && effective <= date).then_some(((effective, observed), r))
            })
            .max_by_key(|(k, _)| *k)
            .map(|(_, r)| r)
    }
    pub fn reservation(&self, minutes: u64) -> Result<u64> {
        if self.provider == "github" {
            return Ok(0);
        }
        if self.allowance["credit_usd"].is_number() {
            let rate = self
                .rates
                .iter()
                .map(usd)
                .collect::<Result<Vec<_>>>()?
                .into_iter()
                .max()
                .context("No price")?;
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
    // 28 fractional places, so shift sub-cent prices before dividing by 60.
    let mut amount = usd(rate)? * Decimal::from(seconds);
    ensure!(!amount.is_sign_negative(), "Negative rate");
    if amount.is_zero() {
        return Ok(Some("0".into()));
    }
    let mut shift = 0;
    while amount < Decimal::from(6) {
        amount *= Decimal::TEN;
        shift += 1;
    }
    let value = (amount / Decimal::from(60))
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
        for key in &suite.providers {
            profiles.insert(
                key.clone(),
                serde_json::from_value(read_json(format!("providers/{key}.json"))?)?,
            );
        }
        Ok(Self { suite, profiles })
    }
    pub fn check(&self, path: &Path) -> Result<()> {
        let snap = read_json(path)?;
        ensure!(snap["schema"] == 1, "Unexpected catalog schema");
        let date = path
            .file_stem()
            .and_then(|s| s.to_str())
            .context("Catalog date")?;
        for (k, spec) in &self.profiles {
            let vendor = &snap["providers"][&spec.provider];
            let matches = vendor["profiles"]
                .as_array()
                .context("No profiles")?
                .iter()
                .filter(|r| {
                    r["label"] == spec.label && (r["scope"] == "public" || r["scope"] == "any")
                })
                .collect::<Vec<_>>();
            if !spec.allowance.is_null() {
                for (field, v) in vendor["allowance"]
                    .as_object()
                    .context("Missing allowance")?
                {
                    ensure!(spec.allowance[field] == *v, "{k}: {field} changed");
                }
            }
            if self.suite.benchmark_only.contains(k) {
                ensure!(matches.is_empty(), "{k}: review benchmark-only status");
                continue;
            }
            ensure!(matches.len() == 1, "{k}: expected one public profile");
            let r = matches[0];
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
            ensure!(
                r["cores"] == spec.cores
                    && r["ram_gib"] == spec.ram_gib
                    && r["os"] == os
                    && r["arch"] == arch,
                "{k}: machine changed"
            );
            ensure!(
                usd(spec.rate(date).context("Missing dated rate")?)? == usd(r)?,
                "{k}: price changed"
            );
            if !spec.allowance.is_null() {
                ensure!(
                    spec.allowance["units_per_minute"].as_f64() == r["units_per_minute"].as_f64(),
                    "{k}: minute weight changed"
                );
            }
        }
        ensure!(
            digest(path)? == self.suite.catalog_sha256,
            "Review snapshot digest before repinning"
        );
        for key in &self.suite.workloads {
            workload(key)?;
        }
        println!("Verified {} profiles against {date}", self.profiles.len());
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
            let timeout = if mode == "hardware" { 3 } else { 12 };
            let copies = if mode == "round" {
                self.suite.cache_states.len() as u64
            } else {
                1
            };
            if vendor != "github" {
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
