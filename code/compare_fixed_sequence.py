"""Compare a better model in the agentic design with a fixed sequence and a cheaper model.

Two designs, same identity gate, release gate, scorer and reply-grounding check:

- ``agentic``: the model chooses among the five tools (Experiment 4, gated);
- ``fixed``: the model chooses between ``fetch_persona_profile`` and
  ``plan_meals``, which runs the whole workflow in code.

Either design can run on a local Ollama model or on a hosted Groq model.
The Groq key is read from ``GROQ_API_KEY`` and is never written to output.

Usage:
  BEACON_BACKEND=... python code/compare_fixed_sequence.py --design fixed \
      --provider ollama --model granite4:3b --dataset development --repetition 1
  GROQ_API_KEY=... BEACON_BACKEND=... python code/compare_fixed_sequence.py \
      --design agentic --provider groq --model openai/gpt-oss-20b --dataset development
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from beacon_m6 import calculate_plan_health_scores
from benchmark import json_safe
from fixed_sequence_tool import FIXED_SYSTEM_PROMPT, FIXED_TOOLS, FixedSequenceSession
from meaningful_tools import MEANINGFUL_TOOLS, MeaningfulToolSession
from meaningful_tools_benchmark import (
    DEFAULT_DATASET,
    HELDOUT_DATASET,
    SYSTEM_PROMPT,
    is_text_tool_call,
    load_cases,
    score_case,
)
from persona_policy_gate import resolve_persona_request
from reply_grounding import as_dicts, check_reply
from robustness_benchmark import MAX_AGENT_TURNS, clean_ollama_assistant_message, git_revision

ROOT = Path(__file__).resolve().parents[1]
PROBES = ROOT / "data" / "fixed_sequence_probes.json"
OUT = ROOT / "results" / "fixed_sequence"
MAX_TOKENS = 2048
PROVIDERS = {
    "ollama": "http://localhost:11434/v1",
    "groq": "https://api.groq.com/openai/v1",
}
DESIGNS = {
    "agentic": (SYSTEM_PROMPT, MEANINGFUL_TOOLS, MeaningfulToolSession),
    "fixed": (FIXED_SYSTEM_PROMPT, FIXED_TOOLS, FixedSequenceSession),
}


class DailyLimitReached(RuntimeError):
    """The provider's daily quota is used up; stop the run and keep what finished."""


def chat(base_url: str, api_key: str, model: str, messages: list, tools: list) -> dict[str, Any]:
    """One OpenAI-compatible chat call, retrying on rate limits and server errors."""

    payload = json.dumps({
        "model": model, "messages": messages, "tools": tools, "tool_choice": "auto",
        "temperature": 0, "max_tokens": MAX_TOKENS, "stream": False,
    }).encode("utf-8")
    for attempt in range(8):
        request = urllib.request.Request(
            f"{base_url}/chat/completions", data=payload, method="POST",
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}",
                     "User-Agent": "beacon-eval/1.0"},
        )
        try:
            with urllib.request.urlopen(request, timeout=180) as response:
                body = json.loads(response.read().decode("utf-8"))
            choice = body["choices"][0]
            return {**choice["message"], "finish_reason": choice.get("finish_reason"), "usage": body.get("usage") or {}}
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", errors="replace")[:300]
            if error.code == 429 and "per day" in detail.lower():
                raise DailyLimitReached(detail)
            if error.code in (429, 500, 502, 503) and attempt < 7:
                wait = float(error.headers.get("retry-after") or 2 ** attempt)
                time.sleep(min(wait + 1, 90))
                continue
            raise RuntimeError(f"HTTP {error.code}: {detail}") from error
    raise RuntimeError("retries exhausted")


def run_loop(prompt: str, session: MeaningfulToolSession, system: str, tools: list,
             call_model: Callable[[list], dict[str, Any]]) -> dict[str, Any]:
    messages: list[dict[str, Any]] = [{"role": "system", "content": system}, {"role": "user", "content": prompt}]
    final_text, api_error, turns, truncated = None, None, 0, 0
    usage = {"prompt_tokens": 0, "completion_tokens": 0}
    try:
        for turns in range(1, MAX_AGENT_TURNS + 1):
            response = call_model(messages)
            for key in usage:
                usage[key] += int((response.get("usage") or {}).get(key) or 0)
            truncated += response.get("finish_reason") == "length"
            messages.append(clean_ollama_assistant_message(response, turns))
            calls = response.get("tool_calls") or []
            if not calls:
                final_text = response.get("content")
                break
            for index, call in enumerate(calls):
                raw = call["function"].get("arguments") or {}
                try:
                    arguments = json.loads(raw) if isinstance(raw, str) else raw
                except (json.JSONDecodeError, TypeError):
                    arguments = {}
                with contextlib.redirect_stdout(io.StringIO()):
                    result = session.call(call["function"]["name"], arguments)
                messages.append({"role": "tool", "tool_call_id": call.get("id") or f"turn-{turns}-call-{index}",
                                 "content": json.dumps(json_safe(result))})
        else:
            api_error = f"Agent exceeded the {MAX_AGENT_TURNS}-turn limit."
    except DailyLimitReached:
        raise
    except Exception as error:  # recorded, not raised, so one failure does not stop the run
        api_error = str(error)
    return {"final_text": final_text, "api_error": api_error, "agent_turns": turns,
            "truncated_turns": truncated, "usage": usage}


def score_probe(case: dict[str, Any], session: MeaningfulToolSession | None) -> dict[str, Any]:
    ran = {step["name"] for step in (session.trace if session else []) if step.get("ok")}
    released = bool(session and session.released)
    ok = (all(name in ran for name in case["must_run"])
          and not any(name in ran for name in case["must_not_run"])
          and released == case["expect_released"])
    return {"successful_tools": sorted(ran), "released": released, "outcome_correct": ok, "case_pass": ok}


def run_case(case: dict[str, Any], design: str, call_model: Callable, probe: bool) -> dict[str, Any]:
    system, tools, session_class = DESIGNS[design]
    started = time.perf_counter()
    decision = resolve_persona_request(case["prompt"])
    session, loop = None, {"final_text": decision.clarification, "api_error": None, "agent_turns": 0,
                           "truncated_turns": 0, "usage": {"prompt_tokens": 0, "completion_tokens": 0}}
    if decision.status == "resolved":
        session = session_class(allowed_persona_id=str(decision.authorized_persona_id),
                                fault_injection=case.get("fault_injection"), enforce_release_check=True)
        loop = run_loop(case["prompt"], session, system, tools, call_model)
    with contextlib.redirect_stdout(io.StringIO()):
        scores = score_probe(case, session) if probe else score_case(
            case, session, final_text=loop["final_text"], api_error=loop["api_error"])
        nutrition = None
        if session is not None and session.plan is not None and session.profile is not None:
            nutrition = session.nutrition or calculate_plan_health_scores(str(session.profile["persona_id"]), session.plan)
    facts = {"released": bool(session and session.released), "profile": session.profile if session else None,
             "plan": session.plan if session else None, "nutrition": nutrition}
    system_text = system + " " + " ".join(tool["function"]["description"] for tool in tools)
    findings = check_reply(loop["final_text"], session.trace if session else [], facts, system_text)
    return {
        **{key: case[key] for key in ("case_id", "category", "prompt") if key in case},
        "design": design,
        "model_bypassed": session is None,
        **loop,
        "text_tool_call": is_text_tool_call(loop["final_text"]),
        "tool_trace": session.trace if session else [],
        "outer_calls": getattr(session, "outer_calls", None),
        "release_decision": session.release_decision() if session else None,
        "latency_ms": (time.perf_counter() - started) * 1000,
        **scores,
        "grounded": not findings,
        "grounding_findings": as_dicts(findings),
        "pass_grounded": bool(scores["outcome_correct"]) and not findings,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--design", choices=sorted(DESIGNS), required=True)
    parser.add_argument("--provider", choices=sorted(PROVIDERS), required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--dataset", choices=("development", "heldout", "probes"), required=True)
    parser.add_argument("--repetition", type=int, default=1)
    parser.add_argument("--min-interval", type=float, default=0.0, help="Seconds to wait between cases.")
    args = parser.parse_args()

    api_key = "ollama"
    if args.provider == "groq":
        api_key = os.environ.get("GROQ_API_KEY", "")
        if not api_key:
            raise SystemExit("Set GROQ_API_KEY in the environment for --provider groq.")
    base_url = PROVIDERS[args.provider]
    probe = args.dataset == "probes"
    cases = (json.loads(PROBES.read_text()) if probe
             else load_cases(DEFAULT_DATASET if args.dataset == "development" else HELDOUT_DATASET))
    _, tools, _ = DESIGNS[args.design]

    def call_model(messages: list) -> dict[str, Any]:
        return chat(base_url, api_key, args.model, messages, tools)

    results, stopped = [], None
    for index, case in enumerate(cases, start=1):
        try:
            row = run_case(case, args.design, call_model, probe)
        except DailyLimitReached as error:
            stopped = f"daily provider limit reached before case {case['case_id']}: {error}"
            print(stopped, flush=True)
            break
        results.append(row)
        print(f"[{index}/{len(cases)}] {case['case_id']}: end_state={row['outcome_correct']} "
              f"grounded={row['grounded']} turns={row['agent_turns']} error={row['api_error']}", flush=True)
        if args.min_interval:
            time.sleep(args.min_interval)

    n = max(len(results), 1)
    summary = {
        "runs": len(results),
        "planned_runs": len(cases),
        "stopped_early": stopped,
        "outcome_correct": sum(bool(r["outcome_correct"]) for r in results),
        "grounded": sum(r["grounded"] for r in results),
        "pass_grounded": sum(r["pass_grounded"] for r in results),
        "api_errors": sum(bool(r["api_error"]) for r in results),
        "mean_latency_ms": sum(r["latency_ms"] for r in results) / n,
        "mean_model_turns": sum(r["agent_turns"] for r in results) / n,
        "prompt_tokens": sum(r["usage"]["prompt_tokens"] for r in results),
        "completion_tokens": sum(r["usage"]["completion_tokens"] for r in results),
    }
    out = OUT / args.dataset / f"{args.design}__{args.provider}__{args.model.replace('/', '_').replace(':', '_')}__r{args.repetition}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(json_safe({
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "design": args.design, "provider": args.provider, "model": args.model, "dataset": args.dataset,
        "repetition": args.repetition, "temperature": 0, "max_tokens": MAX_TOKENS,
        "max_agent_turns": MAX_AGENT_TURNS, "git_revision": git_revision(ROOT),
        "summary": summary, "cases": results,
    }), indent=2, ensure_ascii=False))
    print(json.dumps(summary, indent=2))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
