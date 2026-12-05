# EcoBuy - Comparison Documents

## 1. Cloud provider comparison for this solution

| Capability | Azure (used) | AWS equivalent | GCP equivalent |
|---|---|---|---|
| Auto-scaling VM group | Virtual Machine Scale Sets | EC2 Auto Scaling Group + Launch Template | Managed Instance Group + Instance Template |
| Scaling policy | Azure Autoscale (metric rules, schedules, predictive) | Target tracking / step / predictive scaling | Autoscaler (CPU / LB utilisation / schedules) |
| L4 load balancer | Standard Load Balancer | Network Load Balancer | External passthrough Network LB |
| L7 load balancer | Application Gateway / Front Door | Application Load Balancer | External Application LB |
| Bootstrapping | cloud-init custom data | EC2 user data | startup-script metadata |
| Metrics & dashboards | Azure Monitor + Workbooks | CloudWatch metrics + dashboards | Cloud Monitoring dashboards |
| App telemetry | Application Insights (OpenTelemetry) | CloudWatch Application Signals / X-Ray | Cloud Trace + Logging |
| IaC | Bicep / ARM | CloudFormation / CDK | Deployment Manager / Terraform |
| Burst VM family | B-series (blocked on trial) / D2as_v5 used | t3 / t4g | e2-micro / e2-small |
| Free tier for this design | $200 / 30-day credit; B1s 750 h (12 months) | 750 h t3.micro (legacy) / $100-200 credits | e2-micro always free (1 VM) |

**Why Azure here:** the AWS account available for the project was blocked by an organisation policy, and the Azure Free Trial had working credit. Functionally the three designs are equivalent; the rubric's "CloudWatch/Monitor" hint maps to Azure Monitor.

## 2. Design alternatives considered

| Option | Pros | Cons | Decision |
|---|---|---|---|
| **VMSS + Standard LB (chosen)** | full OS control, matches the rubric (instances + LB + autoscale), cheapest L4 LB | no TLS termination or WAF at L4 | chosen for the prototype |
| VMSS + Application Gateway v2 | TLS, WAF, path routing, cookie affinity | ~$0.25/h minimum (~$180/month) | production upgrade |
| App Service (S1+) with autoscale | no OS patching, built-in TLS and deployment slots | autoscale needs Standard tier (~$70/month); less control | good PaaS alternative |
| Azure Container Apps | scale to zero, HTTP-based autoscale, revisions | containerisation effort | used in the capstone (Mod 8) |
| Fixed 2-VM fleet | simple | saturated for 325 min in the 14-day simulation | rejected |
| Peak-sized 6-VM fleet | never saturated | 2.7x the cost of auto-scaling | rejected |

## 3. Scaling metric comparison

| Metric | Fits when | Drawback |
|---|---|---|
| **CPU % (chosen)** | CPU-bound app (our `/api/compute`) | lags I/O-bound workloads |
| Requests per instance | web tiers with uniform requests | needs an L7 LB metric |
| Response time | user-experience SLOs | noisy; latency can stem from dependencies |
| Schedule | predictable sales events | does not react to surprises (combine with metric rules) |
| Predictive autoscale | recurring daily patterns | needs about 7 days of history |

## 4. Fixed vs auto-scaled results (from the datasets)

| | Fixed 2 VMs | Peak-sized 6 VMs | Auto-scaled 2-6 |
|---|---|---|---|
| Cost (14 days) | $66.19 | $181.78 | $68.33 |
| Minutes CPU > 80 % | 325 | 0 | 0 |
| Worst p95 latency | 1,226 ms | 120 ms | 120 ms |
