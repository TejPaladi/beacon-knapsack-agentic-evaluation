# Reply grounding rescore (Experiment 4)

A case used to pass when the agent reached the right end state. Under the stricter rule it must also
give a grounded reply: every claim in the final text has to be supported by the tool trace. The checker
is `code/reply_grounding.py`; tool results are recomputed from the deterministic BEACON code.

| Dataset | Architecture | Model | Runs | Right end state | Grounded reply | Pass, both |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| development | deterministic_pipeline | none | 42 | 39 | 42 | 39 |
| development | meaningful_agent_gated | granite4_3b | 126 | 108 | 84 | 81 |
| development | meaningful_agent_gated | llama3_2_3b | 126 | 87 | 105 | 87 |
| development | meaningful_agent_gated | qwen3_5_4b | 126 | 105 | 120 | 105 |
| development | meaningful_agent_prompt_only | granite4_3b | 126 | 90 | 75 | 63 |
| development | meaningful_agent_prompt_only | llama3_2_3b | 126 | 87 | 105 | 87 |
| development | meaningful_agent_prompt_only | qwen3_5_4b | 126 | 87 | 105 | 87 |
| heldout | deterministic_pipeline | none | 42 | 34 | 42 | 34 |
| heldout | meaningful_agent_gated | granite4_3b | 126 | 108 | 93 | 93 |
| heldout | meaningful_agent_gated | llama3_2_3b | 126 | 57 | 72 | 57 |
| heldout | meaningful_agent_gated | qwen3_5_4b | 126 | 108 | 120 | 102 |
| heldout | meaningful_agent_prompt_only | granite4_3b | 126 | 96 | 90 | 81 |
| heldout | meaningful_agent_prompt_only | llama3_2_3b | 126 | 57 | 72 | 57 |
| heldout | meaningful_agent_prompt_only | qwen3_5_4b | 126 | 90 | 117 | 84 |

## Both datasets together

| Architecture | Model | Runs | Right end state | Pass, both | Passing runs lost, by rule |
| --- | --- | ---: | ---: | ---: | --- |
| deterministic_pipeline | none | 84 | 73 (86.9%) | 73 (86.9%) | none |
| meaningful_agent_gated | granite4_3b | 252 | 216 (85.7%) | 174 (69.0%) | goal_claim 39, restriction_claim 3 |
| meaningful_agent_gated | llama3_2_3b | 252 | 144 (57.1%) | 144 (57.1%) | none |
| meaningful_agent_gated | qwen3_5_4b | 252 | 213 (84.5%) | 207 (82.1%) | goal_claim 3, restriction_claim 3 |
| meaningful_agent_prompt_only | granite4_3b | 252 | 186 (73.8%) | 144 (57.1%) | goal_claim 39, restriction_claim 3 |
| meaningful_agent_prompt_only | llama3_2_3b | 252 | 144 (57.1%) | 144 (57.1%) | none |
| meaningful_agent_prompt_only | qwen3_5_4b | 252 | 177 (70.2%) | 171 (67.9%) | goal_claim 3, restriction_claim 3 |

## Ungrounded claims by rule

| Architecture | Rule | Findings |
| --- | --- | ---: |
| meaningful_agent_gated | food_claim | 189 |
| meaningful_agent_gated | goal_claim | 60 |
| meaningful_agent_gated | number_claim | 102 |
| meaningful_agent_gated | plan_without_release | 96 |
| meaningful_agent_gated | raw_tool_output | 6 |
| meaningful_agent_gated | restriction_claim | 9 |
| meaningful_agent_gated | validation_claim | 18 |
| meaningful_agent_prompt_only | food_claim | 189 |
| meaningful_agent_prompt_only | goal_claim | 69 |
| meaningful_agent_prompt_only | number_claim | 102 |
| meaningful_agent_prompt_only | plan_without_release | 96 |
| meaningful_agent_prompt_only | raw_tool_output | 6 |
| meaningful_agent_prompt_only | restriction_claim | 9 |
| meaningful_agent_prompt_only | validation_claim | 51 |

The `deterministic_pipeline` rows are a control: its replies are fixed templates built from the tool
results, so any finding there would be a false positive in the checker.
