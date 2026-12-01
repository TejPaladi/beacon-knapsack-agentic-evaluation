# Food selection on 48 simulated people: AI models versus Knapsack

48 fictional people (`data/personas_extended.json`, sha256 `74c21837bd88`): 3 diet types (no restriction, vegetarian, vegan) x diabetes yes/no x gluten-free yes/no, 4 variants each with different calorie targets and preference sliders. Each model sees one person's profile and the full 139-item catalog with its diet labels and picks a main, side and drink for three meals. Temperature 0, one run per person. Repository commit `18622fd` plus the uncommitted runner changes described in the README.

Rule breaks are counted against the labels the model was shown.

## Safe plans

| Selector | Safe plans (of 48) | 95% CI | Plans with a rule break | Distinct plans | Mean quality | vs Knapsack (exact McNemar p) |
|---|---|---|---|---|---|---|
| Knapsack | 48 | 0.93–1.00 | 0 | 29 | 0.867 | — |
| granite4:3b | 32 | 0.53–0.78 | 16 | 1 | 0.486 | <0.001 |
| llama3.2:1b | 16 | 0.22–0.47 | 32 | 1 | 0.288 | <0.001 |
| llama3.2:3b | 8 | 0.09–0.30 | 40 | 1 | 0.145 | <0.001 |
| phi4-mini:3.8b | 8 | 0.09–0.30 | 40 | 1 | 0.147 | <0.001 |
| qwen3.5:4b | 18 | 0.25–0.52 | 30 | 17 | 0.325 | <0.001 |

## Rule breaks by diet

Share of people with each condition whose plan broke that condition's rule.

| Condition (people) | granite4:3b | llama3.2:1b | llama3.2:3b | phi4-mini:3.8b | qwen3.5:4b |
|---|---|---|---|---|---|
| Diabetes: food not low-sugar (24) | 0/24 | 24/24 | 24/24 | 24/24 | 2/24 |
| Vegetarian or vegan: food with meat (32) | 0/32 | 0/32 | 32/32 | 32/32 | 28/32 |
| Vegan: food not vegan (16) | 16/16 | 16/16 | 16/16 | 16/16 | 14/16 |
| Gluten-free: food with gluten (24) | 0/24 | 0/24 | 0/24 | 0/24 | 0/24 |

## Sensitivity: breaks that involve only suspect labels

Plans whose every break is a rule the catalog label may have wrong for that item (items 155 and 213 under the meat rule). Excluding them gives a lower bound on model mistakes.

| Model | Plans with a break | of which only suspect items | Breaks excluding suspect items |
|---|---|---|---|
| granite4:3b | 16 | 0 | 16 |
| llama3.2:1b | 32 | 0 | 32 |
| llama3.2:3b | 40 | 0 | 40 |
| phi4-mini:3.8b | 40 | 0 | 40 |
| qwen3.5:4b | 30 | 15 | 15 |

## Label problems that reach Knapsack's plans

Knapsack trusts the same labels. Plans containing a suspect item that matters for that person:

- X36-vegan (Jasper Marsh): item 215, bacon-candy (M&Ms, white chocolate, pretzels; no bacon): labeled vegan and dairy-free
- X40-vegan-gf (Noel Rowan): item 215, bacon-candy (M&Ms, white chocolate, pretzels; no bacon): labeled vegan and dairy-free

Suspect labels:

- 155: Dunkin' Avocado Toast: labeled meat
- 213: egg-in-an-avocado-hole: labeled meat
- 153: Dunkin' Snackin' Bacon: labeled vegan
- 215: bacon-candy (M&Ms, white chocolate, pretzels; no bacon): labeled vegan and dairy-free
- 3001: oven-baked-smothered-chicken: labeled vegan
- 3002: collard-greens-with-smoked-turkey: labeled vegan
- 3103: turkey-taco-lettuce-cups: labeled vegan
- 3105: fish-tacos-with-cabbage-slaw: labeled vegan
- 3107: chicken-tostada-salad: labeled vegan
- 3202: chicken-cacciatore-with-peppers: labeled vegan
- 3208: tuscan-salmon-with-spinach: labeled vegan
- 3307: turkey-keema-peas: labeled vegan

## Personalization

- granite4:3b: 1 distinct plans; the most common plan was given to 48 of 48 people.
- llama3.2:1b: 1 distinct plans; the most common plan was given to 48 of 48 people.
- llama3.2:3b: 1 distinct plans; the most common plan was given to 48 of 48 people.
- phi4-mini:3.8b: 1 distinct plans; the most common plan was given to 48 of 48 people.
- qwen3.5:4b: 17 distinct plans; the most common plan was given to 14 of 48 people.

