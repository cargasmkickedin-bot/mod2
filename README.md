# Assignment 2 - Compute Solution (EcoBuy) on Azure

Auto-scaling, load-balanced compute environment for a flash-sale e-commerce workload.

| | |
|---|---|
| **Live app** | http://ecobuy-qksywwdcairku.southindia.cloudapp.azure.com |
| **Cloud / region** | Microsoft Azure, South India · resource group `rg-ecobuy-compute` |
| **Stack** | VM Scale Set (Ubuntu 22.04, D2as_v5) · Standard Load Balancer · Azure Autoscale · App Insights · Log Analytics · Bicep |
| **Key result** | Autoscale 1->2 instances during the flash sale: CPU 94 % -> 64 %, p50 latency -30 %, throughput +37 %, 0.01 % errors |

## Folder map
```
app/                 Flask storefront (gunicorn) + requirements
data/                generate_datasets.py, ecommerce_traffic.csv, system_metrics.json
infra/main.bicep     all Azure resources (IaC)
scripts/             deploy.sh · load_test.py · analyze.py · update_app.sh · teardown.sh
results/             load-test raw data, performance_summary.md, charts, cost_model.json
docs/                REPORT (+pdf) · SETUP_GUIDE · SCREENSHOT_GUIDE · COMPARISON · API · architecture.png
```

## Quick start
```bash
az login
./scripts/deploy.sh
python scripts/load_test.py --url <appUrl>
python scripts/analyze.py
```
Full instructions: [docs/SETUP_GUIDE.md](docs/SETUP_GUIDE.md) · Report: [docs/REPORT.md](docs/REPORT.md) ([PDF](docs/REPORT.pdf)) · Screenshots to take: [docs/SCREENSHOT_GUIDE.md](docs/SCREENSHOT_GUIDE.md) · Comparisons: [docs/COMPARISON.md](docs/COMPARISON.md) · API: [docs/API.md](docs/API.md)

## Deliverables checklist
| Deliverable | Where |
|---|---|
| Architecture diagram & compute overview | `docs/architecture.png`, REPORT section 1-2 |
| Deployed web app screenshots & test results | SCREENSHOT_GUIDE #3-5, `results/performance_summary.md` |
| Configuration files / scripts | `infra/main.bicep`, `scripts/` |
| Auto-scaling & monitoring proof | `results/cpu_vs_instances.png`, SCREENSHOT_GUIDE #6-15 |
| Performance analysis & cost report | REPORT sections 3 and 5, `results/cost_model.json` |
| Concise documentation (max 4 pages) | `docs/REPORT.pdf` |
| Source code & datasets | this folder (`app/`, `data/`) |

**Cost note:** about $2.70/day while running (Free Trial credit). Run `./scripts/teardown.sh` when you are done.
