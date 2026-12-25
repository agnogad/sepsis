#!/usr/bin/env python3
"""Multi-concurrency HTTP/1.1 benchmark for sepsis (and Go net/http comparison)."""
import concurrent.futures
import http.client
import socket
import sys
import time


def percentile(values, p):
    if not values:
        return 0.0
    s = sorted(values)
    idx = min(len(s) - 1, int(len(s) * p))
    return s[idx]


def run_worker(host, port, path, n_reqs, keep_alive, extra_headers):
    latencies = []
    ok = 0
    err = 0
    headers = dict(extra_headers or {})
    if keep_alive:
        headers["Connection"] = "keep-alive"
        conn = http.client.HTTPConnection(host, port, timeout=5)
        for _ in range(n_reqs):
            t0 = time.perf_counter()
            try:
                conn.request("GET", path, headers=headers)
                resp = conn.getresponse()
                resp.read()
                if resp.status == 200:
                    ok += 1
                else:
                    err += 1
            except Exception:
                err += 1
                try:
                    conn.close()
                except Exception:
                    pass
                conn = http.client.HTTPConnection(host, port, timeout=5)
            latencies.append((time.perf_counter() - t0) * 1000.0)
        conn.close()
    else:
        headers["Connection"] = "close"
        for _ in range(n_reqs):
            t0 = time.perf_counter()
            try:
                conn = http.client.HTTPConnection(host, port, timeout=5)
                conn.request("GET", path, headers=headers)
                resp = conn.getresponse()
                resp.read()
                conn.close()
                if resp.status == 200:
                    ok += 1
                else:
                    err += 1
            except Exception:
                err += 1
            latencies.append((time.perf_counter() - t0) * 1000.0)
    return ok, err, latencies


def bench(label, host, port, path, concurrency, total_reqs, keep_alive, extra_headers=None):
    per_worker = max(1, total_reqs // concurrency)
    actual_total = per_worker * concurrency
    t0 = time.perf_counter()
    all_lats = []
    total_ok = 0
    total_err = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as ex:
        futs = [
            ex.submit(run_worker, host, port, path, per_worker, keep_alive, extra_headers)
            for _ in range(concurrency)
        ]
        for f in concurrent.futures.as_completed(futs):
            ok, err, lats = f.result()
            total_ok += ok
            total_err += err
            all_lats.extend(lats)
    dt = time.perf_counter() - t0
    rps = total_ok / dt if dt > 0 else 0.0
    p50 = percentile(all_lats, 0.50)
    p95 = percentile(all_lats, 0.95)
    p99 = percentile(all_lats, 0.99)
    ka = "KA=on " if keep_alive else "KA=off"
    print(f"{label:12s} | c={concurrency:2d} | {ka} | {path:14s} | ok={total_ok:4d}/{actual_total:4d} err={total_err:2d} | {rps:8.0f} req/s | p50={p50:5.2f}ms p95={p95:5.2f}ms p99={p99:5.2f}ms")


def main():
    if len(sys.argv) < 3:
        print("usage: bench.py <label> <port>")
        sys.exit(2)
    label = sys.argv[1]
    port = int(sys.argv[2])
    host = "127.0.0.1"
    # Verify port is listening
    with socket.create_connection((host, port), timeout=2):
        pass
    for c in (1, 10, 50):
        bench(label, host, port, "/ping", c, 300, True)
    bench(label, host, port, "/ping", 1, 200, False)
    bench(label, host, port, "/ping", 10, 200, False)


if __name__ == "__main__":
    main()
