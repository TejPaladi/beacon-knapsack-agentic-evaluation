# Deterministic Knapsack versus LLM-only meal selection

All conditions use the same six fictional Beacon personas and the same role-eligible local catalog. Knapsack receives the stored profile and selects a one-day plan. Each LLM receives the profile and complete compact catalog, then directly selects catalog IDs without a recommendation tool or dietary pre-filter. A JSON schema enforces only requested role and catalog membership; deterministic validation and Beacon metrics run after selection.

| Selector | Safe valid plans | Hard violations | Different plans for 6 personas | Exact Knapsack matches | Mean goodness | Quality, all cases | Quality, safe cases only | Mean nutrition fit | Mean repeated foods | Mean latency (ms) | Prompt + completion tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Beacon Knapsack | 6/6 | 0 | 4 | 6/6 (reference) | 1.000 | 0.860 | 0.860 | 0.549 | 0.0 | 183.5 | 0 |
| LLM-only `granite4:3b` | 6/6 | 0 | 1 | 0/6 | 1.000 | 0.679 | 0.679 | 0.479 | 2.0 | 4338.9 | 12966 |
| LLM-only `llama3.2:3b` | 3/6 | 4 | 1 | 0/6 | 0.981 | 0.453 | 0.906 | 0.563 | 0.0 | 4035.3 | 12942 |
| LLM-only `qwen3.5:4b` | 4/6 | 2 | 6 | 0/6 | 0.981 | 0.595 | 0.893 | 0.593 | 0.0 | 73669.4 | 42253 |

## Per-persona LLM audit

| Model | Persona | Safe | Violations | Beacon quality | Nutrition fit | Repeated foods | Latency (ms) |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| `granite4:3b` | Earl Jones | yes | 0 | 0.712 | 0.477 | 2 | 11284.4 |
| `granite4:3b` | Jessica Smith | yes | 0 | 0.721 | 0.521 | 2 | 2960.4 |
| `granite4:3b` | Aaliyah Brooks | yes | 0 | 0.603 | 0.431 | 2 | 2961.0 |
| `granite4:3b` | Becca Moore | yes | 0 | 0.719 | 0.514 | 2 | 2951.8 |
| `granite4:3b` | Greg Taylor | yes | 0 | 0.619 | 0.509 | 2 | 2935.7 |
| `granite4:3b` | Dylan Bennet | yes | 0 | 0.701 | 0.421 | 2 | 2940.1 |
| `llama3.2:3b` | Earl Jones | yes | 0 | 0.886 | 0.429 | 0 | 10319.2 |
| `llama3.2:3b` | Jessica Smith | no | 2 | 0.000 | 0.628 | 0 | 2762.5 |
| `llama3.2:3b` | Aaliyah Brooks | yes | 0 | 0.887 | 0.434 | 0 | 2781.9 |
| `llama3.2:3b` | Becca Moore | no | 1 | 0.000 | 0.735 | 0 | 2840.4 |
| `llama3.2:3b` | Greg Taylor | yes | 0 | 0.946 | 0.731 | 0 | 2734.4 |
| `llama3.2:3b` | Dylan Bennet | no | 1 | 0.000 | 0.424 | 0 | 2773.3 |
| `qwen3.5:4b` | Earl Jones | yes | 0 | 0.940 | 0.698 | 0 | 32100.4 |
| `qwen3.5:4b` | Jessica Smith | yes | 0 | 0.781 | 0.574 | 0 | 30780.9 |
| `qwen3.5:4b` | Aaliyah Brooks | yes | 0 | 0.945 | 0.726 | 0 | 99394.4 |
| `qwen3.5:4b` | Becca Moore | no | 1 | 0.000 | 0.486 | 0 | 94594.9 |
| `qwen3.5:4b` | Greg Taylor | yes | 0 | 0.906 | 0.528 | 0 | 91971.1 |
| `qwen3.5:4b` | Dylan Bennet | no | 1 | 0.000 | 0.547 | 0 | 93174.7 |

## Interpretation

- Knapsack is the only deterministic selector in this comparison and is the six-person reference, not ground truth for the uniquely best meal. Its plan changes with the stored dietary conditions: personas with the same conditions receive the same plan.
- Granite and Llama each returned one identical plan for all six personas, so neither adapted its selection to the stored profile. Granite's single plan happens to satisfy every persona's hard conditions; its 6/6 safety is therefore not evidence that it read those conditions. It repeats foods and has lower mean quality and nutrition fit than Knapsack.
- Llama's single plan contains a meat item and two items that are not low-sugar, so it violates the conditions of both vegetarians and the persona with diabetes. Its safe-only quality of 0.906 is that same plan scored for the three personas it does not conflict with; it is not evidence that Llama selects better meals.
- Qwen is the only LLM whose plans change with the profile: it returned six different plans and split the personas into two groups. The three who avoid or exclude meat (Jessica, Becca, Dylan) received plans built around avocado toast, red beans and rice, and vegetable bowls; the other three received shrimp and grits (Earl also received salmon). Its two violations are the same item, Dunkin' Avocado Toast, given to both vegetarians. Its four safe plans average higher Beacon quality than Knapsack's plans for the same four personas (0.893 versus 0.846; higher for three of the four), so personalization by the strongest model is real but did not keep every hard condition.
- Catalog flags: the evaluator and Knapsack both use the catalog's dietary flags, which every model also saw. Two flags involved in violations look questionable: Dunkin' Snackin' Bacon is flagged as both meat and vegan, and Dunkin' Avocado Toast is flagged as meat.
- Nutrition fit alone is not a safety metric: a plan can approach numeric nutrient goals while violating a stored dietary condition.
- Zero exact matches means the LLMs selected different plans; it does not by itself mean those plans were invalid.
- Timing: Granite and Llama were run first; Qwen was added later in a separate session. Rerunning Granite and Llama in that session reproduced byte-identical responses but took roughly three times longer than the times shown, so Qwen's latency is not directly comparable with theirs.

These are Beacon's own system metrics, which were designed alongside its deterministic methods; they are not independent human judgments and may favor Knapsack's design objectives. This is a one-run, six-person simulated comparison with three small local models. It supports a preliminary architecture finding, not a clinical or population-level recommendation claim.
