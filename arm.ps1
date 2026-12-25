# arm.ps1 HOW: the command of their job run_sandbox_tests_windows_arm with an empty cargo home, stopped at the first crate it compiles
#   as-it-is     nothing changed
#   one-commit   with ../ours/one-commit.diff; its two addresses lead to the copies on this machine's disk
param([Parameter(Mandatory)][ValidateSet('as-it-is', 'one-commit')][string]$How)
$ErrorActionPreference = 'Stop'; $PSNativeCommandUseErrorActionPreference = $false
$temp = $env:RUNNER_TEMP -replace '\\', '/'
$env:CARGO_HOME = "$temp/home-$How"; $env:CARGO_TARGET_DIR = "$temp/target-$How"
$names = 'tree-sitter-cpp', 'tree-sitter-typescript'
if ($How -eq 'one-commit') {
  git apply --verbose ../ours/one-commit.diff; if ($LASTEXITCODE) { exit 1 }
  foreach ($n in $names) { git config --global "url.file:///$temp/copies/$n.git.insteadOf" "https://github.com/zed-industries/$n" }
}
"== $How"; git diff --stat
$seen = [System.Collections.Generic.List[object]]::new(); $compiling = $null
$clock = [Diagnostics.Stopwatch]::StartNew()
cargo test --locked --package sandbox 2>&1 | ForEach-Object {
  $at = $clock.Elapsed.TotalSeconds; $line = "$_" -replace "`e\[[0-9;]*m", ''
  '{0,6:n1}  {1}' -f $at, $line
  $seen.Add([pscustomobject]@{ at = $at; line = $line.Trim() })
  if ($null -eq $compiling -and $line -match '^\s*Compiling ') { $compiling = $at; taskkill.exe /F /T /IM cargo.exe 2>&1 | Out-Null }
}
if ($How -eq 'one-commit') {
  git apply -R ../ours/one-commit.diff
  foreach ($n in $names) { git config --global --unset "url.file:///$temp/copies/$n.git.insteadOf" }
}
if ($null -eq $compiling) { 'cargo ended before it compiled anything'; exit 1 }
$first = ($seen | Where-Object line -match '^Updating git repository' | Select-Object -First 1).at
$down = ($seen | Where-Object line -match '^Downloading crates' | Select-Object -First 1).at
foreach ($n in $names) {
  for ($i = 0; $i -lt $seen.Count - 1; $i++) {
    if ($seen[$i].line -match "^Updating git repository .*/$n``") { 'TIME {0} {1} {2:n1}' -f $How, $n, ($seen[$i + 1].at - $seen[$i].at) }
  }
}
'TIME {0} git-dependencies {1:n1}' -f $How, ($down - $first)
if (-not (Test-Path $env:GITHUB_STEP_SUMMARY)) { '' | Set-Content $env:GITHUB_STEP_SUMMARY }
@('', "### $How", '', '| `cargo test --locked --package sandbox`, empty cargo home | seconds |', '|---|---|',
  ('| all git dependencies | {0:n1} |' -f ($down - $first)), ('| until the first crate compiles | {0:n1} |' -f $compiling)) | Add-Content $env:GITHUB_STEP_SUMMARY
'TIME {0} until-the-first-crate-compiles {1:n1}' -f $How, $compiling
Get-ChildItem "$env:CARGO_HOME/git/db" -Directory | Where-Object Name -match 'tree-sitter-(cpp|typescript)' | ForEach-Object {
  '{0,5:n0} MB  {1}' -f ((Get-ChildItem $_ -Recurse -File -Force | Measure-Object Length -Sum).Sum / 1MB), $_.Name
}
exit 0
