# Local plan infrastructure dependencies and phasing

This is an agent-guided evidence workspace for English planning officers. An agent inventories source files, extracts claims with page references, and prepares reviewed inputs. The scripts check those inputs and calculate shared-asset and dated-phase scenarios. They do not interpret arbitrary plan PDFs on their own. Bath and North East Somerset (B&NES) is the worked evidence case.

The Department for Transport (DfT) connectivity calculation is one input. It measures access to destinations, not sewer, school, GP, or road capacity. The sequencing model tests those services separately when reviewed capacity and phase inputs exist. Officers record site-priority decisions and their reasons separately from the calculations.

## Start a council case

Clone the repository and open it in Claude Code, Codex, or another agent with access to the files, a terminal, and the ability to run Python. Tell the agent:

> Read `docs/agent-runbook.md` and `workflow/README.md`. My council sources are at `<path>`. Create a council case and retain the originals in its `sources/` folder. First inventory the policies, files and missing evidence. Trace each infrastructure claim to a source page, identify shared receiving assets, and prepare the reviewed inputs. Run the source and model checks. Give me the dependency map, unresolved questions, and conditional phase results where the dates and capacity evidence support them. Preserve unknown capacity, unconfirmed connections, and missing dates. Record any proposed site priority as a separate decision for review.

The [agent runbook](docs/agent-runbook.md) gives the folder structure and commands. The [work order](workflow/README.md) provides intake, service, sequencing, and review instructions. Start with the [fictional officer case](examples/officer-mini-case/README.md) to see original files, a site inventory, a claim ledger, a checked model input, and the resulting actions. [Connectivity rerun instructions](docs/rerun.md) cover the published B&NES DfT calculation and adaptation for another council.

## What the repository contains

| Part | Purpose | Current state |
| --- | --- | --- |
| Council case workspace | Sources, evidence register, model inputs, agent reviews, decisions, and generated outputs in `cases/<council>/` | A reusable scaffold and B&NES example |
| Officer training case | Two fictional allocations with retained source lines and an annual trajectory | Source-bound intake and a conditional phase result |
| DfT connectivity runner | Samples official 100 m scores over allocation geometry and reports rural/urban peer bands | B&NES rerun is reproducible; council-specific geometry needs a local input |
| Shared-asset sequencing core | Tests cumulative demand, compatible capacity, committed interventions, and dated occupation phases | Portable calculation path with a fully dated synthetic example |
| B&NES worked case | All 58 numbered draft policies and their recorded dependency questions | Real evidence and shared-asset links; no verified dated capacity periods or phase input |

The B&NES evidence identifies 38 allocation-to-asset links across 16 asset groups. The published capacity-period file has no data rows, and the B&NES model has no dated occupation phases. Its output therefore identifies questions for providers and officers; it does not establish a safe occupation timetable or an automatic ranking of sites. The synthetic example exercises the dated calculation with explicit test data.

## B&NES published results

The original [B&NES connectivity release](docs/rerun.md) records the 10 December 2026 rerun used for the 15 December Council statement. It samples 1,009 DfT grid cells across 57 numbered polygons in the September 2026 draft map. The 58th policy has no numbered polygon and uses a separately labelled four-point screen. The comparison reports 49 grades supported within one DfT band and eight lower grades where the possible range crosses bands. The Council's 2025 options grades used a different method.

- [Council statement and appendices](outputs/council-2026-12-15/statement.pdf)
- [Connectivity workbook](outputs/connectivity-rerun-2026-12-10/Banes_connectivity_recalculated_10_December_2026.xlsx)
- [All 58 policy comparisons](outputs/connectivity-rerun-2026-12-10/site-comparison.csv)
- [Shared-capacity site index](outputs/council-2026-12-15/shared-capacity-site-index.csv)

The [B&NES case](cases/banes/README.md) explains the evidence coverage and unresolved phase inputs. [MIT](LICENSE) applies to original software and documentation. [Source credits and data terms](docs/sources.md) apply to upstream material and derived evidence.
