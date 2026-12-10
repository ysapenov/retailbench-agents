# One semantic model, two platforms (Apache Ossie)

`retailbench.ossie.yaml` holds every RetailBench metric once, in the
[Apache Ossie (incubating)](https://ossie.apache.org/) format. Both platform semantic layers are
generated from it, so a difference between Agent A and Agent B can no longer come from two
hand-written definitions. Experiment 3 then asks whether the converted layers really behave the same.

```
                      semantic/retailbench.ossie.yaml
                       /                           \
   ossie-microsoft export                   SYSTEM$CREATE_SEMANTIC_VIEW_FROM_OSSIE_YAML
     -> model.bim (TMSL)                        -> semantic view RETAIL_SV
     -> Fabric semantic model                   -> Cortex Analyst / Cortex Agent (Agent B)
     -> Fabric data agent (Agent A)
```

## Week 3: convert locally (no cloud account needed)

The Microsoft converter lives in [apache/ossie-converters](https://github.com/apache/ossie-converters)
under `microsoft/`. It needs Python 3.10+ and `uv`. Follow its README for the current install steps, then:

```bash
ossie-microsoft export semantic/retailbench.ossie.yaml -o semantic/out/model.bim   # check --help for flags
```

Open `model.bim` in Tabular Editor or a text editor and log every measure that came out wrong or as
`BLANK()` in [`ossie_gaps.md`](ossie_gaps.md). Expected gaps (from the
[Snowflake + Power BI guide](https://www.snowflake.com/en/developers/guides/connect-power-bi-with-ossie-semantics/), Sep 2026):

- Only simple aggregates convert (SUM, COUNT, COUNT DISTINCT, AVG and division of those); other
  expressions become `BLANK()` with a warning. `NULLIF` ratios here are likely to hit this.
- All metrics land on one table, because Ossie metrics have no home table.
- Tables are Direct Lake placeholders, not bound to data; column data types are not carried over.
- The converter writes spec `0.2.0.dev0`; Snowflake accepted `0.1.1` at the time.

## Week 4: Fabric semantic model from Ossie

1. Bind the exported model to the `retailbench_lh` lakehouse tables and deploy it to the workspace
   (Tabular Editor over the XMLA endpoint, or a Power BI project). If binding takes more than an hour,
   fall back to `fabric/README.md` step 3 and copy the measure names and formulas from the Ossie file.
2. Write the DAX for every `BLANK()` measure by hand, and add the same DAX to the Ossie file as a
   second dialect, next to `ANSI_SQL`:
   ```yaml
   - dialect: DAX
     expression: DIVIDE(SUM(store_sales[ss_net_paid]), SUM(store_sales[ss_quantity]))
   ```
3. Move each measure to its fact table, mark `date_dim` as the date table, hide the `_sk` columns.

## Week 5: Snowflake semantic view from Ossie

```sql
-- Check the current name and arguments in the Snowflake docs first.
CALL SYSTEM$CREATE_SEMANTIC_VIEW_FROM_OSSIE_YAML('RETAILBENCH.AGENTS', $$<contents of retailbench.ossie.yaml>$$);
SELECT SYSTEM$READ_OSSIE_YAML_FROM_SEMANTIC_VIEW('RETAILBENCH.AGENTS.RETAIL_SV');  -- round trip: diff it
```

If the version or a construct is refused, keep `snowflake/03_semantic_view.sql` as the deployed view
and log the refusal in `ossie_gaps.md`. The Ossie file stays the reference either way.

## Week 9: metric parity, then agent consistency

1. Reference values: `python eval/ossie_parity.py` writes `results/parity/reference.csv`.
2. Fabric values (DAX query view or a notebook with semantic link), saved as `results/parity/fabric.csv`:
   ```dax
   EVALUATE
   UNION (
       SELECTCOLUMNS ( SUMMARIZECOLUMNS ( date_dim[d_year], "v", [net_sales] ),
           "metric", "net_sales", "year", date_dim[d_year], "value", [v] ),
       SELECTCOLUMNS ( SUMMARIZECOLUMNS ( date_dim[d_year], "v", [gross_sales] ),
           "metric", "gross_sales", "year", date_dim[d_year], "value", [v] )
       -- one block per metric
   )
   ```
3. Snowflake values, saved as `results/parity/snowflake.csv`:
   ```sql
   SELECT 'net_sales' AS metric, year, net_sales AS value
   FROM SEMANTIC_VIEW(RETAILBENCH.AGENTS.RETAIL_SV METRICS store_sales.net_sales DIMENSIONS date_dim.year);
   -- UNION ALL one SELECT per metric; names follow what the converter created
   ```
4. Compare: `python eval/ossie_parity.py --compare results/parity/fabric.csv results/parity/snowflake.csv --out results/parity.md`
5. Agents: `python eval/consistency.py results/raw/A_<stamp>.jsonl results/raw/B_<stamp>.jsonl --out results/consistency.md`,
   then label each disagreement F11 (`semantic_drift`) or F1-F8 in `docs/failure_taxonomy.md`.

Fix parity mismatches before you read the agent comparison: otherwise conversion drift is counted as agent error.
