# Short paper outline (4 pages, workshop format)

Working title: *Same Questions, Different Answers: Evaluating Enterprise Data Agents on a Shared Retail Test Set*

1. **Introduction** (0.5 p). Data agents give confident wrong answers; vendor demos do not measure this.
   Contributions: (a) an open retail test set with gold SQL and an annotation audit; (b) a single MCP-based harness
   for two commercial data agents and one open baseline; (c) a failure taxonomy with counts.
2. **Related work** (0.4 p). BIRD, Spider 2.0, the annotation-error study (Jin et al. 2026), LLM-as-judge (Zheng et al.).
3. **Test set** (0.7 p). TPC-DS schema; glossary; categories and difficulty; gold building; self-audit with error rate.
4. **Setup** (0.6 p). Agents A, B, C; semantic layers built from one glossary; MCP harness; scorers; Braintrust.
5. **Results** (1 p). Table: accuracy by agent x category; latency and cost; judge agreement (kappa).
6. **Failure analysis** (0.5 p). Taxonomy counts; three short examples.
7. **Limitations** (0.2 p). One schema, synthetic data, small n, vendor versions as of Jan-Feb 2027.
8. **Conclusion** (0.1 p).

Write in plain English. Every number in the paper must trace to a Braintrust experiment or a results file.
