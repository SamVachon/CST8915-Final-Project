# Best Buy — Cloud-Native Store

**CST8915 Final Project | Samuel Vachon**  
Educational prototype for customer ordering, employee fulfillment and business analytics. Not an official Best Buy service.

## Project status

The application has been deployed to Azure Kubernetes Service (AKS), with separate API and fulfillment worker deployments. Both components were built and published to Docker Hub through successful GitHub Actions workflows. The customer and employee interfaces were tested, and the Azure Stream Analytics job produced real fulfillment counts in Azure Blob Storage on December 11, 2026. Six automated tests also passed locally during initial development.

Azure Event Hubs provisioning was blocked by the school subscription's Azure policy. To complete the analytics pipeline, the worker was adapted to write fulfillment events to Azure Blob Storage, which serves as a stream input for Azure Stream Analytics. The manager pitch video is the remaining recording deliverable.

## Architecture

```mermaid
flowchart LR
    C[Customer browser] --> A
    E[Employee browser] --> A
    subgraph AKS[Azure Kubernetes Service]
        A[Store UI + Order API]
        W[Fulfillment worker]
        K[ConfigMap + Secret] -.-> A
        K -.-> W
    end
    A -->|Create and read Pending orders| D[(Azure Cosmos DB NoSQL)]
    A -->|Employee requests fulfillment| Q[Azure Service Bus queue]
    Q -->|Peek-lock delivery| W
    W -->|Persist Fulfilled status| D
    W -->|Fulfillment event JSON| I[(Blob Storage: events)]
    I --> S[Azure Stream Analytics]
    S -->|Counts by category and minute| B[(Blob Storage: analytics)]
    B --> M[Manager reviews results]
    G[GitHub Actions] --> R[Docker Hub]
    R -->|Pull SHA-tagged images| AKS
    G -.->|Rollout each deployment| AKS
```

The customer chooses an electronics product and quantity. The API validates the request, calculates the price on the server and stores a Pending order in Cosmos DB. An employee views the order desk and clicks Fulfill. The API queues the order ID in Service Bus, returning HTTP 202. The worker receives the message, updates the order to Fulfilled with a timestamp, writes an analytics event to Blob Storage and completes the message after successful processing. The order desk refreshes to show the updated status.

Stream Analytics reads JSON events from the private `events` container, aggregates distinct fulfilled orders by category in one-minute UTC windows and writes JSON results to the private `analytics` container. The API and worker are independently deployed containers. Shared code supports both Azure and a local SQLite development environment.

## Technology choices and trade-offs

| Azure service | Choice and rationale | Trade-off considered |
|---|---|---|
| AKS Free | Required orchestrator; separate API and worker deployments, resource limits and a single Linux system node in the cost model. | Container Apps would simplify a small project but would not satisfy the AKS requirement; a single node is not highly available. |
| Cosmos DB for NoSQL Serverless | Flexible JSON order documents, point reads via `/id`, and usage-based request units. | Azure SQL provides relational constraints and transactions; Cosmos DB suits this simple document model, although cross-partition queries consume RUs. |
| Service Bus Basic | Durable fulfillment queue, peek-lock processing, retries and dead-letter handling. | Storage Queues can be cheaper, but Service Bus offers richer message settlement; Basic lacks broker-side duplicate detection. |
| Blob Storage Hot LRS | Private JSON event ingestion and analytics output. Each order event is stored as an individual blob. | Event Hubs was the original design but provisioning was blocked by Azure policy. Blob input is a workable alternative with greater ingestion latency. LRS is not region-disaster resilient. |
| Stream Analytics Standard V2 | Managed SQL-like stream processing, small compute allocation and time-window aggregations. | Azure Functions could be cheaper for small workloads but would require custom aggregation/state logic. |
| Managed disk, Standard Load Balancer and public IP | Supporting AKS node storage and outbound network connectivity in the cost model. | An ephemeral OS disk may reduce storage cost where supported; production networking may require additional isolation. |

## Repository and delivery evidence

Each workflow tests the application, builds its own Docker image, publishes a commit-SHA tag to Docker Hub and deploys to AKS. The following successful workflow runs correspond to the images observed in the live Kubernetes deployments.

| Component | Source code | Docker Hub image | Successful GitHub Actions workflow |
|---|---|---|---|
| Store UI / Order API | [api/](api/) | [samvachon/bestbuy-api](https://hub.docker.com/r/samvachon/bestbuy-api) | [Build and deploy API](https://github.com/SamVachon/CST8915-Final-Project/actions/workflows/api.yml) — run #3, commit `7cacd5c`, successful in 47 seconds |
| Fulfillment worker | [worker/](worker/) | [samvachon/bestbuy-worker](https://hub.docker.com/r/samvachon/bestbuy-worker) | [Build and deploy worker](https://github.com/SamVachon/CST8915-Final-Project/actions/workflows/worker.yml) — run #2, commit `51d8172`, successful in 38 seconds |

The links currently open the workflow histories; the run numbers identify the successful runs. The API run resolved Azure Cloud Shell web preview routing, while the worker run included the replacement of Event Hubs with Blob Storage.

To verify the deployed images and workload status:

```bash
kubectl -n bestbuy get pods,deploy,svc
kubectl -n bestbuy get deployments -o custom-columns='NAME:.metadata.name,IMAGE:.spec.template.spec.containers[*].image'
```

- [Kubernetes manifests](Deployment%20Files/)
- [Shared Azure and SQLite adapters](common/)
- [API workflow](.github/workflows/api.yml) and [worker workflow](.github/workflows/worker.yml)
- [Analytics query](analytics/query.sql)
- [Cloud setup and deployment walkthrough](docs/DEPLOYMENT.md)
- [Manager pitch outline](docs/PITCH.md)

## Local demonstration (no Azure credits needed)

Install Python 3.12 or newer. From the repository root, run the following in two separate terminals:

```bash
python -m api.app
```

```bash
python -m worker.main
```

Open `http://localhost:8080`. Place a fictitious order, observe Pending, click Fulfill and observe Fulfilled. Local mode stores orders, queue messages and analytics events in `bestbuy.db`; this is not the Azure analytics pipeline. To reset the local database, stop both processes and delete the database file. Local mode uses one worker.

To run automated tests:

```bash
python -m pip install pytest
python -m pytest -q
```

Initial local verification: six tests passed, including invalid quantity cases and an HTTP workflow test covering customer placement, queue handoff, worker processing, repeated event processing and category counts. See [local test evidence](docs/local-test.txt). The cloud deployment was subsequently tested separately.

REST endpoints: `GET /api/products`, `GET /api/orders`, `POST /api/orders` (JSON `customer`, `product_id`, `quantity`), `POST /api/orders/{id}/fulfill`, `GET /healthz`.

## Azure deployment

Follow the [deployment guide](docs/DEPLOYMENT.md) for provisioning, Kubernetes configuration, GitHub Actions, Docker Hub, Stream Analytics and cleanup. The application is demonstrated using Kubernetes port-forwarding and Azure Cloud Shell web preview. The GitHub Actions workflows deploy commit-SHA-tagged images.

| Resource | Role |
|---|---|
| `bestbuy-aks` | Kubernetes cluster hosting the API and worker in the `bestbuy` namespace |
| `bbcosmossv041101891` | Cosmos DB order persistence |
| `bbbussv041101891` | Service Bus fulfillment messaging |
| `bbstoresv041101891` | Storage account with `events` and `analytics` containers |
| Azure Stream Analytics | Reads fulfillment events and writes aggregated results |

Event Hubs is not part of the deployed architecture because its creation was rejected by Azure policy. No secrets or connection strings are included in this README.

## Business analytics

**Manager question:** How many customer orders have been fulfilled by product category in each minute? This measures fulfillment throughput and highlights categories with greater employee workload, rather than revenue or units sold.

The worker emits `order_id`, `event_type`, `category` and `fulfilled_at` as JSON. Stream Analytics reads the `events` container through the `orders` stream input and writes results through the `results` output to the `analytics` container. The query uses event-time tumbling windows and `COUNT(DISTINCT order_id)` to reduce duplicate counts within each window.

```sql
SELECT
    System.Timestamp() AS window_end,
    category,
    COUNT(DISTINCT order_id) AS fulfilled_orders
INTO results
FROM orders TIMESTAMP BY fulfilled_at
WHERE event_type = 'fulfilled'
GROUP BY TumblingWindow(minute, 1), category;
```

### Actual Azure results — December 11, 2026

The downloaded Stream Analytics output contained the following two records:

```json
{"window_end":"2026-12-11T18:05:00.0000000Z","category":"Audio","fulfilled_orders":1}
{"window_end":"2026-12-11T18:05:00.0000000Z","category":"Computing","fulfilled_orders":2}
```

| Category | Fulfilled orders |
|---|---:|
| Audio | 1 |
| Computing | 2 |
| **Total** | **3** |

Both rows belong to the same one-minute window ending at 18:05 UTC (1:05 PM EST). These counts are consistent with the demonstrated wireless headphones, mechanical keyboard and 27-inch gaming monitor orders. Computing accounted for two of the three fulfilled orders, with one in Audio. The output contains aggregate counts, not individual order IDs. Individual IDs can be inspected separately in Cosmos DB or the employee order desk during the video.

This is observed cloud output, not a simulated or expected result. The manager can use category-level fulfillment counts to identify workload patterns over time. The small demo batch is not a statistically meaningful demand forecast.

## Monthly cost estimate — 10,000 orders (CAD)

Planning scenario: Canada Central, 730 hours/month, pay-as-you-go, no student credits or free-trial discounts, taxes excluded. Assumptions include 10,000 placed and fulfilled orders, one Linux AKS node, continuously running analytics, 10 million Cosmos RUs including employee polling, 1 GB order storage, and a low-volume Blob Storage event/output workload. Service Bus includes up to 0.5 million operations including idle receives and retries.

These are **planning assumptions, not verified current Azure quotations or measured charges**. The estimate retains the original D4as_v5 VM assumption (USD 0.192/h reference), analytics starting-rate reference and planning exchange factor of CAD 1.40/USD. Confirm actual deployed SKU and current rates in the [Azure Pricing Calculator](https://azure.microsoft.com/en-ca/pricing/calculator/) before treating this as a quotation.

| Service / tier | Usage × assumed CAD rate | Monthly CAD |
|---|---|---:|
| AKS Free control plane | 730 h × $0 | $0.00 |
| AKS VM Standard_D4as_v5 Linux (assumed) | 730 h × $0.2688 | $196.22 |
| Managed OS disk (64 GiB, premium SSD P6 allowance) | 1 × $15.00 | $15.00 |
| Cosmos DB serverless | 10M RU × $0.40/M + 1 GB × $0.35 | $4.35 |
| Service Bus Basic | 0.5M operations × $0.07/M | $0.04 |
| Stream Analytics V2, 1/3 SU | 730 h × $0.17 per fractional job-hour | $124.10 |
| Blob Storage Hot LRS | Low-volume storage and request allowance | $1.00 |
| Standard Load Balancer outbound allowance | 730 h × $0.035 | $25.55 |
| Standard public IP | 730 h × $0.007 | $5.11 |
| Data processing / outbound transfer allowance | Low demo traffic | $1.50 |
| **Total estimate** | | **$372.87** |

The revised estimate removes the original $18.25 Event Hubs allowance because Event Hubs is not deployed. Approximately $0.037 per order is obtained by allocating the full monthly estimate across 10,000 orders. AKS compute and Stream Analytics are the largest fixed-cost drivers. Actual charges depend on region, VM and disk SKU, database requests, Blob transactions and polling, Service Bus operations, monitoring and networking. The Blob allowance should be checked against actual ingestion and polling usage. No optional paid monitoring add-on is included. Docker Hub/GitHub free public repository plans are assumed. Production high availability, security and support capacity are not included. The 10,000 orders are a pricing scenario, not a measured load-test result.

### Pricing and architecture references

- [Azure Pricing Calculator](https://azure.microsoft.com/en-ca/pricing/calculator/) and [Retail Prices API](https://learn.microsoft.com/en-us/rest/api/cost-management/retail-prices/azure-retail-prices)
- [AKS pricing](https://azure.microsoft.com/en-ca/pricing/details/kubernetes-service/), [D4as_v5 rate reference](https://instances.usage.ai/azure/vm/Standard_D4as_v5), [VM pricing](https://azure.microsoft.com/en-ca/pricing/details/virtual-machines/linux/), [Managed disks](https://azure.microsoft.com/en-ca/pricing/details/managed-disks/)
- [Cosmos DB serverless](https://azure.microsoft.com/en-ca/pricing/details/cosmos-db/serverless/), [Service Bus](https://azure.microsoft.com/en-ca/pricing/details/service-bus/), [Service Bus billing](https://learn.microsoft.com/en-us/azure/service-bus-messaging/service-bus-pricing-billing)
- [Stream Analytics pricing](https://azure.microsoft.com/en-ca/pricing/details/stream-analytics/), [V2 starting price explanation](https://techcommunity.microsoft.com/blog/AnalyticsonAzure/azure-stream-analytics-has-launched-a-new-competitive-pricing-model/3827693), [Blob Storage](https://azure.microsoft.com/en-ca/pricing/details/storage/blobs/)
- [Load Balancer](https://azure.microsoft.com/en-ca/pricing/details/load-balancer/), [IP addresses](https://azure.microsoft.com/en-ca/pricing/details/ip-addresses/), [Bandwidth](https://azure.microsoft.com/en-ca/pricing/details/bandwidth/)
- [AKS system pools](https://learn.microsoft.com/en-us/azure/aks/use-system-pools), [GitHub Actions on AKS](https://learn.microsoft.com/en-us/azure/aks/kubernetes-action), [ASA window functions](https://learn.microsoft.com/en-us/azure/stream-analytics/stream-analytics-window-functions), [ASA COUNT](https://learn.microsoft.com/en-us/stream-analytics-query/count-azure-stream-analytics)

## Troubleshooting and limitations

- Azure Event Hubs creation failed because of a subscription policy evaluation issue. Blob Storage stream input was implemented instead, with separate private event and analytics containers. Both API and worker workflows subsequently succeeded.
- The API was adapted to work through Azure Cloud Shell web preview, resolving the product-loading/routing issue. The updated API workflow completed successfully.
- Stream Analytics output may take time to appear in Blob Storage. The December 11 demonstration ultimately produced the observed JSON results shown above.
- Initial local testing used a standard-library API and SQLite because the local test environment did not have Docker, kubectl or Azure SDK dependencies. Cloud deployment and analytics were verified separately.

This is a demonstration, not a production retail system: there is no employee authentication, payment, inventory reservation or real customer data; only the latest 100 orders are shown. Keep the UI private through port-forwarding. At-least-once queue processing and late events require care; distinct order IDs reduce duplicate counts within a window, but production should use a transactional outbox, reconciliation and dead-letter recovery. A single-node cluster is a cost compromise. Production should use workload identity, role-scoped access, TLS, network isolation, rate limits and durable monitoring.

## Manager pitch

**YouTube video:** [CST8915 Final Project – Best Buy Cloud-Native Application](https://www.youtube.com/watch?v=YkouiT1MELg)

See [pitch outline](docs/PITCH.md). The recording will demonstrate the customer and employee interfaces, order persistence and fulfillment, actual analytics output, successful CI/CD workflows, architectural trade-offs and pricing rationale. Secrets must not be displayed.

## GitHub Commit Attribution

Some commits in this repository are attributed to legionismeh, which is my personal GitHub account. This occurred because my local Git configuration was using my personal account's email address during development.

Both legionismeh and SamVachon are my own accounts. The Git configuration has since been corrected to use my academic GitHub account.

## Starter code and AI disclosure

This project was developed as a separate cloud-native retail application based on the requirements provided by the instructor. No Algonquin Pet Store application source code was reused.

OpenAI ChatGPT (GPT-6.2, December 11, 2026) was used to generate the initial application code, Kubernetes manifests, CI/CD workflows, analytics query, and documentation, as well as to assist with troubleshooting and technical explanations.

I configured the Azure resources, deployed the application to AKS, configured Docker Hub and GitHub Actions, resolved deployment and routing issues with AI assistance, tested the customer and employee workflows, and verified the analytics results using Azure Stream Analytics and Blob Storage.

AI reference: https://chatgpt.com/
