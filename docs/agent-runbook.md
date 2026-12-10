# Run a local plan case with a coding agent

Use this repository with Claude Code, Codex, or another agent able to inspect files, run commands, and maintain a working folder. The agent does the source inventory, evidence extraction, modelling, and checks. The officer decides which evidence to accept and records planning priorities. These instructions are a repository workflow, not an agent skill or a chat-only prompt. Follow the [work order](../workflow/README.md) for the source, domain, sequencing, and review steps.

## Start from a clone

Use Python 3.12 or later. Open a terminal at the repository root:

```sh
python3 scripts/init_council.py westshire --name "Westshire Council"
```

Put the council's plan chapters, site schedule, allocation map, Infrastructure Delivery Plan (IDP), provider responses, delivery trajectory, and relevant technical evidence in `cases/westshire/sources/`. Keep the original files. Register their hashes, then add the known publisher URLs, origin, and dates to `cases/westshire/evidence/source-manifest.json`. The source files stay out of Git by default. The registration and source checks are:

```sh
python3 scripts/register_sources.py cases/westshire
python3 scripts/check_council.py cases/westshire --require-sources
```

The registrar refuses to replace a recorded hash after a file changes. Review the new version and record it as a distinct source. The checker flags unregistered originals, missing files, hash changes, and local evidence references without a registered source.

The starter `inputs/plan.json` is deliberately empty. Empty input means work remains; it does not mean a service has zero load or spare capacity. Ask the agent to fill the site inventory, claim ledger and plan input from the sources. Then run `python3 scripts/check_council.py cases/westshire --source-bound`. This mechanical gate checks source identities, citations and site coverage; an officer still reviews the interpretation. The [fictional officer case](../examples/officer-mini-case/README.md) shows a completed source-to-result path.

Run the source-backed fictional case, the synthetic calculation test, and the real B&NES evidence case:

```sh
python3 scripts/check_council.py examples/officer-mini-case --source-bound
python3 scripts/sequence_plan.py --input examples/officer-mini-case/inputs/plan.json --output-dir work/officer-mini-case-run
python3 scripts/sequence_plan.py --input examples/synthetic-sequencing/plan.json --output-dir work/synthetic-sequence
python3 scripts/sequence_plan.py --input cases/banes/inputs/plan.json --output-dir work/banes-sequence
```

Choose a new `--output-dir` for each run so earlier results remain available for comparison. The runner writes `result.json`, `evidence.json`, `site-dependencies.csv`, `site-phase-summary.csv`, `asset-capacity.csv`, `capacity-requirements.csv`, `dated-sequencing.csv`, and `action-queue.csv`. The site phase summary carries unresolved occupation triggers alongside asset calculations. A result limited to linked assets is a scenario result, not whole-site clearance. The fictional officer case demonstrates retained-source checks, and the synthetic case tests dated arithmetic. B&NES has no verified phase dates or dated capacity periods, so its dependency map and action queue are the relevant present outputs. The B&NES public snapshot lacks retained originals and does not pass the source-bound gate. Read the [B&NES case note](../cases/banes/README.md) before using its figures.

## Case folders

| Path | Content |
| --- | --- |
| `case.json` | Council identity and case scope |
| `sources/` | Retained originals, including PDFs, spreadsheets, maps, and provider documents |
| `evidence/source-manifest.json` | Stable source IDs, original path, date, URL or origin, and SHA-256 hash |
| `inputs/site-inventory.json` | Full declared allocation scope, including policies without housing quantities or geometry |
| `evidence/claim-ledger.json` | Quotes or calculation inputs, page locators and reviewed interpretations |
| `evidence/gaps.json` | Open source and interpretation questions with an owner and next evidence step |
| `inputs/plan.json` | Reviewed site, demand, asset, link, intervention, and phase records for one scenario |
| `outputs/` | Local model and report results for this council |
| `reviews/` | Agent work papers, source checks, calculation checks, and independent challenge |
| `decisions/priority-decisions.json` | Officer choices about site or project priority, with reasons and date |

The template is in `templates/council/`. Keep each council's evidence and decisions in its own case. Shared calculations live in `scripts/`; council-specific assumptions live in the case inputs.

## Give the agent a bounded job

The agent's first pass should produce a source inventory and a complete policy/site list. The list needs stable IDs, names, published quantities, conditions, plan stage, geometry status, and source pages. Include non-residential and unmapped policies in the inventory, even when the dwelling-demand model excludes them. Reconcile application components with allocation totals before summing homes.

Then ask for one evidence record per material claim. Record the source ID, page or table, exact quotation or calculation inputs, author, date, status, and a short interpretation. Distinguish a policy requirement, candidate receiving asset, provider confirmation, funded project, and operational capacity. A search hit or map proximity is a lead to check, not proof of a connection or catchment.

Build `inputs/plan.json` from reviewed records:

- `allocations`: stable `allocation_id` values, stated housing bounds, and an explicit reviewed assessment status for policies without quantified dwelling demand. Retain qualitative dependencies with their evidence IDs. For an occupation trigger, record its status, responsible body and the evidence needed to close it.
- `evidence`: unique `evidence_id`, `source_ref` as the exact registered path or public URL, a separate `source_pdf_page` or `source_page` locator, and `source_date` where known.
- `demands`: one record per allocation and infrastructure type, with compatible units, lower and upper quantities, and evidence IDs. Leave an unknown upper bound blank.
- `model.assets`: receiving schools, works, practices, networks, junctions, or projects. Keep capacity, existing load, background reservations, dates, units, and confidence separate.
- `model.links`: allocation-to-asset relationships and demand shares. Mark candidate or disputed connections with their actual confidence.
- `model.interventions`: capacity additions, each with commitment, funding, confidence, delivery date, compatible unit, and evidence.
- `model.capacity_periods`: dated capacity and background load after removing the allocations modelled separately.
- `model.phases`: incremental homes and occupation dates from a named trajectory or scenario. Mark each date `SOURCE_EXACT` or `SCENARIO_ASSUMPTION`; record the assumption behind a selected day. Do not invent dates from a broad plan period.
- `rates`: demand per home for each allocation and infrastructure type, tied to the local method and actual mix where known.

The model rejects duplicate demand, shares above one, mismatched units, invalid evidence IDs, and unsupported capacity credit. Unknown or disputed receiving assets prevent a site-specific capacity conclusion. A funded intervention contributes to the arithmetic only when it is confirmed, committed or commissioned, and dated. The model counts a shared asset once across linked sites.

## Work in evidence lanes

For a large case, the coordinating agent may delegate bounded lanes: allocation inventory and geometry, water and wastewater, education, health, transport, and other utilities or community services. Give each agent exclusive files under `reviews/` and a defined question. One coordinator owns `inputs/plan.json`, the source manifest, and the final report. Each lane returns exact source locators, proposed input records, contrary evidence, unknowns, and checks. The coordinator reconciles overlapping sites and assets before a run.

Run the checker after adding sources and the sequencing runner after input changes. Read every rejected input, repair the source record or model, and rerun. Challenge the final dependency map against the originals, especially receiving assets, double counting, units, forecast dates, funding, and occupation timing. Save the accepted input and output together so another agent can repeat the calculation.

## Connectivity and prioritisation

For mapped sites, run the [DfT connectivity extractor](rerun.md) with the council's dated polygons, ONS rural/urban classifications, and DfT Matrix. Keep unmapped policies in the site inventory. The [DfT guidance](https://connectivity-tool-lite.dft.gov.uk/help/interpreting-connectivity-scores) says connectivity scores should sit alongside local evidence and professional judgement; they do not decide site suitability.

Use `action-queue.csv` to prioritise the next evidence or delivery question: confirm a receiving sewer, obtain a dated school forecast, reconcile GP service capacity, verify a funded road project, or test a phase against a shared asset. Its triage tiers put an assessed dated breach before a dated unknown, then a static lower-bound shortfall, then undated evidence gaps. They are a work queue, not a site ranking. State which site's timing depends on each answer and what evidence would close it. The [Local Government Association's IDP guide](https://www.local.gov.uk/pas/topics/infrastructure/writing-infrastructure-delivery-plan-idp-report-practical-guide) links infrastructure project priorities to site delivery and phasing.

If the officer wants a site priority order, create a separate decision record in `decisions/`. State the local policy criteria, alternatives, evidence, decision maker, and date. Do not turn an access grade, unknown sewer capacity, or an agent's preferred order into an adopted site ranking.

The final report should give each site's known dependencies, shared receiving assets, cumulative and dated results where inputs allow, unresolved questions, source links, and a conditional next phase. Where a capacity period or occupation date is missing, say which fact is needed to determine the sequence. A blank dated result is not clearance to build.
