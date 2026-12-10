# Local plan sequencing and dependency evidence

This repository is a working system for a coding agent and a planning officer. It turns dated local plan sources into a site inventory, a register of infrastructure dependencies, shared-asset capacity tests, and conditional phasing results. It keeps the evidence behind each claim visible. Bath and North East Somerset (B&NES) is the worked council case.

The Department for Transport (DfT) connectivity calculation is one input. It measures access to destinations, not sewer, school, GP, or road capacity. The sequencing model tests those services separately. Site selection and political priorities remain recorded officer decisions, informed by the evidence rather than generated from a single score.

## Start a council case

Clone the repository and open it in Claude Code, Codex, or another agent with access to the files, a terminal, and the ability to run Python. Tell the agent:

> Read `docs/agent-runbook.md` and `workflow/README.md`. My council sources are at `<path>`. Create a council case and retain the originals in its `sources/` folder. Inventory every proposed site, trace infrastructure dependencies to source pages, identify shared receiving assets, run the checks and sequencing model, and give me the evidence gaps and conditional phase results. Preserve unknown capacity, unconfirmed connections, and missing dates. Record any proposed site priority as a separate decision for review.

The [agent runbook](docs/agent-runbook.md) gives the folder structure and commands. The [work order](workflow/README.md) provides intake, service, sequencing, and review instructions. [Connectivity rerun instructions](docs/rerun.md) cover the published B&NES DfT calculation and adaptation for another council.

## What the repository contains

| Part | Purpose | Current state |
| --- | --- | --- |
| Council case workspace | Sources, evidence register, model inputs, agent reviews, decisions, and generated outputs in `cases/<council>/` | A reusable scaffold and B&NES example |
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
