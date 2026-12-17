# Topology tool: notes and feature requests

The tool is [Topology Optimizer](https://github.com/TrevorPeters0n/topology-optimizer), used unchanged through `topopt_cli`. It never crashed. Its payload stiffness matches my separate voxel FE within 4 % on the upper arm and 11 % on the forearm. The turret differs (0.14 vs 0.25 mm) because the tool holds the whole spindle boss rigid, while my check holds only its lower face and loads only the four bolts. Items below are what cost time or needed a workaround in this project.

| # | What happened | Workaround used here | Suggestion |
|---|---|---|---|
| 1 | When the wall-thickness check finds thin feature walls, `generate` exits with code 1 and writes `part.stl` but **no `summary.json`, `history.csv` or density files** (`fore_v1`, `fore_v2`: 26-33 mm² under 3 mm) | Read the numbers from the log | Write the result files anyway and flag the warning in `summary.json` |
| 2 | After the last iteration the export check runs 5-9 minutes on the CPU with no log line | Waited; checked the CPU load | Print the stage and a percentage |
| 3 | No objective for "movement at a point that is not on the part" (the tool tip is 130-610 mm away) | Added a payload-only load case: its compliance equals payload × tip sag from that link, and gave it 65 % of the weight | Remote point with a displacement objective or limit |
| 4 | Load-case weights are raw. A case with 10× the load has 100× the compliance and takes over the objective | Scaled each weight by an estimate of its own compliance | Option to normalise each case by its compliance at iteration 1 |
| 5 | Bores and faces come out at voxel accuracy, so every interface has to be cut again | `cad/merge.py` unions the exact interface solids and subtracts the exact clearances | Optional STEP or STL of exact interface solids to merge on export |
| 6 | `part.stl` has 2.6-4.2 million triangles (125-200 MB) | Simplified to a 0.04 mm tolerance with manifold3d: 170,000-300,000 triangles | `--simplify <mm>` |
| 7 | A clearance cut made after the export can thin a wall the tool sized correctly (turret roof, 3 → 1.4 mm) | Rechecked with `topopt_cli thickness`, grew the roof outward | Let a keep-out carry its own minimum wall |

Good things worth keeping: the layer-aware safety factor and best print direction, the buckling check, the coarse-to-fine start, and the standalone `thickness` command.
