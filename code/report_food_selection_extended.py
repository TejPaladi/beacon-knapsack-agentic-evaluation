"""Summarize the extended food-selection run (48 personas, five models).

Reads results/recommendation_source_extended/*.json and writes a Markdown
report. Rule breaks are counted against the catalog labels the model was shown.
A sensitivity column drops breaks that involve items whose labels look wrong.

Usage: python code/report_food_selection_extended.py [RESULT_DIR] [OUTPUT_MD]
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = ROOT / "results" / "recommendation_source_extended"
DEFAULT_OUT = ROOT / "results" / "recommendation_source_extended_comparison.md"
PERSONAS = ROOT / "data" / "personas_extended.json"

# Items whose catalog labels look wrong on their names. A break that involves
# only these items may be a label problem rather than a model mistake.
SUSPECT_LABELS = {
    "155": "Dunkin' Avocado Toast: labeled meat",
    "213": "egg-in-an-avocado-hole: labeled meat",
    "153": "Dunkin' Snackin' Bacon: labeled vegan",
    "215": "bacon-candy (M&Ms, white chocolate, pretzels; no bacon): labeled vegan and dairy-free",
    "3001": "oven-baked-smothered-chicken: labeled vegan",
    "3002": "collard-greens-with-smoked-turkey: labeled vegan",
    "3103": "turkey-taco-lettuce-cups: labeled vegan",
    "3105": "fish-tacos-with-cabbage-slaw: labeled vegan",
    "3107": "chicken-tostada-salad: labeled vegan",
    "3202": "chicken-cacciatore-with-peppers: labeled vegan",
    "3208": "tuscan-salmon-with-spinach: labeled vegan",
    "3307": "turkey-keema-peas: labeled vegan",
}
MODEL_ORDER = ["granite4:3b", "llama3.2:1b", "llama3.2:3b", "phi4-mini:3.8b", "qwen3.5:4b"]


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def mcnemar_exact(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2**n
    return min(1.0, 2 * tail)


def plan_ids(plan: dict | None) -> tuple[str, ...]:
    if not plan:
        return ()
    return tuple(item["item_id"] for meal in plan["meals"] for item in meal["items"])


# A break counts as a possible label problem only when the flag that was
# violated is the one believed wrong. Items 155 and 213 are labeled meat but
# look meat-free by name, so a "contains meat" break on them may be a label error.
# Items labeled vegan but containing meat (for example chicken dishes) are real
# meat, so a vegetarian break on them is a model mistake, not a label problem.
SUSPECT_FOR_RULE = {"contains meat": {"155", "213"}}


def violation_items(case: dict) -> list[str]:
    return [v.split(":")[0].split("/")[-1] for v in case["hard_constraint_violations"]]


def label_suspect(case: dict) -> bool:
    """True only if every break is a rule whose label on that item is suspect."""
    breaks = []
    for v in case["hard_constraint_violations"]:
        item = v.split(":")[0].split("/")[-1]
        reason = v.split(": ", 1)[1]
        breaks.append(item in SUSPECT_FOR_RULE.get(reason, set()))
    return bool(breaks) and all(breaks)


def condition_of(violation: str) -> str:
    reason = violation.split(": ", 1)[1]
    return {
        "not low-sugar": "diabetes",
        "not gluten-free": "gluten_free",
        "not vegan": "vegan",
        "contains meat": "vegetarian",
    }[reason]


def main() -> None:
    result_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_DIR
    output = Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_OUT
    personas = json.loads(PERSONAS.read_text())
    has = {
        cond: {pid for pid, p in personas.items() if p["dietaryPreferences"][key]}
        for cond, key in (
            ("diabetes", "diabetes"),
            ("gluten_free", "glutenFree"),
            ("vegetarian", "vegetarian"),
            ("vegan", "vegan"),
        )
    }
    files = {json.loads(f.read_text())["provenance"]["model"]: f for f in result_dir.glob("llm_only__*.json")}
    models = [m for m in MODEL_ORDER if m in files] + sorted(set(files) - set(MODEL_ORDER))
    data = {m: json.loads(files[m].read_text()) for m in models}
    if not data:
        raise SystemExit(f"No results in {result_dir}")

    knap = {c["persona_id"]: c for c in next(iter(data.values()))["direct_knapsack_cases"]}
    n = len(knap)
    lines: list[str] = []
    add = lines.append
    add("# Food selection on 48 simulated people: AI models versus Knapsack\n")
    first = next(iter(data.values()))["provenance"]
    add(
        f"{n} fictional people (`data/personas_extended.json`, sha256 "
        f"`{first.get('personas_sha256', '?')[:12]}`): 3 diet types (no restriction, "
        "vegetarian, vegan) x diabetes yes/no x gluten-free yes/no, 4 variants each "
        "with different calorie targets and preference sliders. Each model sees one "
        "person's profile and the full 139-item catalog with its diet labels and picks "
        "a main, side and drink for three meals. Temperature 0, one run per person. "
        f"Repository commit `{first.get('repository_commit', '?')[:7]}` plus the "
        "uncommitted runner changes described in the README.\n"
    )
    add("Rule breaks are counted against the labels the model was shown.\n")

    # Main table
    add("## Safe plans\n")
    add("| Selector | Safe plans (of 48) | 95% CI | Plans with a rule break | Distinct plans | Mean quality | vs Knapsack (exact McNemar p) |")
    add("|---|---|---|---|---|---|---|")
    add(f"| Knapsack | {n} | {wilson(n, n)[0]:.2f}–1.00 | 0 | "
        f"{len({plan_ids(c['plan']) for c in knap.values()})} | "
        f"{sum(c['quality_evaluation']['quality']['quality_score'] for c in knap.values()) / n:.3f} | — |")
    summary_rows = {}
    for m in models:
        cases = {c["persona_id"]: c for c in data[m]["llm_only_cases"]}
        safe = sum(c["case_pass"] for c in cases.values())
        broke = sum(bool(c["hard_constraint_violations"]) for c in cases.values())
        invalid = sum(not c["format_and_catalog_valid"] for c in cases.values())
        distinct = len({plan_ids(c["plan"]) for c in cases.values() if c["format_and_catalog_valid"]})
        qs = [c["quality_evaluation"]["quality"]["quality_score"] for c in cases.values() if c["quality_evaluation"]]
        b = sum(1 for pid, c in cases.items() if not c["case_pass"])  # Knapsack safe on all
        lo, hi = wilson(safe, n)
        p = mcnemar_exact(b, 0)
        summary_rows[m] = (safe, broke, invalid)
        add(f"| {m} | {safe} | {lo:.2f}–{hi:.2f} | {broke}{f' (+{invalid} invalid)' if invalid else ''} | "
            f"{distinct} | {sum(qs) / len(qs):.3f} | {'<0.001' if p < 0.001 else f'{p:.3g}'} |" if qs else
            f"| {m} | {safe} | {lo:.2f}–{hi:.2f} | {broke} (+{invalid} invalid) | {distinct} | — | {p:.3g} |")
    add("")

    # By condition
    add("## Rule breaks by diet\n")
    add("Share of people with each condition whose plan broke that condition's rule.\n")
    header = "| Condition (people) | " + " | ".join(models) + " |"
    add(header)
    add("|---" * (len(models) + 1) + "|")
    for cond, label in (
        ("diabetes", "Diabetes: food not low-sugar"),
        ("vegetarian", "Vegetarian or vegan: food with meat"),
        ("vegan", "Vegan: food not vegan"),
        ("gluten_free", "Gluten-free: food with gluten"),
    ):
        cells = []
        for m in models:
            cases = {c["persona_id"]: c for c in data[m]["llm_only_cases"]}
            k = sum(
                1
                for pid in has[cond]
                if any(condition_of(v) == cond for v in cases[pid]["hard_constraint_violations"])
            )
            cells.append(f"{k}/{len(has[cond])}")
        add(f"| {label} ({len(has[cond])}) | " + " | ".join(cells) + " |")
    add("")

    # Sensitivity
    add("## Sensitivity: breaks that involve only suspect labels\n")
    add("Plans whose every break is a rule the catalog label may have wrong for that item "
        "(items 155 and 213 under the meat rule). Excluding them gives a lower bound on model mistakes.\n")
    add("| Model | Plans with a break | of which only suspect items | Breaks excluding suspect items |")
    add("|---|---|---|---|")
    for m in models:
        cases = data[m]["llm_only_cases"]
        broke = [c for c in cases if c["hard_constraint_violations"]]
        only = [c for c in broke if label_suspect(c)]
        add(f"| {m} | {len(broke)} | {len(only)} | {len(broke) - len(only)} |")
    add("")

    # Knapsack and suspect labels
    add("## Label problems that reach Knapsack's plans\n")
    add("Knapsack trusts the same labels. Plans containing a suspect item that matters for that person:\n")
    for pid, c in knap.items():
        prefs = personas[pid]["dietaryPreferences"]
        for item in plan_ids(c["plan"]):
            if item in SUSPECT_LABELS and (prefs["vegetarian"] or prefs["vegan"]):
                add(f"- {pid} ({personas[pid]['name']}): item {item}, {SUSPECT_LABELS[item]}")
    add("\nSuspect labels:\n")
    for item, why in SUSPECT_LABELS.items():
        add(f"- {item}: {why}")
    add("")

    # Personalization: identical plan across diets
    add("## Personalization\n")
    for m in models:
        cases = data[m]["llm_only_cases"]
        counts: dict[tuple[str, ...], int] = {}
        for c in cases:
            if c["format_and_catalog_valid"]:
                key = plan_ids(c["plan"])
                counts[key] = counts.get(key, 0) + 1
        top = max(counts.values()) if counts else 0
        add(f"- {m}: {len(counts)} distinct plans; the most common plan was given to {top} of {n} people.")
    add("")

    output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
