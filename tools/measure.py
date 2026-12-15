"""Measure one pinned checkout in a fresh directory, without exporting logs."""
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess as sp
import sys
import tempfile
import time

from telemetry import Monitor, group

ROOT = Path(__file__).resolve().parents[1]
PREVIOUS_LOCK = "1d492523389adb227689f3492098ecb477292b499f6a43a6dccf36fe8c658753"
RESTORES = ("warm", "prefix", "edit", "cross", "shared")
PHASES = ("install", "build", "test")


def read(path):
    p = Path(path)
    return p.read_text().strip() if p.is_file() else ""


def machine():
    data = dict(arch=platform.machine(), kernel=platform.release(),
                image=os.getenv("ImageVersion", "unknown"),
                free_mib=shutil.disk_usage(".").free // 2**20)
    if sys.platform == "darwin":
        def sysctl(name):
            return sp.check_output(["sysctl", "-n", name], text=True).strip()
        return dict(data, os="macos-" + platform.mac_ver()[0],
                    cpu=sysctl("machdep.cpu.brand_string"), model=sysctl("hw.model"),
                    cores=int(sysctl("hw.logicalcpu")), ram_mib=int(sysctl("hw.memsize")) // 2**20)
    cpu = re.search(r"^model name\s+:\s*(.+)", read("/proc/cpuinfo"), re.M)
    info = dict(line.split("=", 1) for line in read("/etc/os-release").splitlines() if "=" in line)
    cores = len(os.sched_getaffinity(0))
    quota = read(group() / "cpu.max").split()
    if quota and quota[0] != "max":
        cores = min(cores, int(quota[0]) / int(quota[1]))
    memory = int(re.search(r"MemTotal:\s+(\d+)", read("/proc/meminfo"))[1]) // 1024
    limit = read(group() / "memory.max")
    if limit.isdigit():
        memory = min(memory, int(limit) // 2**20)
    return dict(data, cpu=cpu[1].strip()[:100] if cpu else "unknown", cores=cores,
                os=info.get("ID", "").strip('"') + "-" + info.get("VERSION_ID", "").strip('"'),
                ram_mib=memory)


def traffic():
    # Interface totals include any background transfers on the VM.
    counters = [line.split(":")[1].split() for line in read("/proc/net/dev").splitlines()
                if ":" in line and line.split(":")[0].strip() != "lo"]
    if counters:
        return [sum(int(row[i]) for row in counters) for i in [0, 8]]


def phase(cmd):
    with tempfile.TemporaryFile() as log:
        monitor = Monitor()
        before = traffic()
        start = time.monotonic()
        try:
            with sp.Popen(cmd, cwd="source", stdout=log, stderr=sp.STDOUT) as proc:
                _, status, usage = os.wait4(proc.pid, 0)
                proc.returncode = os.waitstatus_to_exitcode(status)
            elapsed = round((time.monotonic() - start) * 1000)
            after = traffic()
        finally:
            counters = monitor.finish()
        rx, tx = [max(0, a-b) for a, b in zip(after, before)] if before and after else (None, None)
        rss = usage.ru_maxrss // 1024 if sys.platform == "darwin" else usage.ru_maxrss
        result = dict(resources=counters, user_s=round(usage.ru_utime, 3), sys_s=round(usage.ru_stime, 3),
                      rss_kib=rss, blocks_in=usage.ru_inblock, blocks_out=usage.ru_oublock,
                      major_faults=usage.ru_majflt, minor_faults=usage.ru_minflt,
                      ms=elapsed, rx_bytes=rx, tx_bytes=tx, exit=proc.returncode)
        log.seek(0)
        output = log.read().decode(errors="replace")
        print(*cmd[:2], elapsed, "ms", flush=True)
        if proc.returncode:
            print(output[-4000:], file=sys.stderr)
        return result, output


def test_count(project, log):
    if project == "vue":
        return json.loads(read("tests.json"))["numPassedTests"]
    return sum(map(int, re.findall(r"^test result: ok\. (\d+) passed", log, re.M)))


def measure(key, state, cache_id):
    config = json.loads((ROOT / "workloads" / key / "workload.json").read_text())
    payload = Path("payload").absolute()
    marker = payload / "completed"
    record = dict(machine=machine(), phases={}, restored=False, tests=0, cache_kib=0)
    try:
        if state in RESTORES:
            if os.environ.get("CACHE_HIT") != "true" or read(marker) != cache_id:
                raise RuntimeError("Missing or incomplete paired cache")
            record["restored"] = True
        elif state not in ("cold", "disabled", "seed") or payload.exists():
            raise RuntimeError("Cold run requires an empty workspace")
        payload.mkdir(exist_ok=True)
        if sp.check_output(["git", "rev-parse", "HEAD"], cwd="source", text=True).strip() != config["sha"]:
            raise RuntimeError("Wrong checkout")
        lockfile = Path("source", config["lock"])
        record["lock"] = hashlib.sha256(lockfile.read_bytes()).hexdigest()
        if record["lock"] != config["lock_sha256"]:
            raise RuntimeError("Unexpected lockfile")
        if state == "prefix":
            if key != "vue":
                raise ValueError("Lockfile fixture is Vue-only")
            sp.run(["patch", "--batch", "-p0", "-i", str(ROOT/"workloads/vue/previous-lock.patch")],
                   cwd="source", check=True)
            record["lock"] = hashlib.sha256(lockfile.read_bytes()).hexdigest()
            if record["lock"] != PREVIOUS_LOCK:
                raise RuntimeError("Unexpected dependency variant")
        if state == "edit":
            target = "packages/vue/src/index.ts" if key == "vue" else "crates/core/main.rs"
            with Path("source", target).open("r+") as src:
                src.seek(0, 2)
                src.write("\n// SuperCI incremental build fixture\n")
        host = ""
        if key == "ripgrep":
            os.environ.update(CARGO_HOME=str(payload/"cargo"), CARGO_TARGET_DIR=str(payload/"target"))
            version = sp.check_output(["rustc", "-vV"], text=True)
            host = re.search(r"^host: (\S+)", version, re.M)[1]
            if version.split()[1] != config["rust"]:
                raise RuntimeError("Unexpected Rust version")
        else:
            for tool in ("node", "pnpm"):
                version = sp.check_output([tool, "--version"], text=True).strip().lstrip("v")
                if version != config[tool]:
                    raise RuntimeError("Unexpected " + tool + " version")
        for stage in PHASES:
            sample, log = phase([a.replace("{host}", host) for a in config[stage]])
            record["phases"][stage] = sample
            if sample["exit"] != 0:
                raise RuntimeError("Failed at " + stage)
        record["tests"] = test_count(key, log)
        if record["tests"] <= 0:
            raise RuntimeError("Missing test results")
        if hashlib.sha256(lockfile.read_bytes()).hexdigest() != record["lock"]:
            raise RuntimeError("Lockfile changed")
        record["cache_kib"] = int(sp.check_output(["du", "-sk", str(payload)]).split()[0])
        marker.write_text(cache_id)
    finally:
        Path("sample.json").write_text(json.dumps(record))


if __name__ == "__main__":
    measure(*sys.argv[1:])
