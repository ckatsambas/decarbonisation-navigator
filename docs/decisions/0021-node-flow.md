# 0021 Node flow: the project map and the detail inside a step

**Date:** 2026-12-02 · **Status:** accepted

## Context

The author asked for a livelier interface that fits this tool rather than a copy of dashboard
references, and suggested nodes: the project as a whole, and the detail within each step.

## Decision

- The analysis is a flow, so it is drawn as one: vessel → cost under each regulation → cost of
  inaction → measures → priorities → ranking → report (`ui/nodes.py`, `ui/projectmap.py`).
- **Project map:** a toggle beside the stepper shows the whole project, one column per step. Nodes
  of steps not yet open are dashed and dim; the current one has a halo; a click opens the step.
- **Inside a step:** step 2 shows the vessel's emissions splitting into the cost of each regulation,
  their total and the 2030/2035/CII milestones.
- Links are as thick as the share of money, emissions or weight they carry; small particles run along
  the active ones to show the direction; hover lights a node's links and dims the rest.
- Columns appear one after another when the flow is shown. Long names shrink before they are cut.
- Nodes stay where the content is a flow: the project map and step 2. The other steps keep their own
  charts and tables; turning everything into nodes would hide what each step is about.
