# Fabric setup (week 4)

Runs in a separate workspace in your employer's tenant, after written permission. Public TPC-DS data only.
Keep tenant names, workspace IDs and screenshots of the employer environment out of this repo.

1. **Workspace.** Create `RetailBench` on the existing F2+ (or P1+) capacity. Add only yourself.
   Tenant admin must allow Fabric data agents and cross-geo processing/storing for AI.
2. **Lakehouse.** New lakehouse `retailbench_lh`. Upload `data/parquet/*.parquet` to Files/tpcds/.
   For each file: right-click > Load to Tables > New table (same name). Check row counts against `data/manifest.json`.
3. **Semantic model.** From the lakehouse, New semantic model `retailbench_sm` with store_sales, web_sales,
   store_returns, date_dim, store, item, customer. Create relationships (fact *_sk to dimension *_sk, many-to-one).
   Add DAX measures for every metric in `glossary/glossary.yaml`, same names. Mark date_dim as the date table.
   Save the measures as text in `fabric/measures.dax` (no IDs).
4. **Data agent.** New item > Data agent `RetailBench Agent A`. Add the semantic model as the data source
   (optionally the lakehouse too). Write agent instructions (copy from `fabric/agent_instructions.md`) and
   5-10 example questions (Fabric calls them example queries; they apply to lakehouse/warehouse sources).
5. **Test in the UI** with 10 questions from `testset/testset_v0.yaml`. Read the run steps to see the query it wrote.
6. **Publish** the agent. Settings > Model Context Protocol tab: copy workspace ID and agent ID into `.env`.
7. **Call it from Python:** `az login`, then `python agents/agent_a_fabric.py "What was total store net sales in 2001?"`.
8. **Run the test set:** `python harness/harness.py --agent A`.
9. **Pause capacity** only if it is yours to pause (ask the capacity admin; never pause a shared capacity).
