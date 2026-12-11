# Best Buy — Cloud-Native Store

**CST8915 final project | Samuel Vachon**  
Educational prototype for customer ordering, employee fulfillment and business analytics. Not an official Best Buy service.

## Project status

The original application, container definitions, Kubernetes manifests, two CI/CD workflows and analytics query are implemented. Six automated tests passed locally using SQLite. Azure deployment, Docker Hub publishing, GitHub Actions run verification, Stream Analytics output and the recorded manager pitch still require live execution. The links below must be replaced with real evidence before submission.

## Architecture

```mermaid
flowchart LR
    C[Customer browser] --> A
    E[Employee browser] --> A
    subgraph AKS[Azure Kubernetes Service - Free tier]
        A[Store UI + Order API]
        W[Fulfillment worker]
        K[ConfigMap + Secret] -.-> A
        K -.-> W
    end
    A -->|Create/read Pending orders| D[(Azure Cosmos DB NoSQL)]
    A -->|Employee requests fulfillment| Q[Azure Service Bus queue]
    Q -->|Peek-lock delivery| W
    W -->|Persist Fulfilled status| D
    W -->|Fulfillment event| H[(Blob Storage - events)]
    H --> S[Azure Stream Analytics]
    S -->|Counts by category/minute| B[(Azure Blob Storage)]
    B --> M[Manager reviews results]
    G[GitHub Actions] --> R[Docker Hub]
    R -->|Pull SHA-tagged images| AKS
    G -.->|Rollout each deployment| AKS
```

The customer chooses an electronics product and quantity. The API validates the request, calculates the price on the server and stores a Pending order in Cosmos DB. An employee views the order desk and clicks Fulfill. The API returns HTTP 202 after enqueuing the order ID in Service Bus. The worker receives the message, writes the Fulfilled status and timestamp, writes an immutable analytics event blob to the events container and completes the message only after processing succeeds. The order desk automatically refreshes. Stream Analytics aggregates distinct fulfilled order IDs by product category and one-minute UTC window, writing results to Blob Storage for the manager.

The API and worker are independently deployed containers. The API serves the customer and employee views and REST endpoints; the worker performs background fulfillment. No database, queue or analytics engine runs inside Kubernetes in Azure mode. Shared code implements adapters for Azure and a local SQLite development environment.

## Technology choices and trade-offs

| Azure service | Choice and rationale | Trade-off considered |
|---|---|---|
| AKS Free | Required orchestrator; one Linux system node, independent deployments and resource limits | Container Apps would simplify a small project but would not satisfy the AKS requirement; one node is not highly available. |
| Cosmos DB for NoSQL Serverless | Flexible JSON order documents, point reads via `/id`, charge per request unit | Azure SQL offers relational constraints and transactions; NoSQL fits this simple access pattern, but cross-partition order listing costs RUs. |
| Service Bus Basic | Managed durable queue, peek-lock processing, retry/dead-letter behavior | Storage Queues can be cheaper but Service Bus provides richer settlement and dead-letter features; Basic lacks broker-side duplicate detection. |
| Stream Analytics Standard V2 | Managed SQL-like streaming aggregations, minimal compute, time windows | Functions can implement counters more cheaply at low traffic but need custom state/window logic and do not provide the same managed stream analytics workflow. |
| Blob Storage Hot LRS | Low-cost private storage of immutable input events and JSON analytics results | Event Hubs would offer lower-latency ingestion but was blocked by the school policy; Blob polling may add latency and LRS is not region-disaster resilient. |
| Managed disk, Standard Load Balancer and public IP | Supporting AKS node storage and default outbound network connectivity | An ephemeral OS disk may save storage cost if supported; private networking is preferable in production but adds complexity. |

## Repository and delivery evidence

Replace `TODO` with actual public image and successful run URLs. Source links work within this repository. Each workflow tests both components, builds its own Dockerfile, pushes a commit-SHA image to Docker Hub and waits for its AKS rollout.

| Component | Source code | Docker Hub image | Successful GitHub Actions run |
|---|---|---|---|
| Store UI / Order API | [api/](api/) | TODO: `https://hub.docker.com/r/<username>/bestbuy-api` | TODO: actual successful API run URL |
| Fulfillment worker | [worker/](worker/) | TODO: `https://hub.docker.com/r/<username>/bestbuy-worker` | TODO: actual successful worker run URL |

- [Kubernetes manifests](Deployment%20Files/)
- [Shared Azure and SQLite adapters](common/)
- [API workflow](.github/workflows/api.yml) and [worker workflow](.github/workflows/worker.yml)
- [Analytics query](analytics/query.sql)
- [Cloud setup and deployment walkthrough](docs/DEPLOYMENT.md)
- [Manager pitch outline and evidence checklist](docs/PITCH.md)

## Local demonstration (no Azure credits needed)

Install Python 3.12 or newer. Run from the repository root in two terminal windows:

```bash
python -m api.app
```

```bash
python -m worker.main
```

Open `http://localhost:8080`. Place a fictitious order, observe Pending, click Fulfill and observe Fulfilled. The local adapter stores orders, queue messages and analytics events in `bestbuy.db`. This is not the Azure-managed analytics result. To reset local data, stop both processes and delete that database. Local mode has one worker only.

To run the automated tests:

```bash
python -m pip install pytest
python -m pytest -q
```

Local verification: six tests passed, including five invalid quantity cases and an HTTP workflow test covering customer placement, queue handoff, worker processing, repeated event processing and expected category counts. See [local test evidence](docs/local-test.txt). Azure SDK dependencies, container builds, Kubernetes rollouts and the actual Stream Analytics job have not been run in the local test environment.

REST endpoints: `GET /api/products`, `GET /api/orders`, `POST /api/orders` (JSON `customer`, `product_id`, `quantity`), `POST /api/orders/{id}/fulfill`, `GET /healthz`.

## Deploy to Azure

Follow [the complete deployment guide](docs/DEPLOYMENT.md). It includes the Azure CLI provisioning script, portal equivalents, Kubernetes Secret/ConfigMap configuration, Stream Analytics setup, Docker Hub, GitHub Actions secrets, live verification and cleanup. The deployment is deliberately private to the cluster; use `kubectl port-forward` to demonstrate it. The GitHub Actions workflows deploy real SHA-tagged images rather than placeholder images.

## Business analytics

**Manager question:** How many customer orders have been fulfilled by product category in each minute? This measures fulfillment throughput and identifies categories with greater employee workload (not revenue or units sold).

The worker emits `order_id`, `event_type`, `category`, and `fulfilled_at` only. The query uses event-time tumbling windows and `COUNT(DISTINCT order_id)` to reduce duplicate counts within each window. For a clean demonstration, start the job before creating any events, then fulfill three orders: headphones, speaker, and monitor. The expected result across all relevant windows is Audio = 2, Computing = 1, total = 3; Gaming has no row. Compare the actual Blob JSON with the three Cosmos DB documents and the order desk. Quantity does not affect order count. Do not label this expected result as observed cloud evidence.

**Actual Azure result:** TODO — add the downloaded JSON or a screenshot, UTC window(s), order IDs, and comparison after executing the deployed demo.

## Monthly cost estimate — 10,000 orders (CAD)

Region: Canada Central. 730 hours/month, PAYG, no student credits or free-trial discounts, taxes excluded. 10,000 placed and fulfilled orders, one node and continuously running analytics, 10,000 event IDs, approximately 10 million Cosmos RUs including employee polling, 1 GB order storage and 1 GB combined event and analytics storage. Service Bus estimate includes up to 0.5 million operations including idle receives/retries. Rates are **planning assumptions**, not a verified current Canada Central quotation. Microsoft pricing pages returned blank regional prices during research. The VM reference is USD 0.192/h for Canada Central; the analytics reference is the published East US starting USD 0.11/h. A planning exchange factor of CAD 1.40 per USD and conservative rounding/allowances are used, not a live FX quote. Confirm every rate using the [Azure Pricing Calculator](https://azure.microsoft.com/en-ca/pricing/calculator/) in CAD before recording and update this table if the deployed SKU differs.

| Service / tier | Usage × assumed CAD rate | Monthly CAD |
|---|---|---:|
| AKS Free control plane | 730 h × $0 | $0.00 |
| AKS VM Standard_D4as_v5 Linux | 730 h × $0.2688 | $196.22 |
| Managed OS disk (64 GiB, premium SSD P6 allowance) | 1 × $15.00 incl. allowance | $15.00 |
| Cosmos DB serverless | 10M RU × $0.40/M + 1 GB × $0.35 | $4.35 |
| Service Bus Basic | 0.5M operations × $0.07/M | $0.04 |
| Stream Analytics V2, 1/3 SU | 730 h × $0.17 per fractional job-hour | $124.10 |
| Blob Storage Hot LRS | 1 GB + storage request allowance | $1.00 |
| Standard Load Balancer outbound allowance | 730 h × $0.035 | $25.55 |
| Standard public IP | 730 h × $0.007 | $5.11 |
| Data processing / outbound transfer allowance | Low demo traffic | $1.50 |
| **Total estimate** | | **$372.87** |

Approximately $0.037/order if the full monthly bill is allocated across 10,000 orders. The VM and Stream Analytics are the primary fixed-cost drivers. Actual costs depend on disk SKU, worker idle receives, database query volume, metered load balancer rules, storage transactions, logs, retention, regional rates and network usage. No optional paid monitoring add-on is included. Docker Hub/GitHub public repository free plans are assumed, not Azure services. A real retail deployment needs additional availability, security, monitoring and support capacity not costed here. The 10,000 orders are a pricing assumption, not a requirement to generate 10,000 demo records or a measured load-test result.

### Pricing and architecture references

- [Microsoft Azure pricing calculator](https://azure.microsoft.com/en-ca/pricing/calculator/) and [Retail Prices API](https://learn.microsoft.com/en-us/rest/api/cost-management/retail-prices/azure-retail-prices)
- [AKS pricing](https://azure.microsoft.com/en-ca/pricing/details/kubernetes-service/), [Canada Central D4as_v5 rate reference](https://instances.usage.ai/azure/vm/Standard_D4as_v5), [VM pricing](https://azure.microsoft.com/en-ca/pricing/details/virtual-machines/linux/), [Managed disks](https://azure.microsoft.com/en-ca/pricing/details/managed-disks/)
- [Cosmos DB serverless](https://azure.microsoft.com/en-ca/pricing/details/cosmos-db/serverless/), [Service Bus](https://azure.microsoft.com/en-ca/pricing/details/service-bus/), [Service Bus billing reference](https://learn.microsoft.com/en-us/azure/service-bus-messaging/service-bus-pricing-billing)
- [Stream Analytics](https://azure.microsoft.com/en-ca/pricing/details/stream-analytics/), [Microsoft V2 starting price explanation](https://techcommunity.microsoft.com/blog/AnalyticsonAzure/azure-stream-analytics-has-launched-a-new-competitive-pricing-model/3827693)
- [Blob Storage](https://azure.microsoft.com/en-ca/pricing/details/storage/blobs/), [Load Balancer](https://azure.microsoft.com/en-ca/pricing/details/load-balancer/), [IP addresses](https://azure.microsoft.com/en-ca/pricing/details/ip-addresses/), [Bandwidth](https://azure.microsoft.com/en-ca/pricing/details/bandwidth/)
- [AKS system pools](https://learn.microsoft.com/en-us/azure/aks/use-system-pools), [GitHub Actions on AKS](https://learn.microsoft.com/en-us/azure/aks/kubernetes-action), [ASA window functions](https://learn.microsoft.com/en-us/azure/stream-analytics/stream-analytics-window-functions), [ASA COUNT](https://learn.microsoft.com/en-us/stream-analytics-query/count-azure-stream-analytics)

## Troubleshooting and limitations

The school Azure policy rejected Event Hubs creation with `InvalidPolicyEvaluation`: the capacity comparison uses a string (`"2"`) rather than an integer. AKS, Cosmos DB and Service Bus were already successfully created. We changed analytics ingestion to Blob Storage to avoid the blocked service and reduce estimated costs. Cloud analytics verification remains required.

During local development, the environment had no Docker, kubectl or Azure SDK installed. The standard-library API and SQLite adapter enabled a repeatable HTTP/queue integration test without those dependencies. The test passed and confirmed order state transitions and category event generation; it does not establish Azure connectivity. A failed or blocked cloud deployment must be documented with its actual error, command attempted and result. See the troubleshooting section of the deployment guide.

This is a demonstration, not a production retail system: no employee login, payment, inventory reservation or real customer data; only the latest 100 orders are shown. Keep the UI private via port-forward. Cosmos uses optimistic concurrency; at-least-once processing writes one immutable blob per order ID; distinct IDs provide an additional safeguard within each event-time window. A sufficiently late retry may miss its original window, and a dead-lettered message after DB update may leave analytics incomplete. Production should use a transactional outbox, reconciliation and a dead-letter recovery procedure. The single-node AKS cluster is a deliberate cost compromise. Use workload identity, role-scoped access, TLS, network isolation, rate limits and durable observability for production.

## Manager pitch

YouTube video (up to 15 minutes): **TODO — paste actual video URL**. See [pitch outline](docs/PITCH.md). Record the deployed application, actual analytics output, one successful CI/CD deployment and the pricing rationale. Do not expose secrets in the recording.

## Starter code and AI disclosure

The assignment instructions were supplied by the instructor at https://github.com/ramymohamed10/26F_Final_Project_Assignment. No Algonquin Pet Store application source was reused; this is a separate two-component prototype. OpenAI ChatGPT (GPT-6.2, December 11, 2026) generated the initial application, manifests, tests, workflow definitions, SQL query, architecture and documentation, and ran the local tests. Review and adapt the generated work, execute the Azure deployment, verify the actual results and retain the required evidence. Update this disclosure with the actual changes made and follow the course-specific AI policy.
