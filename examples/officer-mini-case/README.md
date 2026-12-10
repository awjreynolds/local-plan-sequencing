# Fictional officer intake example

This is a small training case for a new council officer and coding agent. Westshire is fictional. Two retained text sources supply two housing allocations, one shared primary school, a dated capacity period, a funded extension, annual housing phases, and an unresolved wastewater connection.

From the repository root:

```sh
python3 scripts/check_council.py examples/officer-mini-case --source-bound
python3 scripts/sequence_plan.py --input examples/officer-mini-case/inputs/plan.json --output-dir work/officer-mini-case-run
```

Read `inputs/site-inventory.json`, `evidence/claim-ledger.json`, and `evidence/gaps.json` before the model input. Every factual record cites a retained source and line. The exact phase days in `inputs/plan.json` are scenario assumptions because the fictional trajectory supplies financial years only. The school calculation shows a pre-extension breach. Policy B requires a confirmed foul drainage connection before first occupation; the receiving works and capacity remain unknown, so the site-phase summary keeps an unresolved trigger. The source-bound check verifies file identity and traceable citations. It does not approve the interpretation or turn this example into real planning evidence.
