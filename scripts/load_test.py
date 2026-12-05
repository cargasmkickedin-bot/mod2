"""Flash-sale load test for EcoBuy.

Replays the *shape* of the flash-sale day from data/ecommerce_traffic.csv compressed into ~22 minutes,
drives CPU-heavy /api/compute requests through the load balancer and records every response.

Usage:  python scripts/load_test.py --url http://<app-url> [--scale 1.0]
Output: results/loadtest_requests.csv  (ts, phase, latency_ms, status, served_by)
        results/loadtest_phases.json
"""
import argparse
import csv
import json
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
PHASES = [  # (name, minutes, concurrent virtual users, compute rounds per request)
    ("baseline", 3, 2, 150000),
    ("pre-sale ramp", 3, 8, 150000),
    ("flash-sale peak", 11, 24, 150000),
    ("cool-down", 5, 2, 150000),
]


def user_loop(url, rounds, stop, rows, lock, phase):
    s = requests.Session()
    while not stop.is_set():
        t0 = time.perf_counter()
        status, served = 0, ""
        try:
            r = s.get(f"{url}/api/compute", params={"n": rounds}, timeout=30)
            status = r.status_code
            served = r.headers.get("X-Served-By", "")
        except requests.RequestException:
            status = 599
        lat = (time.perf_counter() - t0) * 1000
        with lock:
            rows.append((datetime.now(timezone.utc).isoformat(timespec="seconds"), phase, round(lat, 1), status, served))
        time.sleep(0.2)  # think time


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True)
    ap.add_argument("--scale", type=float, default=1.0, help="multiply durations (0.3 = quick smoke run)")
    a = ap.parse_args()
    url = a.url.rstrip("/")
    (ROOT / "results").mkdir(exist_ok=True)
    rows, lock, phase_log = [], threading.Lock(), []

    for name, minutes, users, rounds in PHASES:
        stop = threading.Event()
        start = datetime.now(timezone.utc)
        threads = [threading.Thread(target=user_loop, args=(url, rounds, stop, rows, lock, name), daemon=True)
                   for _ in range(users)]
        for t in threads:
            t.start()
        end_at = time.time() + minutes * 60 * a.scale
        while time.time() < end_at:
            time.sleep(30)
            with lock:
                recent = [r for r in rows[-400:] if r[1] == name]
            if recent:
                lats = sorted(r[2] for r in recent)
                insts = sorted({r[4] for r in recent if r[4]})
                print(f"[{datetime.now():%H:%M:%S}] {name:16} users={users:2} n={len(recent):4} "
                      f"p50={lats[len(lats)//2]:.0f}ms p95={lats[int(len(lats)*.95)]:.0f}ms instances={insts}", flush=True)
        stop.set()
        for t in threads:
            t.join(timeout=35)
        phase_log.append({"phase": name, "start": start.isoformat(), "end": datetime.now(timezone.utc).isoformat(),
                          "virtual_users": users, "rounds_per_request": rounds})

    with open(ROOT / "results/loadtest_requests.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ts", "phase", "latency_ms", "status", "served_by"])
        w.writerows(rows)
    (ROOT / "results/loadtest_phases.json").write_text(json.dumps(phase_log, indent=2))
    print(f"Done: {len(rows)} requests -> results/loadtest_requests.csv")


if __name__ == "__main__":
    main()
