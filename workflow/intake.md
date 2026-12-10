# Source intake and allocation inventory

Start with the current draft plan, allocation schedule, site map, IDP, housing trajectory, provider responses, and relevant technical studies. Retain the files as received under `cases/<slug>/sources/`. Run `scripts/register_sources.py`, then add each source's publisher, publication date, URL or origin to the manifest. Keep a revised document as a new source with its own hash.

Build a complete policy inventory before estimating demand. Record stable policy IDs, site names, geography, stated quantities, conditions, mixed uses, plan stage, and the source page. Keep a policy without a polygon or dwelling figure in the inventory. Reconcile applications, committed components, and cross-boundary totals before summing units.

For each material fact, create an evidence record with its source ID, page or table, date, author, exact quote or calculation inputs, and a short interpretation. Record contrary evidence and unresolved readings in `evidence/gaps.json`. A source title or search result alone does not establish a provider conclusion.

Run `scripts/check_council.py cases/<slug> --require-sources` after intake. The check verifies retained hashes and detects missing or unregistered originals. Review the content and page locators separately; a matching hash proves file identity, not interpretation.
