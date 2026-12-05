#!/usr/bin/env bash
# Deletes every Azure resource of the EcoBuy prototype (the whole resource group).
set -euo pipefail
RG="${RG:-rg-ecobuy-compute}"
read -r -p "Delete resource group $RG and everything in it? [y/N] " ok
[ "$ok" = "y" ] || exit 0
az group delete -n "$RG" --yes
echo "Teardown complete."
