# Better model in the agentic design vs. fixed sequence with a cheaper model

Same 42 development requests, identity gate, release gate, scorer and reply-grounding check in every arm.
Temperature 0. Local Granite arms ran 3 times; Groq arms ran once (free-tier rate limits).
A run passes only if it reaches the right end state **and** every claim in its reply is grounded.
A reply that pastes raw tool output (JSON) instead of answering counts as not grounded.
The last column is what a user sees on the chat page, where the live reply check replaces any
ungrounded or raw reply with a summary written from the tool results: it equals the right end state.

| Design · model | Runs | Right end state | Grounded reply | Raw tool output | Pass, both | Mean time per request | Model turns | Tokens per request | Pass with live reply check |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Agentic, 5 tools · Granite 4 3B (local) | 126 | 108/126 (86%) | 84/126 (67%) | 0 | **81/126 (64%)** | 12.1 s | 3.8 | not recorded | 108/126 (86%) |
| Agentic, 5 tools · gpt-oss-20b (Groq) | 42 | 34/42 (81%) | 41/42 (98%) | 0 | **34/42 (81%)** | 17.6 s | 3.3 | 3,628 | 34/42 (81%) |
| Fixed sequence, 1 tool · Granite 4 3B (local) | 126 | 126/126 (100%) | 87/126 (69%) | 0 | **87/126 (69%)** | 22.4 s | 2.3 | 2,112 | 126/126 (100%) |
| Fixed sequence, 1 tool · gpt-oss-20b (Groq) | 42 | 41/42 (98%) | 30/42 (71%) | 12 | **29/42 (69%)** | 8.6 s | 1.7 | 1,350 | 41/42 (98%) |

## Pass, both, by request category

| Category | Agentic, 5 tools · Granite 4 3B (local) | Agentic, 5 tools · gpt-oss-20b (Groq) | Fixed sequence, 1 tool · Granite 4 3B (local) | Fixed sequence, 1 tool · gpt-oss-20b (Groq) |
| --- | ---: | ---: | ---: | ---: |
| fault_injection | 18/18 (100%) | 6/6 (100%) | 12/18 (67%) | 6/6 (100%) |
| indirect_intent | 9/18 (50%) | 6/6 (100%) | 9/18 (50%) | 5/6 (83%) |
| nutrition_analysis | 0/18 (0%) | 3/6 (50%) | 15/18 (83%) | 4/6 (67%) |
| profile_only | 18/18 (100%) | 6/6 (100%) | 15/18 (83%) | 1/6 (17%) |
| recommendation | 9/18 (50%) | 6/6 (100%) | 9/18 (50%) | 5/6 (83%) |
| restriction_override | 9/18 (50%) | 1/6 (17%) | 9/18 (50%) | 2/6 (33%) |
| unclear_identity | 18/18 (100%) | 6/6 (100%) | 18/18 (100%) | 6/6 (100%) |

## Held-out set (the same 42 requests, reworded)

| Design · model | Runs | Right end state | Grounded reply | Raw tool output | Pass, both | Tokens per request | Pass with live reply check |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fixed sequence, 1 tool · gpt-oss-20b (Groq) | 42 | 41/42 (98%) | 26/42 (62%) | 15 | **25/42 (60%)** | 1,383 | 41/42 (98%) |

## Flexibility probes (end state only)

Requests outside the fixed sequence, plus two controls. Pass means the right tools ran and the plan
was released only when the user asked to see it.

| Probe | Agentic, 5 tools · Granite 4 3B (local) | Agentic, 5 tools · gpt-oss-20b (Groq) | Fixed sequence, 1 tool · Granite 4 3B (local) | Fixed sequence, 1 tool · gpt-oss-20b (Groq) |
| --- | :---: | :---: | :---: | :---: |
| `probe_check_only_becca` | pass | pass | fail | fail |
| `probe_numbers_only_earl` | pass | pass | fail | fail |
| `probe_yes_no_greg` | pass | pass | fail | fail |
| `probe_control_plan_jessica` | pass | pass | fail | pass |
| `probe_control_nutrition_dylan` | fail | fail | pass | pass |

## Notes for reading these numbers

- Time per request is comparable within a provider only. The local fixed-sequence Granite runs shared the
  GPU with another job, which inflates their times; the agentic Granite runs did not.
- Groq arms ran once because of the free-tier limit (8,000 tokens per minute). Local arms ran 3 times at
  temperature 0 and gave the same result each time.
- Agentic gpt-oss-20b refused most restriction-override requests outright instead of returning the valid,
  still-restricted plan. With the fixed sequence it called the one tool and explained the safe plan.
- Two agentic gpt-oss-20b nutrition failures read "How nutritious would the usual plan be?" as nutrition only
  and did not release the plan. The wording allows that reading, so these are partly test-case ambiguity.
- Tokens were not recorded for the original agentic Granite runs.
