# B&NES worked case

This case covers all 58 numbered policies in the September 2026 Bath and North East Somerset draft Local Plan. It provides an agent with a complete site inventory and a runnable infrastructure evidence snapshot. The 51 residential or conditional policies produce 969 demand records across 19 infrastructure types. The model records 16 shared assets and 38 allocation-to-asset links. The other seven policies stay in the inventory without invented dwelling demand.

The runner produces 976 site-dependency rows: 969 quantitative or unquantified dwelling-scope records and seven explicitly reviewed non-dwelling policy rows. The [58-policy shared-capacity index](../../outputs/council-2026-12-15/shared-capacity-site-index.csv) adds wastewater review areas, candidate school links, GP review areas, and shared transport questions. Those area links are not confirmed service connections. The [Council statement](../../outputs/council-2026-12-15/statement.pdf) gives the public narrative accompanying the later connectivity rerun.

Run from the repository root:

```sh
python scripts/sequence_plan.py --input cases/banes/inputs/plan.json --output-dir work/banes-sequence
```

The plan input contains 1,111 evidence IDs referenced by the original model and seven new scope-classification IDs, for 1,118 total. Of the original IDs, 1,042 have a public source URL recorded in the retained evidence register, source catalogue or portal manifest. The original September derived connectivity CSV cited by 51 records is absent from this release. Each retains that missing-original label in `source_ref` and points separately to a `related_public_record`: 50 to the later December connectivity rerun and one to the published inventory for unmapped Policy 4.10. Those records help an officer cross-check the finding. They do not replace the original source. Another 18 original evidence IDs have no verified public locator or comparable bundled record. The seven new IDs point to the tracked inventory's reviewed dwelling-scope classification and the relevant policy PDF. The evidence records preserve source IDs, dates, kinds, claim kinds and page locators where recorded. A URL is a locator, not a claim that its current content still matches the September capture. `evidence/source-manifest.json` is empty because the original PDF and portal captures are outside this public case. A source-complete release requires the originals or reproducible retrieval, hashes, licence and privacy review.

The case derives from these retained snapshots:

| Input | SHA-256 |
| --- | --- |
| `data/consultation-2026-09-18/published-allocation-inventory.json` | `3c76072e47746be58bca34ae4d91ae3f8cb5ede36c4bdac12edb594df0f9f545` |
| `outputs/infrastructure/asset-model.json` | `e73d1d92d1862f178b9cd426d82db1384fb7c58a6c3611ad0071ce5c4c5b7893` |
| `outputs/infrastructure/allocation-infrastructure-summary.csv` | `04bd5858aab75ec65c57fcb480a8631e16c47f7bc7dfdaf9398873ea9031c0e3` |
| `outputs/infrastructure/evidence.json` | `90524f67682bf6de6174a14622c5d803e933ec615b76f2a81d85bf7d1086f409` |

Only the inventory is in the published repository. The other three inputs were retained in the local evidence workspace when this case was prepared. The case JSON is a portable snapshot of selected fields from those outputs. The model's default education yields and other demand rates reflect B&NES methods and assumptions. Another council must supply its own methods and provider evidence.

This is a full-scope evidence example, not a calculated occupation order. The B&NES snapshot has zero dated phases, zero capacity periods and zero qualifying interventions. The current asset links are often provisional or inferred. Unknown receiving assets, background commitments, capacity, funding and delivery dates stay unresolved. The tool reports these gaps as 153 action items in the current run, including qualitative dependency reviews, unassigned assets, uncertain mappings and missing phase scenarios. Seven non-dwelling policies carry an explicit `NON_DWELLING_REVIEWED` status for the quantitative housing model. Each still receives a qualitative dependency review action. This status does not clear its school, transport, water or other policy requirements. The tool must not turn the DfT connectivity grade or an unknown sewage capacity into a site rank or a safe occupation date.

## Unresolved source locators

The 69 evidence IDs without the exact original public source or a bundled copy break down as follows:

| Records | Source | Reason |
| --- | --- | --- |
| 51 | September derived connectivity CSV | Original is absent. Fifty later rerun rows and the published inventory for Policy 4.10 are separate cross-checks. |
| 10 | Education response and applicant email for application 26/00210/FUL | Retained user downloads. The source register has hashes and page locators but no verified document URL. |
| 7 | Flood assessment, drainage responses and highway response for application 26/00210/FUL | Retained user downloads. The source register has hashes and page locators but no verified document URL. |
| 1 | Electricity sensitivity scenario | Declared analyst assumption in an unpublished local scenario file. |

Four ICB evidence IDs for application 25/04918/OUT now point to the exact PDF URL and SHA-256 recorded in the retained portal manifest. The live URL was not independently verified during this case export. A generic application search result would not identify the exact file behind any of the 17 unresolved application evidence IDs, so they keep their archive labels.
