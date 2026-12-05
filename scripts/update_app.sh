#!/usr/bin/env bash
# Re-deploys after changing app/ code. The Bicep deployment updates the scale-set model (new cloud-init) and the
# 'Automatic' upgrade policy re-images instances one by one; then we force the upgrade to the latest model.
set -euo pipefail
cd "$(dirname "$0")/.."
./scripts/deploy.sh
az vmss update-instances -g "${RG:-rg-ecobuy-compute}" -n ecobuy-web-vmss --instance-ids '*'
