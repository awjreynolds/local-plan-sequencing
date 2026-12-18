# Source intake and allocation inventory

Start with the current draft plan, allocation schedule, site map, IDP, housing trajectory, provider responses, and relevant technical studies. Retain the files as received under `cases/<slug>/sources/`. Run `scripts/register_sources.py`, then add each source's publisher, publication date, URL or origin to the manifest. Keep a revised document as a new source with its own hash.

Build a complete policy inventory before estimating demand. Record stable policy IDs, site names, geography, stated quantities, conditions, mixed uses, plan stage, and the source page. Keep a policy without a polygon or dwelling figure in the inventory. Reconcile applications, committed components, and cross-boundary totals before summing units.

For each material fact, create an evidence record with its source ID, page or table, date, author, exact quote or calculation inputs, and a short interpretation. Record contrary evidence and unresolved readings in `evidence/gaps.json`. A source title or search result alone does not establish a provider conclusion.

Run `scripts/check_council.py cases/<slug> --require-sources` after registering originals. Fill `inputs/site-inventory.json` and `evidence/claim-ledger.json`, then run `scripts/check_council.py cases/<slug> --source-bound`. The second check rejects an arbitrary file reference, verifies source IDs and locators against the manifest, and checks site coverage. Review the quoted content and surrounding pages separately; a matching hash proves file identity, not interpretation.

For quoted evidence from retained UTF-8 .txt and .md originals, use a one-based locator such as `line 2` or `lines 2-4` in `source_locator` or `source_page`. The source-bound checker matches the excerpt inside these lines after normalising whitespace and selected punctuation. A locator in `source_locator` takes precedence. Recheck meaning and omissions against the full source. PDF, spreadsheet, external and calculation-only records still require manual content checks.
