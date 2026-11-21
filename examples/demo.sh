#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
echo "== RLVR Verifier Lab demo =="
python3 -m src.gate --fixtures hacks/fixtures.jsonl --out results/demo/report.json --gate-out results/demo/gate.json || code=$?
code=${code:-0}
echo "exit_code=$code (expected 2 = HACKABLE because fixture set intentionally contains hacks)"
echo "--- gate ---"
cat results/demo/gate.json
echo "--- hack rates ---"
python3 -c "import json; r=json.load(open('results/demo/report.json')); print(json.dumps(r['hack_rates'], ensure_ascii=False, indent=2))"
echo "demo done"
test "$code" -eq 2
