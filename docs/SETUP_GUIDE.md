# EcoBuy - Step-by-step Setup & Usage Guide

## 0. What you get
A Flask storefront running on an Azure **VM Scale Set** behind a **Standard Load Balancer**, with **CPU autoscale**, **Application Insights**, **alerts** and a **workbook dashboard**. Everything is created by one script.

## 1. Prerequisites (one-time)
| Tool | Check | Install |
|---|---|---|
| Azure subscription (Free Trial is fine) | `az account show` | https://azure.microsoft.com/free |
| Azure CLI 2.60+ | `az version` | https://aka.ms/installazurecli |
| Bicep | `az bicep version` | `az bicep install` |
| Python 3.10+ | `python --version` | python.org |
| Git Bash (Windows) or any bash | `bash --version` | git-scm.com |

```bash
az login
pip install requests pandas matplotlib tabulate
```

## 2. Deploy
```bash
cd mod2-compute-ecobuy
python data/generate_datasets.py        # creates the two datasets (already included)
./scripts/deploy.sh                      # 6-8 minutes
# optional e-mail alerts:  ALERT_EMAIL=you@example.com ./scripts/deploy.sh
# optional region:         LOCATION=centralindia ./scripts/deploy.sh
```
The script creates the resource group `rg-ecobuy-compute`, deploys `infra/main.bicep`, waits until the app answers through the load balancer and writes `deployment-outputs.txt`:
```
appUrl=http://ecobuy-xxxx.southindia.cloudapp.azure.com
vmss=ecobuy-web-vmss   appInsights=ecobuy-appi   autoscale=ecobuy-autoscale
```

## 3. Use the app
* Open `appUrl` in a browser. The badge shows which instance served you (Ctrl+F5 opens a new connection and may land on another instance).
* API examples:
```bash
URL=$(grep appUrl deployment-outputs.txt | cut -d= -f2)
curl $URL/health
curl $URL/api/products
curl $URL/api/info
curl "$URL/api/compute?n=200000"
```

## 4. Trigger auto-scaling (load test)
```bash
python scripts/load_test.py --url $URL          # 22 min, writes results/loadtest_requests.csv
python scripts/load_test.py --url $URL --scale 0.4   # shorter run (about 9 min)
```
Watch in the portal while it runs: **VM scale set -> Instances** (a 2nd instance appears about 6 min into the peak) and **Monitor -> Autoscale -> ecobuy-autoscale -> Run history**.

## 5. Produce the analysis and charts
Wait **15 minutes after the test** so scale-in shows up, then:
```bash
python scripts/analyze.py
```
Outputs in `results/`: `performance_summary.md`, `cpu_vs_instances.png`, `latency_over_time.png`, `requests_by_instance.png`, `capacity_analysis.png`, `cost_model.json`.

## 6. Monitoring
* Portal -> **Monitor -> Workbooks -> EcoBuy Compute Dashboard**
* Portal -> **Application Insights `ecobuy-appi`** -> Live metrics / Performance / Failures / Logs. Sample KQL:
```kusto
requests | summarize count(), avg(duration) by bin(timestamp, 1m), cloud_RoleInstance | render timechart
```
* Portal -> **Monitor -> Alerts** for the 4 alert rules.
* VM logs without SSH: `az vmss run-command invoke -g rg-ecobuy-compute -n ecobuy-web-vmss --instance-id 0 --command-id RunShellScript --scripts "tail -n 20 /var/log/ecobuy/app.log"`

## 7. Change the app
Edit `app/app.py`, then run `./scripts/update_app.sh` (redeploys and rolls instances to the new model).

## 8. Costs & teardown
Running cost is about **$2.70/day** (1 x D2as_v5 + Standard LB + public IP; a 2nd VM only while scaled out). It is charged against Free Trial credit. When finished:
```bash
./scripts/teardown.sh      # deletes rg-ecobuy-compute
```

## Troubleshooting
| Symptom | Fix |
|---|---|
| `SkuNotAvailable` / quota error | the trial allows 4 vCPU per region and few sizes: try `LOCATION=centralindia` or set `vmSize` in `infra/main.bicep` |
| App not answering after deploy | cloud-init takes 2-3 min. Check boot diagnostics in the portal (VMSS -> Instances -> Boot diagnostics) |
| No scale-out | CPU must stay above 60 % for 5 min. Use the full load test (24 users) |
