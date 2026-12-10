# Build a sequencing scenario

The coordinator transfers reviewed records to `inputs/plan.json`. Keep one scenario per input file. Record the source and status of housing bounds, per-home demand rates, receiving-asset shares, baseline capacity and load, background reservations, funded interventions, and incremental occupation phases.

Run `scripts/sequence_plan.py --input cases/<slug>/inputs/plan.json --output-dir work/<slug>-run-1`. Read `site-dependencies.csv` first, then `asset-capacity.csv`, `dated-sequencing.csv`, `capacity-requirements.csv`, and `action-queue.csv`. The model counts shared assets once. It credits a capacity increase only when the commitment, funding, confidence, amount, and delivery date support it.

A scenario with no dated phases has no dated sequence. A missing provider forecast leaves capacity unknown. The action queue places an assessed dated breach before a dated unknown, then a static lower-bound shortfall, then undated evidence gaps. This triages the next work; it does not choose sites. Keep alternative trajectories or delayed upgrades in separate inputs and compare their results with the same source version.
