"""EcoBuy sample storefront - lightweight Flask app deployed on an Azure VM Scale Set behind a Standard Load Balancer.

Endpoints
  GET /                 HTML storefront (shows which instance/AZ served the request)
  GET /health           ALB health check
  GET /api/products     product catalogue (JSON)
  GET /api/info         instance metadata + process uptime
  GET /api/compute?n=   CPU-bound work that simulates search/checkout processing (used by the load test)
Every request is logged as one JSON line to /var/log/ecobuy/app.log and, when APPLICATIONINSIGHTS_CONNECTION_STRING
is set, request telemetry, logs and CPU/memory counters are sent to Azure Application Insights (OpenTelemetry).
"""
import hashlib
import json
import logging
import os
import socket
import time
import urllib.request

if os.environ.get("APPLICATIONINSIGHTS_CONNECTION_STRING"):
    from azure.monitor.opentelemetry import configure_azure_monitor
    configure_azure_monitor(logger_name="ecobuy")

from flask import Flask, g, jsonify, render_template_string, request

app = Flask(__name__)
START = time.time()

LOG_DIR = os.environ.get("ECOBUY_LOG_DIR", "/var/log/ecobuy")
try:
    os.makedirs(LOG_DIR, exist_ok=True)
    handler = logging.FileHandler(os.path.join(LOG_DIR, "app.log"))
except OSError:  # local run without permissions
    handler = logging.StreamHandler()
handler.setFormatter(logging.Formatter("%(message)s"))
log = logging.getLogger("ecobuy")
log.setLevel(logging.INFO)
log.addHandler(handler)

PRODUCTS = [
    {"id": 1, "name": "Bamboo Toothbrush (4-pack)", "price": 6.99, "category": "Personal Care"},
    {"id": 2, "name": "Reusable Steel Bottle 1L", "price": 18.50, "category": "Kitchen"},
    {"id": 3, "name": "Organic Cotton Tote", "price": 9.99, "category": "Bags"},
    {"id": 4, "name": "Solar Power Bank 10000mAh", "price": 34.00, "category": "Electronics"},
    {"id": 5, "name": "Beeswax Food Wraps", "price": 12.75, "category": "Kitchen"},
    {"id": 6, "name": "Recycled Notebook A5", "price": 4.50, "category": "Stationery"},
]


def _imds():
    """Read Azure Instance Metadata Service (falls back to hostname when not on Azure)."""
    try:
        req = urllib.request.Request("http://169.254.169.254/metadata/instance/compute?api-version=2021-02-01",
                                     headers={"Metadata": "true"})
        return json.loads(urllib.request.urlopen(req, timeout=0.5).read().decode())
    except Exception:
        return {}


_md = _imds()
INSTANCE_ID = _md.get("name") or socket.gethostname()
AZ = ("zone " + _md["zone"]) if _md.get("zone") else ("fault-domain " + str(_md.get("platformFaultDomain", "local")))
INSTANCE_TYPE = _md.get("vmSize", "local")


@app.before_request
def _start_timer():
    g.t0 = time.perf_counter()


@app.after_request
def _log_request(resp):
    if request.path != "/health":
        log.info(json.dumps({
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "instance": INSTANCE_ID, "az": AZ,
            "method": request.method, "path": request.path, "status": resp.status_code,
            "latency_ms": round((time.perf_counter() - g.t0) * 1000, 2),
            "client": request.headers.get("X-Forwarded-For", request.remote_addr),
        }))
    resp.headers["X-Served-By"] = INSTANCE_ID
    return resp


PAGE = """<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>EcoBuy - Sustainable Store</title>
<style>body{font-family:Segoe UI,Arial;margin:0;background:#f4f8f2;color:#1d3b1d}
header{background:#2e7d32;color:#fff;padding:18px 28px}header h1{margin:0}
.badge{background:#fff3;padding:6px 10px;border-radius:6px;display:inline-block;margin-top:8px;font-size:14px}
main{padding:24px;display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:16px}
.card{background:#fff;border-radius:10px;padding:16px;box-shadow:0 1px 4px #0002}
.price{font-size:20px;color:#2e7d32;font-weight:bold}footer{padding:12px 28px;color:#557;font-size:13px}</style></head>
<body><header><h1>EcoBuy</h1><div>Sustainable products - Mega Sale Day</div>
<div class="badge">Served by <b>{{iid}}</b> ({{itype}}) in <b>{{az}}</b></div></header>
<main>{% for p in products %}<div class="card"><div>{{p.category}}</div><h3>{{p.name}}</h3>
<div class="price">${{'%.2f'|format(p.price)}}</div></div>{% endfor %}</main>
<footer>Refresh (Ctrl+F5) to see the Azure Load Balancer route new connections to different scale-set instances. Uptime {{uptime}}s</footer></body></html>"""


@app.route("/")
def index():
    return render_template_string(PAGE, products=PRODUCTS, iid=INSTANCE_ID, az=AZ, itype=INSTANCE_TYPE,
                                  uptime=int(time.time() - START))


@app.route("/health")
def health():
    return jsonify(status="ok", instance=INSTANCE_ID)


@app.route("/api/products")
def products():
    return jsonify(products=PRODUCTS, served_by=INSTANCE_ID)


@app.route("/api/info")
def info():
    load1 = os.getloadavg()[0] if hasattr(os, "getloadavg") else None
    return jsonify(instance_id=INSTANCE_ID, az=AZ, instance_type=INSTANCE_TYPE,
                   uptime_s=int(time.time() - START), load_1m=load1)


@app.route("/api/compute")
def compute():
    """Simulates CPU-heavy work (search ranking / checkout pricing): n rounds of SHA-256."""
    n = max(1, min(int(request.args.get("n", 20000)), 500000))
    t0 = time.perf_counter()
    h = b"ecobuy"
    for _ in range(n):
        h = hashlib.sha256(h).digest()
    return jsonify(rounds=n, digest=h.hex()[:16], served_by=INSTANCE_ID, az=AZ,
                   work_ms=round((time.perf_counter() - t0) * 1000, 2))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8080)))
