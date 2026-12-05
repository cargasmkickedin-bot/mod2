"""Performance + capacity analysis for EcoBuy.

1. Live test analysis: joins results/loadtest_requests.csv with Azure Monitor metrics (VMSS CPU, autoscale
   observed capacity) and the autoscale activity log -> charts + results/performance_summary.md
2. Dataset analysis: ecommerce_traffic.csv + system_metrics.json -> fixed vs auto-scaled fleet comparison and
   monthly cost model -> results/capacity_analysis.png, results/cost_model.json

Usage: python scripts/analyze.py            (needs 'az login'; reads deployment-outputs.txt)
"""
import json
import subprocess
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"
RES.mkdir(exist_ok=True)
AZ = "az.cmd" if subprocess.run("where az.cmd", shell=True, capture_output=True).returncode == 0 else "az"
PRICE_PER_HOUR = 0.086      # Standard_D2as_v5 Linux pay-as-you-go, South India (approx. USD)
LB_PER_HOUR = 0.025         # Standard Load Balancer, first 5 rules


def az(*args):
    out = subprocess.run([AZ, *args, "-o", "json"], capture_output=True, text=True)
    if out.returncode:
        raise RuntimeError(out.stderr)
    return json.loads(out.stdout or "null")


def metric_series(resource_id, metric, start, end, agg="Average"):
    data = az("monitor", "metrics", "list", "--resource", resource_id, "--metric", metric, "--interval", "PT1M",
              "--aggregation", agg, "--start-time", start, "--end-time", end)
    pts = data["value"][0]["timeseries"][0]["data"] if data["value"][0]["timeseries"] else []
    return pd.Series({pd.Timestamp(p["timeStamp"]): p.get(agg.lower()) for p in pts}, dtype="float64")


def live_analysis():
    req_file = RES / "loadtest_requests.csv"
    if not req_file.exists():
        print("No load test results yet - skipping live analysis")
        return
    outs = dict(l.strip().split("=", 1) for l in (ROOT / "deployment-outputs.txt").read_text().splitlines() if "=" in l)
    rg = outs["resourceGroup"]
    df = pd.read_csv(req_file, parse_dates=["ts"])
    phases = json.loads((RES / "loadtest_phases.json").read_text())
    start = (df.ts.min() - pd.Timedelta(minutes=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
    end = (df.ts.max() + pd.Timedelta(minutes=15)).strftime("%Y-%m-%dT%H:%M:%SZ")

    vmss_id = az("vmss", "show", "-g", rg, "-n", outs["vmss"], "--query", "id")
    as_id = az("monitor", "autoscale", "show", "-g", rg, "-n", outs["autoscale"], "--query", "id")
    cpu = metric_series(vmss_id, "Percentage CPU", start, end)
    cap = metric_series(as_id, "ObservedCapacity", start, end)
    events = az("monitor", "activity-log", "list", "-g", rg, "--start-time", start, "--end-time", end,
                "--query", "[?contains(operationName.value, 'Autoscale')].{t:eventTimestamp,op:operationName.localizedValue,"
                           "status:status.value,desc:properties.description}")
    seen, scale_events = set(), []
    for e in sorted(events, key=lambda x: x["t"]):
        if e["status"] == "Succeeded" and (e["t"][:19], e["op"]) not in seen:
            seen.add((e["t"][:19], e["op"]))
            scale_events.append(e)

    # ---- chart 1: CPU vs instances
    fig, ax1 = plt.subplots(figsize=(11, 4.5))
    ax1.plot(cpu.index, cpu.values, color="#d62728", label="VMSS avg CPU %")
    ax1.axhline(60, ls="--", color="#d62728", alpha=.5, label="scale-out threshold 60%")
    ax1.axhline(25, ls=":", color="#1f77b4", alpha=.5, label="scale-in threshold 25%")
    ax1.set_ylabel("CPU %"); ax1.set_ylim(0, 105)
    ax2 = ax1.twinx()
    if not cap.empty:
        ax2.step(cap.index, cap.values, where="post", color="#2ca02c", lw=2.5, label="instances (observed capacity)")
    ax2.set_ylabel("instances"); ax2.set_ylim(0, 3)
    for p in phases:
        ax1.axvspan(pd.Timestamp(p["start"]), pd.Timestamp(p["end"]), alpha=.06 if "peak" not in p["phase"] else .15, color="orange")
    for e in scale_events:
        ax1.axvline(pd.Timestamp(e["t"]), color="green", alpha=.6)
    h1, l1 = ax1.get_legend_handles_labels(); h2, l2 = ax2.get_legend_handles_labels()
    ax1.legend(h1 + h2, l1 + l2, loc="upper left", fontsize=8)
    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    ax1.set_title("EcoBuy load test - CPU vs scale-set instances (shaded = flash-sale peak)")
    fig.tight_layout(); fig.savefig(RES / "cpu_vs_instances.png", dpi=130); plt.close(fig)

    # ---- chart 2: latency
    df["minute"] = df.ts.dt.floor("min")
    lat = df.groupby("minute").latency_ms.quantile([.5, .95]).unstack()
    rpm = df.groupby("minute").size()
    fig, ax = plt.subplots(figsize=(11, 4))
    ax.plot(lat.index, lat[0.5], label="p50 latency (ms)")
    ax.plot(lat.index, lat[0.95], label="p95 latency (ms)")
    ax.set_ylabel("ms"); ax.legend(loc="upper left")
    axb = ax.twinx(); axb.bar(rpm.index, rpm.values, width=1 / 1440 * .8, alpha=.2, color="gray"); axb.set_ylabel("requests / min")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    ax.set_title("Client-observed response time and throughput")
    fig.tight_layout(); fig.savefig(RES / "latency_over_time.png", dpi=130); plt.close(fig)

    # ---- chart 3: distribution by instance
    by = df[df.served_by != ""].groupby(["minute", "served_by"]).size().unstack(fill_value=0)
    ax = by.plot.area(figsize=(11, 3.8), alpha=.7)
    ax.set_title("Requests per minute served by each instance (load balancer distribution)")
    ax.set_xlabel(""); plt.tight_layout(); plt.savefig(RES / "requests_by_instance.png", dpi=130); plt.close()

    # ---- summary
    first_scale = min((pd.Timestamp(e["t"]) for e in scale_events if "up" in e["op"].lower()), default=None)
    rows = []
    for p in phases:
        s, e = pd.Timestamp(p["start"]), pd.Timestamp(p["end"])
        d = df[(df.ts >= s) & (df.ts <= e)]
        c = cpu[(cpu.index >= s) & (cpu.index <= e)]
        k = cap[(cap.index >= s) & (cap.index <= e)]
        rows.append({"phase": p["phase"], "users": p["virtual_users"], "requests": len(d),
                     "rps": round(len(d) / max(1, (e - s).total_seconds()), 2),
                     "p50_ms": round(d.latency_ms.median(), 0), "p95_ms": round(d.latency_ms.quantile(.95), 0),
                     "errors": int((d.status >= 500).sum()), "avg_cpu": round(c.mean(), 1) if len(c) else None,
                     "max_instances": int(k.max()) if len(k) else None})
    tbl = pd.DataFrame(rows)
    peak = df[df.phase == "flash-sale peak"]
    if first_scale is not None:
        before = peak[peak.ts < first_scale + pd.Timedelta(minutes=2)]
        after = peak[peak.ts >= first_scale + pd.Timedelta(minutes=4)]
        cpu_before = cpu[(cpu.index < first_scale) & (cpu.index >= pd.Timestamp(phases[2]["start"]))].mean()
        cpu_after = cpu[(cpu.index >= first_scale + pd.Timedelta(minutes=4)) & (cpu.index <= pd.Timestamp(phases[2]["end"]))].mean()
    md = ["# EcoBuy - Performance Test Results", "",
          f"Test window: {df.ts.min():%Y-%m-%d %H:%M} - {df.ts.max():%H:%M} UTC, {len(df)} requests, "
          f"{int((df.status >= 500).sum())} errors ({(df.status >= 500).mean() * 100:.2f}%).", "",
          "## Per-phase results", "", tbl.to_markdown(index=False), "", "## Scaling events (Azure activity log)", ""]
    md += [f"- {pd.Timestamp(e['t']):%H:%M:%S} UTC - {e['op']} - {e['desc'] or ''}".strip() for e in scale_events] or ["- none recorded"]
    if first_scale is not None:
        md += ["", "## Before vs after scale-out (flash-sale peak)", "",
               "| metric | before scale-out (1 instance) | after scale-out (2 instances) |", "|---|---|---|",
               f"| avg CPU % | {cpu_before:.1f} | {cpu_after:.1f} |",
               f"| p50 latency ms | {before.latency_ms.median():.0f} | {after.latency_ms.median():.0f} |",
               f"| p95 latency ms | {before.latency_ms.quantile(.95):.0f} | {after.latency_ms.quantile(.95):.0f} |",
               f"| throughput req/s | {len(before) / max(1, (before.ts.max() - before.ts.min()).total_seconds()):.2f} | "
               f"{len(after) / max(1, (after.ts.max() - after.ts.min()).total_seconds()):.2f} |"]
    md += ["", "![CPU vs instances](cpu_vs_instances.png)", "", "![Latency](latency_over_time.png)", "",
           "![Distribution](requests_by_instance.png)"]
    (RES / "performance_summary.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md[:30]))


def dataset_analysis():
    t = pd.read_csv(ROOT / "data/ecommerce_traffic.csv", parse_dates=["timestamp"])
    m = json.loads((ROOT / "data/system_metrics.json").read_text())
    s = pd.DataFrame([{"ts": pd.Timestamp(x["timestamp"]), "fixed_cpu": x["fixed_fleet"]["cpu_percent"],
                       "auto_cpu": x["autoscaled_fleet"]["cpu_percent"], "auto_n": x["autoscaled_fleet"]["instances"],
                       "fixed_p95": x["fixed_fleet"]["p95_latency_ms"], "auto_p95": x["autoscaled_fleet"]["p95_latency_ms"]}
                      for x in m["samples"]])
    fig, axs = plt.subplots(3, 1, figsize=(12, 9), sharex=True)
    axs[0].plot(t.timestamp, t.page_views, color="#6a3d9a"); axs[0].set_ylabel("page views / h")
    axs[0].set_title("14-day EcoBuy traffic (flash sale on day 11) and simulated fleet behaviour")
    axs[1].plot(s.ts, s.fixed_cpu, label="fixed 2-instance fleet", alpha=.7)
    axs[1].plot(s.ts, s.auto_cpu, label="auto-scaled fleet (2-6)", alpha=.7)
    axs[1].axhline(80, color="red", ls="--", lw=.8); axs[1].set_ylabel("CPU %"); axs[1].legend(fontsize=8)
    axs[2].step(s.ts, s.auto_n, where="post", color="green"); axs[2].set_ylabel("instances (auto)")
    fig.tight_layout(); fig.savefig(RES / "capacity_analysis.png", dpi=120); plt.close(fig)

    hours = len(s) / 12
    inst_hours_auto = s.auto_n.sum() / 12
    peak_n = int(s.auto_n.max())
    cost = {
        "assumptions": {"vm": "Standard_D2as_v5", "vm_usd_per_hour": PRICE_PER_HOUR, "lb_usd_per_hour": LB_PER_HOUR,
                        "period_hours": hours},
        "fixed_peak_sized_fleet": {"instances": peak_n, "instance_hours": peak_n * hours,
                                   "usd": round(peak_n * hours * PRICE_PER_HOUR + hours * LB_PER_HOUR, 2)},
        "fixed_min_fleet_2": {"instances": 2, "instance_hours": 2 * hours,
                              "usd": round(2 * hours * PRICE_PER_HOUR + hours * LB_PER_HOUR, 2),
                              "minutes_cpu_over_80pct": int((s.fixed_cpu > 80).sum() * 5),
                              "max_p95_latency_ms": float(s.fixed_p95.max())},
        "autoscaled_fleet": {"instance_hours": round(inst_hours_auto, 1),
                             "usd": round(inst_hours_auto * PRICE_PER_HOUR + hours * LB_PER_HOUR, 2),
                             "minutes_cpu_over_80pct": int((s.auto_cpu > 80).sum() * 5),
                             "max_p95_latency_ms": float(s.auto_p95.max())},
    }
    cost["saving_vs_peak_sized_pct"] = round(100 * (1 - cost["autoscaled_fleet"]["usd"] / cost["fixed_peak_sized_fleet"]["usd"]), 1)
    (RES / "cost_model.json").write_text(json.dumps(cost, indent=2))
    print(json.dumps(cost, indent=2))


if __name__ == "__main__":
    dataset_analysis()
    live_analysis()
