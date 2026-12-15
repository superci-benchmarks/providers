"""Bounded standalone diagnostics. Never invoked by an application benchmark."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import mmap
import os
from pathlib import Path
import random
import statistics
import subprocess
import tempfile
import threading
import time
import zlib

from measure import machine

MIB = 1024**2
ENDPOINTS = {
    "github": ("https://github.com/jqlang/jq/releases/download/jq-1.7.1/jq-linux-amd64", 2319424),
    "npm": ("https://registry.npmjs.org/typescript/-/typescript-5.8.3.tgz", 4250436),
    "crates": ("https://static.crates.io/crates/syn/syn-2.0.100.crate", 297947),
    "pypi": ("https://pypi.org/packages/source/p/packaging/packaging-24.2.tar.gz", 163950),
}
METRICS = {"sha256_single_mib_s", "sha256_all_mib_s", "copy_mib_s", "deflate_mib_s",
           "inflate_mib_s", "create_stat_delete_files_s", "direct_read_mib_s",
           "direct_write_mib_s", "random_read_iops", "random_write_iops",
           "fsync_median_us", "fsync_p95_us", "probe_ms", "openssl_major", "zlib_major"}
METRICS.update(f"{host}_{key}" for host in ENDPOINTS for key in
               ("http", "dns_us", "connect_us", "tls_us", "first_byte_us", "total_us", "bytes"))


def throughput(fn, units, seconds=0.8):
    count = 0
    start = time.perf_counter()
    while True:
        fn()
        count += 1
        elapsed = time.perf_counter() - start
        if elapsed >= seconds:
            return round(units*count/elapsed, 2)


def hashing(buf, n):
    barrier = threading.Barrier(n, timeout=10)
    def worker(_):
        barrier.wait()
        return throughput(lambda: hashlib.sha256(buf).digest(), len(buf)/MIB, 1.5)
    with ThreadPoolExecutor(max_workers=n) as pool:
        return round(sum(pool.map(worker, range(n))), 2)


def storage(out, directory, buf):
    def metadata():
        for i in range(128):
            f = directory/str(i)
            f.touch()
            f.stat()
            f.unlink()
    out["create_stat_delete_files_s"] = throughput(metadata, 128, 0.4)
    with (directory/"sync").open("wb", buffering=0) as f:
        samples = []
        for _ in range(64):
            start = time.perf_counter_ns()
            f.write(buf[:4096])
            os.fsync(f.fileno())
            samples.append((time.perf_counter_ns()-start)//1000)
        out["fsync_median_us"] = statistics.median(samples)
        out["fsync_p95_us"] = sorted(samples)[60]
    if not hasattr(os, "O_DIRECT"):
        return
    rng = random.Random(42)
    with mmap.mmap(-1, MIB) as page:
        page[:] = buf[:MIB]
        fd = os.open(directory/"blocks", os.O_RDWR | os.O_CREAT | os.O_DIRECT, 0o600)
        try:
            for i in range(64):
                if os.pwrite(fd, page, i*MIB) != MIB:
                    raise OSError("short prefill")
            for size, name in [(MIB, "direct"), (4096, "random")]:
                for write in [False, True]:
                    pos = 0
                    def op():
                        nonlocal pos
                        offset = rng.randrange(16384)*4096 if size == 4096 else (pos % 64)*MIB
                        pos += 1
                        with memoryview(page)[:size] as block:
                            length = os.pwrite(fd, block, offset) if write else os.preadv(fd, [block], offset)
                        if length != size:
                            raise OSError("short transfer")
                    label = name + ("_write" if write else "_read")
                    out[label + ("_iops" if size == 4096 else "_mib_s")] = throughput(op, 1)
        finally:
            os.close(fd)


def fetch(out, host, url, expected):
    fmt = "%{http_code} %{time_namelookup} %{time_connect} %{time_appconnect} %{time_starttransfer} %{time_total} %{size_download}"
    p = subprocess.run(["curl", "-q", "-sL", "--proto", "=https", "--max-redirs", "5",
                        "--max-time", "10", "--max-filesize", str(expected), "-o", os.devnull,
                        "-w", fmt, url], capture_output=True, text=True, timeout=12)
    if p.returncode:
        return
    status, *times, size = p.stdout.split()
    out[host+"_http"] = int(status)
    if status == "200" and int(size) == expected:
        out[host+"_bytes"] = int(size)
        for key, value in zip(("dns", "connect", "tls", "first_byte", "total"), times):
            out[host+"_"+key+"_us"] = round(float(value)*1e6)


def probe():
    import ssl
    start = time.perf_counter()
    info = machine()
    m = dict(openssl_major=ssl.OPENSSL_VERSION_INFO[0], zlib_major=int(zlib.ZLIB_RUNTIME_VERSION.split('.')[0]))
    buf = random.Random(1).randbytes(4*MIB)
    m["sha256_single_mib_s"] = hashing(buf, 1)
    m["sha256_all_mib_s"] = hashing(buf, int(info["cores"]))
    a, b = bytearray(128*MIB), bytearray(128*MIB)
    b[:] = a
    m["copy_mib_s"] = throughput(lambda: b.__setitem__(slice(None), a), 128)
    del a, b
    corpus = b"".join(buf[i:i+1024]*4 for i in range(0, len(buf), 1024))
    packed = zlib.compress(corpus, 3)
    m["deflate_mib_s"] = throughput(lambda: zlib.compress(corpus, 3), len(corpus)/MIB)
    m["inflate_mib_s"] = throughput(lambda: zlib.decompress(packed), len(corpus)/MIB)
    with tempfile.TemporaryDirectory(dir=".") as d:
        try:
            storage(m, Path(d), buf)
        except OSError:
            # Unsupported direct I/O must never silently become page-cache performance.
            print("Storage test incomplete")
    for host, (url, size) in ENDPOINTS.items():
        try:
            fetch(m, host, url, size)
        except (OSError, ValueError, subprocess.TimeoutExpired):
            print("Endpoint unavailable", host)
    m["probe_ms"] = round((time.perf_counter()-start)*1000)
    return dict(machine=info, metrics=m)


if __name__ == "__main__":
    Path("sample.json").write_text(json.dumps(probe()))
