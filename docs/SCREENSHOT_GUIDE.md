# EcoBuy - Screenshot Checklist & Capture Guide

> **Already done for you:** the web application screenshots (#1, #3, #18) were captured from the live deployment into `docs/screenshots/web-*.png` and are embedded in **REPORT Appendix A** (and REPORT.pdf). #4 (second instance) can be captured during a load test if you want it; #17 is a terminal screenshot.
> **You only need the Azure portal screenshots** (the remaining rows). Save them in `docs/screenshots/` and paste them into *Appendix B* of `docs/REPORT.md` like this: `![Resource group](screenshots/02-resource-group.png)`, then run `python ../_shared/md2pdf.py docs/REPORT.md` to rebuild the PDF.

Use **Win + Shift + S** (Snipping Tool) and save the files in `docs/screenshots/` with the names below. Sign in to https://portal.azure.com first. Resource group: **rg-ecobuy-compute**.

| # | File name | Rubric | Where / how to capture | What must be visible |
|---|---|---|---|---|
| 1 | `01-architecture.png` | Task 1 | Already generated: `docs/architecture.png` | diagram |
| 2 | `02-resource-group.png` | Task 2 | Portal -> Resource groups -> rg-ecobuy-compute -> Overview | all resources (vmss, lb, pip, vnet, nsg, appi, law, autoscale, alerts, workbook) + **Tags** |
| 3 | `03-app-browser.png` | Task 2 | Open the app URL (`deployment-outputs.txt`) in a browser | storefront + badge "Served by ecobuy-web-vmss_N" + the URL bar |
| 4 | `04-app-other-instance.png` | Task 3 | Press Ctrl+F5 until the badge shows the other instance (during or right after a load test, when 2 instances exist) | different instance name |
| 5 | `05-vmss-instances.png` | Task 2/3 | VM scale set **ecobuy-web-vmss** -> Instances (during the load test peak) | 2 instances, status Running, health |
| 6 | `06-autoscale-rules.png` | Task 3 | ecobuy-web-vmss -> **Scaling** (or Monitor -> Autoscale -> ecobuy-autoscale) | min 1 / max 2, CPU > 60 % +1, CPU < 25 % -1 |
| 7 | `07-autoscale-history.png` | Task 3 | Scaling -> **Run history** tab (time range: last 24 h) | the scale-up (1->2) and scale-down (2->1) events |
| 8 | `08-lb-rules-probe.png` | Task 3 | Load balancer **ecobuy-lb** -> Load balancing rules, then Health probes | rule http :80, probe /health 5 s |
| 9 | `09-lb-backend-pool.png` | Task 3 | ecobuy-lb -> Backend pools -> web-pool | VMSS instances in the pool |
| 10 | `10-nsg-rules.png` | Security | Network security group **ecobuy-web-nsg** -> Inbound security rules | only 80 + AzureLoadBalancer, no 22 |
| 11 | `11-metrics-cpu.png` | Task 4 | ecobuy-web-vmss -> **Metrics** -> Percentage CPU (Avg), time range around the test | CPU spike and drop |
| 12 | `12-workbook.png` | Task 4 | Monitor -> Workbooks -> **EcoBuy Compute Dashboard** | CPU, instance count, requests by instance, latency |
| 13 | `13-appinsights-perf.png` | Task 4 | Application Insights **ecobuy-appi** -> Performance | operations, durations |
| 14 | `14-appinsights-logs.png` | Task 4 | ecobuy-appi -> Logs -> run the query below -> Chart | requests per minute per instance |
| 15 | `15-alerts.png` | Task 4 | Monitor -> Alerts -> **Alert rules** | 4 ecobuy-* rules enabled |
| 16 | `16-cost-analysis.png` | Task 5 | Resource group -> **Cost Management -> Cost analysis**, group by *Resource* (cost appears after 24-48 h) | cost per resource |
| 17 | `17-loadtest-console.png` | Task 6 | terminal running `scripts/load_test.py` (or open `results/loadtest_console.log`) | phases, latency, two instances |
| 18 | `18-results-charts.png` | Task 6 | open `results/cpu_vs_instances.png` and `results/latency_over_time.png` | charts |

KQL for screenshot 14:
```kusto
requests
| where timestamp > ago(1d)
| summarize requests=count() by bin(timestamp, 1m), cloud_RoleInstance
| render timechart
```

**Tips**
* Set the portal time range to the load-test window (results/performance_summary.md shows the UTC times; IST = UTC + 5:30).
* For screenshots 4, 5 and 9 you need 2 instances. Start `python scripts/load_test.py --url <appUrl>` and capture 8-12 minutes in.
* Crop out your e-mail address and subscription ID if you share the report publicly.
