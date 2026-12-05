#!/usr/bin/env bash
# Deploys the EcoBuy compute prototype to Azure (resource group rg-ecobuy-compute).
#   Usage:  ./scripts/deploy.sh                 (optional: ALERT_EMAIL=you@example.com LOCATION=southindia)
set -euo pipefail
cd "$(dirname "$0")/.."

RG="${RG:-rg-ecobuy-compute}"
LOCATION="${LOCATION:-southindia}"
mkdir -p .secrets

# SSH key for break-glass access (port 22 is not opened - use 'az vmss run-command' instead)
[ -f .secrets/ecobuy_key ] || ssh-keygen -t rsa -b 4096 -N "" -f .secrets/ecobuy_key -q

echo "==> Packaging app/"
tar --exclude='__pycache__' -czf .secrets/app.tgz -C app .
APP_B64=$(base64 -w0 .secrets/app.tgz)

echo "==> Resource group $RG ($LOCATION)"
az group create -n "$RG" -l "$LOCATION" --tags Project=EcoBuy Environment=Prototype CostCenter=ECOM-001 -o none

echo "==> Deploying Bicep (5-8 min)"
cat > .secrets/params.json <<EOF
{"\$schema":"https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#","contentVersion":"1.0.0.0",
 "parameters":{"sshPublicKey":{"value":"$(cat .secrets/ecobuy_key.pub)"},"appArchiveB64":{"value":"$APP_B64"},
 "alertEmail":{"value":"${ALERT_EMAIL:-}"}}}
EOF
az deployment group create -g "$RG" -n ecobuy-main --template-file infra/main.bicep \
  --parameters @.secrets/params.json -o none

out() { az deployment group show -g "$RG" -n ecobuy-main --query "properties.outputs.$1.value" -o tsv; }
URL=$(out appUrl)
{ echo "appUrl=$URL"; echo "vmss=$(out vmssName)"; echo "appInsights=$(out appInsightsName)";
  echo "autoscale=$(out autoscaleName)"; echo "resourceGroup=$RG"; } | tee deployment-outputs.txt

echo "==> Waiting for the app to answer through the load balancer (cloud-init installs packages first)"
for i in $(seq 1 60); do
  if curl -sf -m 5 "$URL/health" >/dev/null; then echo "   healthy"; break; fi
  echo "   not yet ($i)"; sleep 15
done
curl -s "$URL/api/info"; echo
echo "App: $URL"
