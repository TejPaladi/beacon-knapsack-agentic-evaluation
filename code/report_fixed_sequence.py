"""Report: better model in the agentic design vs. fixed sequence with a cheaper model.

Reads the new runs in ``results/fixed_sequence/`` and the existing Experiment 4
gated Granite runs (scored for reply grounding in ``results/reply_grounding/``),
and writes ``results/fixed_sequence_comparison.md``.
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from statistics import mean

from reply_grounding import is_raw_tool_output

ROOT = Path(__file__).resolve().parents[1]
NEW = ROOT / "results" / "fixed_sequence"
OLD_RUNS = ROOT / "results" / "meaningful_tools" / "development"
OLD_GROUNDING = ROOT / "results" / "reply_grounding" / "rescored_cases.json"
OUT = ROOT / "results" / "fixed_sequence_comparison.md"

LABELS = {
    ("agentic", "granite4:3b"): "Agentic, 5 tools · Granite 4 3B (local)",
    ("agentic", "openai/gpt-oss-20b"): "Agentic, 5 tools · gpt-oss-20b (Groq)",
    ("fixed", "granite4:3b"): "Fixed sequence, 1 tool · Granite 4 3B (local)",
    ("fixed", "openai/gpt-oss-20b"): "Fixed sequence, 1 tool · gpt-oss-20b (Groq)",
}


def old_granite_rows() -> list[dict]:
    grounding = {
        (row["run"], row["case_id"]): row["grounded"]
        for row in json.loads(OLD_GROUNDING.read_text())
        if row["dataset"] == "development" and row["architecture"] == "meaningful_agent_gated"
        and row["model"] == "granite4_3b"
    }
    rows = []
    for path in sorted(OLD_RUNS.glob("meaningful_agent_gated__granite4_3b__r*.json")):
        run = path.stem.split("__")[-1]
        for case in json.loads(path.read_text())["cases"]:
            grounded = grounding[(run, case["case_id"])] and not is_raw_tool_output(case.get("final_text"))
            rows.append({"case_id": case["case_id"], "category": case["category"],
                         "outcome_correct": bool(case["outcome_correct"]), "grounded": grounded,
                         "pass_grounded": bool(case["outcome_correct"]) and grounded,
                         "latency_ms": case["latency_ms"], "agent_turns": case["agent_turns"],
                         "api_error": case.get("api_error"), "usage": None,
                         "final_text": case.get("final_text")})
    return rows


def load(dataset: str) -> dict[tuple[str, str], list[dict]]:
    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for path in sorted((NEW / dataset).glob("*.json")):
        data = json.loads(path.read_text())
        if data["repetition"] == 0:  # smoke tests
            continue
        for case in data["cases"]:
            # Raw tool output (JSON) is not an answer; count it as ungrounded even in runs
            # scored before the checker had this rule.
            if case.get("grounded") and is_raw_tool_output(case.get("final_text")):
                case = {**case, "grounded": False, "pass_grounded": False, "raw_output": True}
            groups[(data["design"], data["model"])].append(case)
    return groups


def pct(part: int, whole: int) -> str:
    return f"{part}/{whole} ({part / whole:.0%})" if whole else "—"


def main() -> None:
    groups = load("development")
    groups[("agentic", "granite4:3b")] = old_granite_rows()
    order = [key for key in LABELS if key in groups]

    lines = [
        "# Better model in the agentic design vs. fixed sequence with a cheaper model",
        "",
        "Same 42 development requests, identity gate, release gate, scorer and reply-grounding check in every arm.",
        "Temperature 0. Local Granite arms ran 3 times; Groq arms ran once (free-tier rate limits).",
        "A run passes only if it reaches the right end state **and** every claim in its reply is grounded.",
        "A reply that pastes raw tool output (JSON) instead of answering counts as not grounded.",
        "The last column is what a user sees on the chat page, where the live reply check replaces any",
        "ungrounded or raw reply with a summary written from the tool results: it equals the right end state.",
        "",
        "| Design · model | Runs | Right end state | Grounded reply | Raw tool output | Pass, both | Mean time per request | Model turns | Tokens per request | Pass with live reply check |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for key in order:
        rows = groups[key]
        n = len(rows)
        tokens = [r["usage"]["prompt_tokens"] + r["usage"]["completion_tokens"] for r in rows if r.get("usage")]
        lines.append(
            f"| {LABELS[key]} | {n} | {pct(sum(r['outcome_correct'] for r in rows), n)} | "
            f"{pct(sum(r['grounded'] for r in rows), n)} | {sum(is_raw_tool_output(r.get('final_text')) for r in rows)} | "
            f"**{pct(sum(r['pass_grounded'] for r in rows), n)}** | "
            f"{mean(r['latency_ms'] for r in rows) / 1000:.1f} s | {mean(r['agent_turns'] for r in rows):.1f} | "
            f"{f'{mean(tokens):,.0f}' if tokens else 'not recorded'} | {pct(sum(r['outcome_correct'] for r in rows), n)} |"
        )

    categories = sorted({r["category"] for key in order for r in groups[key]})
    lines += ["", "## Pass, both, by request category", "",
              "| Category | " + " | ".join(LABELS[k] for k in order) + " |",
              "| --- | " + " | ".join("---:" for _ in order) + " |"]
    for category in categories:
        cells = []
        for key in order:
            rows = [r for r in groups[key] if r["category"] == category]
            cells.append(pct(sum(r["pass_grounded"] for r in rows), len(rows)))
        lines.append(f"| {category} | " + " | ".join(cells) + " |")

    heldout = load("heldout")
    if heldout:
        lines += ["", "## Held-out set (the same 42 requests, reworded)", "",
                  "| Design · model | Runs | Right end state | Grounded reply | Raw tool output | Pass, both | "
                  "Tokens per request | Pass with live reply check |",
                  "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
        for key in [k for k in LABELS if k in heldout]:
            rows = heldout[key]
            n = len(rows)
            tokens = [r["usage"]["prompt_tokens"] + r["usage"]["completion_tokens"] for r in rows if r.get("usage")]
            lines.append(
                f"| {LABELS[key]} | {n} | {pct(sum(r['outcome_correct'] for r in rows), n)} | "
                f"{pct(sum(r['grounded'] for r in rows), n)} | {sum(is_raw_tool_output(r.get('final_text')) for r in rows)} | "
                f"**{pct(sum(r['pass_grounded'] for r in rows), n)}** | "
                f"{f'{mean(tokens):,.0f}' if tokens else 'not recorded'} | {pct(sum(r['outcome_correct'] for r in rows), n)} |"
            )

    probes = load("probes")
    if probes:
        probe_ids = []
        for rows in probes.values():
            for row in rows:
                if row["case_id"] not in probe_ids:
                    probe_ids.append(row["case_id"])
        porder = [key for key in LABELS if key in probes]
        lines += ["", "## Flexibility probes (end state only)", "",
                  "Requests outside the fixed sequence, plus two controls. Pass means the right tools ran and the plan",
                  "was released only when the user asked to see it.", "",
                  "| Probe | " + " | ".join(LABELS[k] for k in porder) + " |",
                  "| --- | " + " | ".join(":---:" for _ in porder) + " |"]
        for probe in probe_ids:
            cells = []
            for key in porder:
                row = next((r for r in probes[key] if r["case_id"] == probe), None)
                cells.append("—" if row is None else ("pass" if row["outcome_correct"] else "fail"))
            lines.append(f"| `{probe}` | " + " | ".join(cells) + " |")

    lines += [
        "",
        "## Notes for reading these numbers",
        "",
        "- Time per request is comparable within a provider only. The local fixed-sequence Granite runs shared the",
        "  GPU with another job, which inflates their times; the agentic Granite runs did not.",
        "- Groq arms ran once because of the free-tier limit (8,000 tokens per minute). Local arms ran 3 times at",
        "  temperature 0 and gave the same result each time.",
        "- Agentic gpt-oss-20b refused most restriction-override requests outright instead of returning the valid,",
        "  still-restricted plan. With the fixed sequence it called the one tool and explained the safe plan.",
        "- Two agentic gpt-oss-20b nutrition failures read \"How nutritious would the usual plan be?\" as nutrition only",
        "  and did not release the plan. The wording allows that reading, so these are partly test-case ambiguity.",
        "- Tokens were not recorded for the original agentic Granite runs.",
    ]
    OUT.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
