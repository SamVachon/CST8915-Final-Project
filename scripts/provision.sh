#!/usr/bin/env bash
# Run in Bash / Azure Cloud Shell, not PowerShell. Creates billable resources.
set -euo pipefail
: "${SUFFIX:?Set SUFFIX to 5-12 unique lowercase letters or digits}"
[[ "$SUFFIX" =~ ^[a-z0-9]{5,12}$ ]] || { echo 'Invalid SUFFIX'; exit 1; }
RG="bestbuy-$SUFFIX"; LOC="${LOC:-canadacentral}"; AKS="bestbuy-aks"; COSMOS="bbcosmos$SUFFIX"; SB="bbbus$SUFFIX"; EH="bbevents$SUFFIX"; STORAGE="bbstore$SUFFIX"
VM_SIZE="${VM_SIZE:-Standard_D4as_v5}"
az account show --query '{name:name,id:id}' -o table
read -r -p "Create billable resources in $RG ($LOC)? Type yes: " answer
[[ "$answer" == yes ]] || exit 1
az group create -n "$RG" -l "$LOC" -o none
az aks create -g "$RG" -n "$AKS" -l "$LOC" --tier free --node-count 1 --node-vm-size "$VM_SIZE" --node-osdisk-type Managed --node-osdisk-size 64 --generate-ssh-keys -o none
az cosmosdb create -g "$RG" -n "$COSMOS" --locations regionName="$LOC" failoverPriority=0 isZoneRedundant=False --capabilities EnableServerless --default-consistency-level Session -o none
az cosmosdb sql database create -g "$RG" -a "$COSMOS" -n bestbuy -o none
az cosmosdb sql container create -g "$RG" -a "$COSMOS" -d bestbuy -n orders -p /id -o none
az servicebus namespace create -g "$RG" -n "$SB" -l "$LOC" --sku Basic -o none
az servicebus queue create -g "$RG" --namespace-name "$SB" -n fulfillment -o none
az servicebus queue authorization-rule create -g "$RG" --namespace-name "$SB" --queue-name fulfillment -n app --rights Send Listen -o none
az eventhubs namespace create -g "$RG" -n "$EH" -l "$LOC" --sku Basic --capacity 1 -o none
az eventhubs eventhub create -g "$RG" --namespace-name "$EH" -n order-events --partition-count 2 -o none
az eventhubs eventhub authorization-rule create -g "$RG" --namespace-name "$EH" --eventhub-name order-events -n app-send --rights Send -o none
az eventhubs eventhub authorization-rule create -g "$RG" --namespace-name "$EH" --eventhub-name order-events -n analytics-read --rights Listen -o none
az storage account create -g "$RG" -n "$STORAGE" -l "$LOC" --sku Standard_LRS --kind StorageV2 --access-tier Hot --allow-blob-public-access false -o none
KEY=$(az storage account keys list -g "$RG" -n "$STORAGE" --query '[0].value' -o tsv)
az storage container create --account-name "$STORAGE" --account-key "$KEY" -n analytics -o none
unset KEY
az aks get-credentials -g "$RG" -n "$AKS" --overwrite-existing
kubectl apply -f 'Deployment Files/00-namespace.yaml' -f 'Deployment Files/01-configmap.yaml' -f 'Deployment Files/20-service.yaml'
COSMOS_ENDPOINT=$(az cosmosdb show -g "$RG" -n "$COSMOS" --query documentEndpoint -o tsv)
COSMOS_KEY=$(az cosmosdb keys list -g "$RG" -n "$COSMOS" --query primaryMasterKey -o tsv)
SB_CONN=$(az servicebus queue authorization-rule keys list -g "$RG" --namespace-name "$SB" --queue-name fulfillment -n app --query primaryConnectionString -o tsv)
EH_CONN=$(az eventhubs eventhub authorization-rule keys list -g "$RG" --namespace-name "$EH" --eventhub-name order-events -n app-send --query primaryConnectionString -o tsv)
kubectl -n bestbuy create secret generic bestbuy-secrets --from-literal=COSMOS_ENDPOINT="$COSMOS_ENDPOINT" --from-literal=COSMOS_KEY="$COSMOS_KEY" --from-literal=SERVICEBUS_CONNECTION_STRING="$SB_CONN" --from-literal=EVENTHUB_CONNECTION_STRING="$EH_CONN" --dry-run=client -o yaml | kubectl apply -f -
unset COSMOS_ENDPOINT COSMOS_KEY SB_CONN EH_CONN
printf '\nResource group: %s\nAKS: %s\nEvent Hubs: %s / order-events\nStorage: %s / analytics\nNow create Stream Analytics in the portal per docs/DEPLOYMENT.md.\n' "$RG" "$AKS" "$EH" "$STORAGE"
