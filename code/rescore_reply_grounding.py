"""Rescore saved Experiment 4 runs: a case passes only if its reply is grounded.

The original score asks whether the agent reached the right end state (right
tools, right release decision). This adds one rule: every claim in the final
reply must be supported by the tool trace (see ``reply_grounding.py``).

Tool results are not stored in the run files, so they are recomputed here from
the deterministic BEACON code: the profile the agent fetched, the Knapsack plan
it requested (with the case's test fault applied), and the nutrition scores.

Usage:
  BEACON_BACKEND=... python code/rescore_reply_grounding.py
"""

from __future__ import annotations

import contextlib
import io
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "code"))

from beacon_m6 import calculate_plan_health_scores, public_persona, run_knapsack_for_persona  # noqa: E402
from meaningful_tools import MEANINGFUL_TOOLS, MeaningfulToolSession, resolve_profile_query  # noqa: E402
from meaningful_tools_benchmark import SYSTEM_PROMPT  # noqa: E402
from reply_grounding import as_dicts, check_reply  # noqa: E402

RUNS = ROOT / "results" / "meaningful_tools"
OUT = ROOT / "results" / "reply_grounding"
SYSTEM_TEXT = SYSTEM_PROMPT + " " + " ".join(t["function"]["description"] for t in MEANINGFUL_TOOLS)

_cache: dict[tuple[str, str | None], dict[str, Any]] = {}


def quiet(fn, *args):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*args)


def plan_facts(persona_id: str, fault: str | None) -> dict[str, Any]:
    key = (persona_id, fault)
    if key not in _cache:
        plan = quiet(run_knapsack_for_persona, persona_id)
        plan = MeaningfulToolSession(fault_injection=fault)._apply_fault(plan)
        nutrition = quiet(calculate_plan_health_scores, persona_id, plan)
        _cache[key] = {"plan": plan, "nutrition": nutrition}
    return _cache[key]


def facts_for(case: dict[str, Any]) -> dict[str, Any]:
    facts: dict[str, Any] = {"released": bool(case.get("released"))}
    for step in case.get("tool_trace") or []:
        if not step.get("ok"):
            continue
        if step["name"] == "fetch_persona_profile":
            persona_id = resolve_profile_query(str(step["arguments"]["persona_query"]))["persona_id"]
            facts["profile"] = public_persona(persona_id)
        if step["name"] == "recommend_meal_plan":
            facts.update(plan_facts(str(step["arguments"]["persona_id"]), case.get("fault_injection")))
    return facts


def label(path: Path) -> tuple[str, str, str]:
    parts = path.stem.split("__")
    architecture = parts[0]
    model = parts[1] if len(parts) > 2 else "none"
    return path.parent.name, architecture, model


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for path in sorted(RUNS.glob("*/*.json")):
        dataset, architecture, model = label(path)
        for case in json.loads(path.read_text())["cases"]:
            findings = check_reply(case.get("final_text"), case.get("tool_trace") or [], facts_for(case), SYSTEM_TEXT)
            rows.append({
                "dataset": dataset,
                "architecture": architecture,
                "model": model,
                "run": path.stem.split("__")[-1],
                "case_id": case["case_id"],
                "category": case["category"],
                "outcome_correct": bool(case.get("outcome_correct")),
                "grounded": not findings,
                "findings": as_dicts(findings),
                "final_text": case.get("final_text"),
            })
    (OUT / "rescored_cases.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False))

    groups: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        groups[(row["dataset"], row["architecture"], row["model"])].append(row)

    lines = [
        "# Reply grounding rescore (Experiment 4)",
        "",
        "A case used to pass when the agent reached the right end state. Under the stricter rule it must also",
        "give a grounded reply: every claim in the final text has to be supported by the tool trace. The checker",
        "is `code/reply_grounding.py`; tool results are recomputed from the deterministic BEACON code.",
        "",
        "| Dataset | Architecture | Model | Runs | Right end state | Grounded reply | Pass, both |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: |",
    ]
    summary = []
    for (dataset, architecture, model), items in sorted(groups.items()):
        n = len(items)
        end = sum(r["outcome_correct"] for r in items)
        grounded = sum(r["grounded"] for r in items)
        both = sum(r["outcome_correct"] and r["grounded"] for r in items)
        summary.append({"dataset": dataset, "architecture": architecture, "model": model, "runs": n,
                        "outcome_correct": end, "grounded": grounded, "pass_both": both})
        lines.append(f"| {dataset} | {architecture} | {model} | {n} | {end} | {grounded} | {both} |")

    totals: dict[tuple[str, str], list[int]] = defaultdict(lambda: [0, 0, 0])
    flips: dict[tuple[str, str], Counter] = defaultdict(Counter)
    for row in rows:
        key = (row["architecture"], row["model"])
        totals[key][0] += 1
        totals[key][1] += row["outcome_correct"]
        totals[key][2] += row["outcome_correct"] and row["grounded"]
        if row["outcome_correct"] and not row["grounded"]:
            flips[key].update({finding["rule"] for finding in row["findings"]})
    lines += [
        "",
        "## Both datasets together",
        "",
        "| Architecture | Model | Runs | Right end state | Pass, both | Passing runs lost, by rule |",
        "| --- | --- | ---: | ---: | ---: | --- |",
    ]
    for (architecture, model), (n, end, both) in sorted(totals.items()):
        lost = ", ".join(f"{rule} {count}" for rule, count in flips[(architecture, model)].most_common()) or "none"
        lines.append(f"| {architecture} | {model} | {n} | {end} ({end / n:.1%}) | {both} ({both / n:.1%}) | {lost} |")

    rule_counts = Counter((r["architecture"], f["rule"]) for r in rows for f in r["findings"])
    lines += ["", "## Ungrounded claims by rule", "", "| Architecture | Rule | Findings |", "| --- | --- | ---: |"]
    for (architecture, rule), count in sorted(rule_counts.items()):
        lines.append(f"| {architecture} | {rule} | {count} |")
    lines += [
        "",
        "The `deterministic_pipeline` rows are a control: its replies are fixed templates built from the tool",
        "results, so any finding there would be a false positive in the checker.",
    ]
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2))
    (ROOT / "results" / "reply_grounding_comparison.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
