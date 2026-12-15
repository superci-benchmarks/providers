"""Low-rate, aggregate Linux counters. No process names, paths, IPs or environment."""
from pathlib import Path
import os
import threading
import time

COUNTERS = {"samples", "observer_cpu_us", "cpu_usage_us", "throttled_us", "throttled_periods",
            "oom_kills", "cpu_stall_us", "io_stall_us", "memory_stall_us", "memory_start_kib",
            "memory_peak_kib", "anon_peak_kib", "swap_peak_kib", "disk_growth_kib", "disk_free_min_kib",
            "read_bytes", "write_bytes", "read_ops", "write_ops", "vm_available_min_kib"}


def read(path):
    try:
        return Path(path).read_text()
    except OSError:
        return ""


def group():
    root = Path("/sys/fs/cgroup")
    for line in read("/proc/self/cgroup").splitlines():
        if line.startswith("0::"):
            path = root / line[3:].lstrip("/")
            if ".." not in path.parts and (path/"cpu.stat").is_file():
                return path
    return root


def totals(root):
    data = {}
    for filename, fields in [
        ("cpu.stat", {"usage_usec": "cpu_usage_us", "throttled_usec": "throttled_us",
                      "nr_throttled": "throttled_periods"}),
        ("memory.events", {"oom_kill": "oom_kills"}),
    ]:
        for line in read(root/filename).splitlines():
            key, _, val = line.partition(" ")
            if key in fields and val.isdigit():
                data[fields[key]] = int(val)
    for resource in ("cpu", "io", "memory"):
        for line in read(root/(resource+".pressure")).splitlines():
            if line.startswith("some ") and line.split("total=")[-1].isdigit():
                data[resource+"_stall_us"] = int(line.split("total=")[-1])
    fields = dict(rbytes="read_bytes", wbytes="write_bytes", rios="read_ops", wios="write_ops")
    for word in read(root/"io.stat").split():
        key, _, val = word.partition("=")
        if key in fields and val.isdigit():
            name = fields[key]
            data[name] = data.get(name, 0) + int(val)
    return data


class Monitor:
    def __init__(self):
        self.root = group()
        self.before = totals(self.root)
        self.data = {"samples": 0}
        self.done = threading.Event()
        self.sample()
        self.disk_start = self.data.get("disk_free_min_kib")
        self.thread = threading.Thread(target=self.loop, daemon=True)
        self.thread.start()

    def sample(self):
        d = self.data
        d["samples"] += 1
        for filename, name in (("memory.current", "memory_peak_kib"), ("memory.swap.current", "swap_peak_kib")):
            value = read(self.root/filename).strip()
            if value.isdigit():
                kib = int(value)//1024
                d[name] = max(d.get(name, 0), kib)
                if name == "memory_peak_kib":
                    d.setdefault("memory_start_kib", kib)
        for line in read(self.root/"memory.stat").splitlines():
            if line.startswith("anon ") and line.split()[-1].isdigit():
                d["anon_peak_kib"] = max(d.get("anon_peak_kib", 0), int(line.split()[-1])//1024)
        for line in read("/proc/meminfo").splitlines():
            if line.startswith("MemAvailable:"):
                avail = int(line.split()[1])
                d["vm_available_min_kib"] = min(d.get("vm_available_min_kib", avail), avail)
        try:
            fs = os.statvfs(".")
            free = fs.f_bavail * fs.f_frsize // 1024
            d["disk_free_min_kib"] = min(d.get("disk_free_min_kib", free), free)
        except OSError:
            pass

    def loop(self):
        started = time.thread_time_ns()
        while not self.done.wait(0.5):
            self.sample()
        self.data["observer_cpu_us"] = (time.thread_time_ns()-started)//1000

    def finish(self):
        self.done.set()
        self.thread.join()
        self.sample()
        if self.disk_start is not None:
            self.data["disk_growth_kib"] = self.disk_start - self.data["disk_free_min_kib"]
        for name, value in totals(self.root).items():
            if name in self.before and value >= self.before[name]:
                self.data[name] = value - self.before[name]
        return self.data
