# EcoBuy Web App - API Reference

Base URL: `http://ecobuy-qksywwdcairku.southindia.cloudapp.azure.com` (see `deployment-outputs.txt`)
Authentication: none (public storefront demo). Every response includes the header `X-Served-By: <instance name>`.

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | HTML storefront showing the serving instance, VM size and fault domain |
| GET | `/health` | Load-balancer health probe |
| GET | `/api/products` | Product catalogue |
| GET | `/api/info` | Instance metadata (Azure IMDS) and process uptime |
| GET | `/api/compute?n=<rounds>` | CPU-bound workload used for load testing |

### GET /health
```json
200 OK
{"status": "ok", "instance": "ecobuy-web-vmss_0"}
```

### GET /api/products
```json
{"products": [{"id": 1, "name": "Bamboo Toothbrush (4-pack)", "price": 6.99, "category": "Personal Care"}, ...],
 "served_by": "ecobuy-web-vmss_0"}
```

### GET /api/info
```json
{"instance_id": "ecobuy-web-vmss_0", "az": "fault-domain 0", "instance_type": "Standard_D2as_v5",
 "uptime_s": 5321, "load_1m": 0.12}
```

### GET /api/compute
| Query param | Type | Default | Range | Meaning |
|---|---|---|---|---|
| `n` | int | 20000 | 1 - 500000 | rounds of SHA-256 hashing (about 0.5 µs each) |

```bash
curl "http://<host>/api/compute?n=150000"
```
```json
{"rounds": 150000, "digest": "5b1c0e...", "served_by": "ecobuy-web-vmss_1", "az": "fault-domain 1", "work_ms": 96.4}
```

### Logging format (`/var/log/ecobuy/app.log`, one JSON line per request)
```json
{"ts": "2026-12-05T09:40:11", "instance": "ecobuy-web-vmss_1", "az": "fault-domain 1", "method": "GET",
 "path": "/api/compute", "status": 200, "latency_ms": 101.3, "client": "49.36.x.x"}
```
Request telemetry is also exported to Application Insights (`requests` table) through OpenTelemetry.
