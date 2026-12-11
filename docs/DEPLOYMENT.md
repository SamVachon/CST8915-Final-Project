# Azure deployment walkthrough

## 1. Prerequisites and budget
Use Azure Cloud Shell (Bash), a subscription with resource creation permissions and quota, GitHub and Docker Hub accounts. The provided script creates chargeable resources. Verify your assigned school subscription (`az account show`), remaining credit and allowed region/SKU first. Do not use a personal credit card to bypass school restrictions. Set up a budget alert if allowed; alerts do not stop charges. For a single demo, deploy, record, then delete the resource group (after saving evidence). Avoid creating a second cluster just to troubleshoot.

In your GitHub repository, create two **public** Docker Hub repositories named `bestbuy-api` and `bestbuy-worker` under your Docker Hub username. Create a Docker Hub access token with read/write access. Clone your GitHub repository in Azure Cloud Shell or upload the project files into Cloud Shell. From the project root:

```bash
export SUFFIX=sv123abc # choose a unique value; lowercase letters and digits only
export LOC=canadacentral
bash scripts/provision.sh
```

If an Azure Policy or VM quota blocks the script, read its error and inspect the partially created resource group. Do not rerun blindly: use the portal to finish missing resources, or change `VM_SIZE` only to an allowed AKS system-node SKU. Use the same resource names and settings below. The script is a convenience, not an Azure-tested deployment in this submission draft.

### Manual portal equivalents
- Resource group `bestbuy-<suffix>`; Canada Central. AKS `bestbuy-aks`: Free tier, one Linux system node, Standard_D4as_v5 (or permitted equivalent), 64 GiB managed OS disk, no availability zone required. Use a public API server accessible to GitHub-hosted runners. Enable local accounts for the demo credential flow below.
- Cosmos DB for NoSQL `bbcosmos<suffix>`: Serverless, single region, database `bestbuy`, container `orders`, partition key `/id`; no provisioned RU/s. Session consistency.
- Service Bus namespace `bbbus<suffix>`: Basic; queue `fulfillment`. Queue-level shared access policy `app` with Send and Listen.
- Event Hubs `bbevents<suffix>`: Basic, 1 TU, event hub `order-events`, 2 partitions, default consumer group `$Default`, hub-level policy `app-send` (Send), `analytics-read` (Listen).
- Storage `bbstore<suffix>`: StorageV2, Hot, Standard LRS; private blob container `analytics`.
- Run `az aks get-credentials -g bestbuy-<suffix> -n bestbuy-aks --overwrite-existing`. Apply the namespace, config map and service as shown in the script. Create `bestbuy-secrets` using the command in the script and your actual values. Do not apply the example secret manifest or commit secrets. Shared-key auth must be permitted by policy. If the school forces managed identity, this draft needs an auth adaptation.

## 2. Azure Stream Analytics (create before the demo)
1. Create a Stream Analytics job named `bestbuy-analytics` in the same resource group and region. Choose cloud hosting, Standard V2, 1/3 SU (smallest available). Do not enable dedicated cluster or VNet options for this prototype.
2. Under Inputs, add Event Hub input alias `orders`, select your namespace and `order-events`, consumer group `$Default` (only consumer in Basic), connection-string authentication with the `analytics-read` policy/key. Format JSON, UTF-8. If the portal requires namespace-level selection, enter the hub-level policy manually or create a namespace Listen-only SAS policy and select it.
3. Under Outputs, add Blob storage/ADLS Gen2 alias `results`, select the storage account and `analytics` container. Use connection-string/key authentication, JSON, line-separated format, with path pattern `{date}/{time}`, date `yyyy/MM/dd`, time `HH`. No public access. Save and test input/output connections.
4. In Query, paste `analytics/query.sql`, save. Start job with output start time **Now**, wait for Running before generating the demo orders. Configure late arrival tolerance to at least 60 seconds if available; document any late events. Windowing is in UTC, and output may take several minutes to flush.
5. After the demo, use Storage account > Containers > analytics to browse/download the JSON output. Compare the total per category across all windows for the isolated batch with your order desk and Cosmos DB Data Explorer. Do not confuse expected values with observed Azure results.

## 3. Configure GitHub Actions and deploy
In GitHub > repository > Settings > Secrets and variables > Actions:

| Type | Name | Value |
|---|---|---|
| Variable | `DOCKERHUB_USERNAME` | Docker Hub username |
| Secret | `DOCKERHUB_TOKEN` | Docker Hub read/write token |
| Secret | `KUBE_CONFIG` | Full kubeconfig YAML for the demo cluster |

For the simplest school demo credential flow, create a dedicated kubeconfig file in Cloud Shell (do not commit it):

```bash
az aks get-credentials -g bestbuy-$SUFFIX -n bestbuy-aks --admin --file /tmp/bestbuy-kubeconfig --overwrite-existing
cat /tmp/bestbuy-kubeconfig
```

Copy the YAML privately into the GitHub secret, then remove the temporary file (`rm /tmp/bestbuy-kubeconfig`). Do not show the secret on screen. Admin credentials are broad and only appropriate for a short-lived isolated school demo. Prefer federated OIDC with a namespace-scoped deployment identity in production. If local accounts/admin retrieval is prohibited, request an authorized namespace deployment credential from the school; do not bypass policy. GitHub runners must be able to reach the AKS API.

In GitHub Actions select **Build and deploy api** > Run workflow, then **Build and deploy worker** > Run workflow. They run the local integration tests, build separate Docker images, push `latest` and a commit-SHA tag, then apply each deployment using the exact SHA and wait for rollout. No placeholder image is deployed. Do not use `kubectl apply -f 'Deployment Files/'` because that includes the illustrative secret and placeholder images. Each workflow can run independently after shared bootstrap.

```bash
kubectl -n bestbuy get pods,deploy,svc
kubectl -n bestbuy logs deployment/bestbuy-worker --tail=30
kubectl -n bestbuy port-forward svc/bestbuy-api 8080:80
```

Open `http://localhost:8080` from the machine running port-forward. For Windows, use local Azure CLI + kubectl and run `az aks get-credentials` first; a Cloud Shell port-forward is not automatically your PC's localhost. Cloud Shell web preview may also be available. Keeping the Service ClusterIP avoids exposing this unauthenticated demo to the internet.

Copy actual Docker Hub and successful run URLs into README. Make a small meaningful change to one component (e.g., page text), commit/push and show its triggered run and new image SHA in the pitch.

## 4. Verify analytics and retail
Start with a fresh database/job, no other orders. Create one wireless headphones order, one Bluetooth speaker order, one monitor order, quantity 1 each. Show Pending, then click Fulfill for each in the employee desk; show worker logs and Fulfilled. Verify the orders in Cosmos DB and that the Service Bus queue drains. Expected count is Audio=2, Computing=1, Gaming=0 (no row). Sum across all relevant one-minute windows, not just one window. Show actual JSON output and retain evidence before teardown. The optional script `python scripts/demo_orders.py` creates the same batch without fulfilling so you can click manually.

## 5. Troubleshooting
- Pods `ImagePullBackOff`: check Docker Hub repo is public, exact SHA tag exists, and names match. `kubectl -n bestbuy describe pod <pod>`.
- `CrashLoopBackOff`: inspect `kubectl -n bestbuy logs deployment/bestbuy-api --previous` (or worker) and check secret key names without exposing values.
- Order stays Pending: confirm worker pod and logs, queue message count, SAS Send/Listen, dead-letter count. Retry through UI if needed.
- Analytics empty: job Running before demo; verify incoming events, input/output aliases, consumer group, time window and output flush, and storage credentials. Inspect ASA metrics/error logs. Do not present expected counts as real output.
- Budget: after recording, stop Azure resources if immediately resuming; stopping AKS alone does not stop Event Hubs/ASA charges. The most reliable demo cleanup is deleting the entire resource group. Confirm no remaining node resource group/resources and check Cost Management. Remove the GitHub kubeconfig secret and revoke temporary access token when finished.

```bash
# DESTRUCTIVE: only after preserving screenshots, video, links and analytics output
az group delete --name bestbuy-$SUFFIX --yes --no-wait
```
