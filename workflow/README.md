# Council case work order

Read [the agent runbook](../docs/agent-runbook.md) before starting. Keep the council's originals, structured evidence, inputs, reviews, decisions, and outputs under its own `cases/<slug>/` folder. The shared scripts perform deterministic checks and calculations. These files are ordinary repository instructions, independent of any agent product.

Follow the [fictional officer case](../examples/officer-mini-case/README.md) once before building a real case. It links two retained sources to a site inventory, a claim ledger, an annual trajectory scenario, and unresolved service work.

Work in this order:

1. [Register and assess sources](intake.md). Establish the policy inventory and the source version for each claim.
2. [Review service dependencies](domains/README.md). Assign a receiving asset only when the source supports it. Keep candidates and unknowns visible.
3. [Build and run a scenario](sequencing.md). Model shared demand, capacity, funded interventions, and dated occupation in compatible units.
4. [Challenge the result](review.md). Recheck sources, arithmetic, coverage, and decision boundaries before sharing it.

An agent handling a large council may delegate the service domains to separate workers. Each worker owns its review notes, cites exact source pages, and proposes model records. One coordinating agent owns the shared source manifest and `inputs/plan.json`, resolves conflicts, and runs the final checks. The final report must link the site dependency export, action queue, dated result where supported, and open evidence questions.
