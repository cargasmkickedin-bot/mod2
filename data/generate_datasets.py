"""Generates the two synthetic datasets used by the EcoBuy compute prototype.

1. ecommerce_traffic.csv  - hourly website hits for 14 days incl. a flash-sale surge (day 10)
2. system_metrics.json    - CPU / memory samples (5-min) for a fixed 2-instance fleet vs. an auto-scaled fleet,
                             derived from the traffic so the capacity-planning analysis is consistent.
Run:  python data/generate_datasets.py
"""
import csv
import json
import math
import random
from datetime import datetime, timedelta
from pathlib import Path

random.seed(42)
OUT = Path(__file__).parent
START = datetime(2026, 11, 16)
DAYS = 14
SALE_DAY = 10  # flash sale (0-based day index)

# ---------- 1. hourly traffic ----------
rows = []
for h in range(DAYS * 24):
    ts = START + timedelta(hours=h)
    hour, dow, day = ts.hour, ts.weekday(), h // 24
    diurnal = 0.35 + 0.65 * math.exp(-((hour - 20) ** 2) / 18) + 0.35 * math.exp(-((hour - 12) ** 2) / 8)
    weekend = 1.25 if dow >= 5 else 1.0
    base = 1800 * diurnal * weekend
    event = "normal"
    if day == SALE_DAY and 9 <= hour <= 23:
        surge = 1 + 7.5 * math.exp(-((hour - 13) ** 2) / 6) + 3 * math.exp(-((hour - 20) ** 2) / 4)
        base *= surge
        event = "flash_sale"
    elif day == SALE_DAY - 1 and hour >= 18:
        base *= 1.6
        event = "pre_sale_promo"
    hits = int(base * random.uniform(0.9, 1.1))
    unique = int(hits * random.uniform(0.55, 0.65))
    orders = int(hits * (0.031 if event == "flash_sale" else 0.022) * random.uniform(0.85, 1.15))
    rows.append({"timestamp": ts.isoformat(), "hour": hour, "day_of_week": ts.strftime("%a"),
                 "page_views": hits, "unique_visitors": unique, "orders": orders,
                 "avg_session_sec": round(random.uniform(140, 260), 1), "event": event})

with open(OUT / "ecommerce_traffic.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)

# ---------- 2. system metrics (5-minute samples) ----------
# Capacity model (production projection): one Standard_D2as_v5 handles ~2,600 page views/hour at 70% CPU
# for the full app (catalogue + search + checkout). Production fleet: min 2 / max 6 instances.
PER_INSTANCE_70 = 2600
TARGET_CPU = 50
MIN_I, MAX_I = 2, 6
samples = []
instances = MIN_I
for r in rows:
    ts = datetime.fromisoformat(r["timestamp"])
    for m in range(0, 60, 5):
        pv = r["page_views"] * random.uniform(0.92, 1.08)
        demand_cpu_one = 70 * pv / PER_INSTANCE_70  # CPU% if served by one instance
        fixed_cpu = min(100, demand_cpu_one / 2 + random.uniform(2, 5))
        # target-tracking: desired = ceil(current * cpu / target)
        cpu_now = demand_cpu_one / instances
        desired = max(MIN_I, min(MAX_I, math.ceil(instances * cpu_now / TARGET_CPU)))
        if desired > instances:
            instances = desired            # scale-out is fast
        elif desired < instances and m == 0:
            instances -= 1                 # scale-in is conservative
        scaled_cpu = min(100, demand_cpu_one / instances + random.uniform(2, 5))
        samples.append({
            "timestamp": (ts + timedelta(minutes=m)).isoformat(),
            "page_views_rate_per_hour": round(pv),
            "fixed_fleet": {"instances": 2, "cpu_percent": round(fixed_cpu, 1),
                            "memory_percent": round(min(95, 38 + fixed_cpu * 0.45 + random.uniform(-2, 2)), 1),
                            "p95_latency_ms": round(120 + max(0, fixed_cpu - 60) ** 1.9, 1)},
            "autoscaled_fleet": {"instances": instances, "cpu_percent": round(scaled_cpu, 1),
                                 "memory_percent": round(min(95, 38 + scaled_cpu * 0.45 + random.uniform(-2, 2)), 1),
                                 "p95_latency_ms": round(120 + max(0, scaled_cpu - 60) ** 1.9, 1)},
        })

meta = {"description": "Simulated 5-minute CPU/memory metrics for EcoBuy web tier",
        "instance_type": "Standard_D2as_v5", "capacity_assumption_pageviews_per_hour_at_70pct": PER_INSTANCE_70,
        "autoscaling_policy": {"type": "Azure Autoscale (metric-based)", "metric": "Percentage CPU (VMSS average)",
                               "target": TARGET_CPU, "min": MIN_I, "max": MAX_I}}
with open(OUT / "system_metrics.json", "w") as f:
    json.dump({"metadata": meta, "samples": samples}, f, indent=1)

print(f"ecommerce_traffic.csv: {len(rows)} rows | system_metrics.json: {len(samples)} samples")
