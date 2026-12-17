#!/bin/bash
# Run the topology tool for the links given. Usage: run_topo.sh tag iters link...
# Tool: https://github.com/TrevorPeters0n/topology-optimizer. Set TOPOPT_CLI to its topopt_cli.exe, or clone it beside this project as "Topology Optimizer".
cd "$(dirname "$0")" || exit 1; R=.
T="${TOPOPT_CLI:-../../../Topology Optimizer/build/topopt_cli.exe}"
tag=$1; it=$2; shift 2
for l in "$@"; do
  mkdir -p "$R/runs/${l}_$tag"
  "$T" generate "$R/setups/$l.generate.json" --export "$R/runs/${l}_$tag/part.stl" --out "$R/runs/${l}_$tag" --max-iter $it --min-sf 2 > "$R/runs/${l}_$tag/log.txt" 2>&1
  echo "$l exit $?"
done
