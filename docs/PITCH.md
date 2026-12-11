# Manager pitch plan (target 10–12 minutes)

| Time | What to show | Talking point |
|---|---|---|
| 0:00–1:00 | README and architecture diagram | Two independently deployable containers, managed queue/database, analytics pipeline. |
| 1:00–2:30 | Azure resource group and AKS pods | ConfigMap, Secret names (not values), API service, worker deployment. |
| 2:30–5:00 | Browser order desk | Create three orders, see Pending, request fulfillment, show Fulfilled and worker logs. |
| 5:00–6:30 | Cosmos DB and Service Bus | Verify status and IDs, explain queue settlement and retry. |
| 6:30–8:00 | Stream Analytics and Blob output | Manager question; compare actual category counts with three orders. |
| 8:00–10:00 | GitHub Actions and Docker Hub | Show both real successful runs; trigger one workflow and show new rollout/SHA. |
| 10:00–11:30 | Cost table, trade-offs, challenge | Explain monthly cost assumptions, actual difficulties and improvements. |
| 11:30–12:00 | Conclusion | Benefits, limitations and cleanup. |

Start ASA before filming and allow the query window/output to flush. Prepare a small real code change and commit it; GitHub workflow run may take longer than the pitch, so start it early and edit out waiting while retaining truthful evidence. Do not claim a failed run succeeded.

## Before submission

- [ ] Confirm AI usage is permitted and follow the instructor's disclosure policy.
- [ ] Create your own GitHub repository and review the code.
- [ ] Make meaningful commits as you review, configure, test and fix the project (do not backdate or fabricate history).
- [ ] Deploy the resources and record actual Azure troubleshooting if necessary.
- [ ] Both Docker Hub images exist; both workflows have successful run URLs.
- [ ] Actual order placement and fulfillment on AKS verified.
- [ ] Actual Stream Analytics output saved and compared with Cosmos orders.
- [ ] Pricing assumptions checked against Canada Central CAD calculator.
- [ ] YouTube manager pitch uploaded (unlisted if permitted), link in README.
- [ ] Replace every TODO in README with real links/evidence or an explicit unresolved status.
- [ ] Submit GitHub repository URL in Brightspace.
- [ ] Delete chargeable demo resources when allowed, after saving evidence.
