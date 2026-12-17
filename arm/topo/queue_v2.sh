#!/bin/bash
cd "$(dirname "$0")" || exit 1
while ! grep -q "Wrote\|Total time.*iterations" runs/upper_v1/log.txt || tasklist 2>/dev/null | grep -qi topopt_cli; do sleep 5; done
bash run_topo.sh v2 140 turret fore upper
