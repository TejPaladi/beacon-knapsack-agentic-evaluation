#!/usr/bin/env bash
# Food-selection experiment on the 48 extended personas, five local models.
# Usage: BEACON_PYTHON=/path/to/python code/run_food_selection_extended.sh [OUT_DIR]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="${BEACON_PYTHON:?Set BEACON_PYTHON to the Beacon backend interpreter}"
OUT="${1:-$ROOT/results/recommendation_source_extended}"
export BEACON_PERSONAS="$ROOT/data/personas_extended.json"
cd "$ROOT"
mkdir -p "$OUT"
for model in llama3.2:1b llama3.2:3b granite4:3b phi4-mini:3.8b qwen3.5:4b; do
  slug=$(echo "$model" | tr ':.' '__')
  echo "[$(date '+%H:%M:%S')] $model"
  "$PY" code/recommendation_source_benchmark.py --model "$model" \
    --output "$OUT/llm_only__${slug}.json" 2>&1 | grep -E '^\[[0-9]+/|Saved' || true
done
echo "[$(date '+%H:%M:%S')] done"
