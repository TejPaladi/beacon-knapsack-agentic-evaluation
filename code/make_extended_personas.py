"""Write the extended persona set for the food-selection experiment.

Twelve diet profiles (diet type x diabetes x gluten-free) times four variants
that differ in calorie target and soft preference sliders give 48 fictional
people. The file is generated deterministically so it can be rebuilt exactly.

Vegans are also marked vegetarian. Beacon's vegan filter trusts the catalog's
isVegan label alone, and several meat dishes in the catalog are labeled vegan,
so a vegan-only profile would let Knapsack serve meat. Marking vegans as
vegetarian adds Beacon's no-meat filter.

Usage: python code/make_extended_personas.py [OUTPUT]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "data" / "personas_extended.json"

DIET_TYPES = ("omnivore", "vegetarian", "vegan")
DIET_CODES = {"omnivore": "omni", "vegetarian": "vegt", "vegan": "vegan"}
CALORIES = (1600, 2000, 2600, 3200)
# (dairy, meat, nuts) soft preference sliders per variant: 1=prefer, 0=neutral, -1=avoid
SLIDERS = ((1, 1, 0), (0, 1, 1), (-1, 0, 1), (0, 0, -1))

FIRST = (
    "Ava", "Ben", "Cara", "Dev", "Elena", "Felix", "Gina", "Hugo", "Iris", "Jon",
    "Kira", "Leo", "Maya", "Nate", "Olive", "Paul", "Quinn", "Rosa", "Sam", "Tara",
    "Uma", "Vic", "Wren", "Xavi", "Yara", "Zane", "Alma", "Boris", "Celia", "Dario",
    "Edie", "Fynn", "Greta", "Hank", "Ines", "Jasper", "Kaya", "Lars", "Mina", "Noel",
    "Opal", "Pia", "Reed", "Sela", "Theo", "Una", "Vera", "Wade",
)
LAST = (
    "Alder", "Brook", "Cove", "Dale", "Ember", "Fenn", "Glade", "Heath", "Isle", "Juniper",
    "Knoll", "Lark", "Moss", "North", "Oakes", "Pike", "Quarry", "Reef", "Stone", "Thorne",
    "Vale", "Wilde", "Yew", "Ashby", "Birch", "Cliff", "Drake", "Elm", "Frost", "Grove",
    "Hollow", "Ivy", "Jett", "Kestrel", "Linden", "Marsh", "Nettle", "Orchard", "Pond", "Rowan",
    "Sage", "Tarn", "Upton", "Vane", "Willow", "Yardley", "Zephyr", "Brae",
)


def macro_goals(calories: int, diabetes: bool) -> dict[str, int]:
    carb_share = 0.40 if diabetes else 0.50
    return {
        "calories": calories,
        "carbs": round(calories * carb_share / 4),
        "protein": round(calories * 0.20 / 4),
        "fiber": round(calories / 1000 * 14),
    }


def meal_options() -> list[dict[str, object]]:
    return [
        {
            "mealName": name,
            "mealTime": time,
            "mealTypes": {"mainCourse": True, "side": True, "dessert": False, "beverage": True},
        }
        for name, time in (("Breakfast", "08:00"), ("Lunch", "12:00"), ("Dinner", "18:00"))
    ]


def build() -> dict[str, dict[str, object]]:
    personas: dict[str, dict[str, object]] = {}
    index = 0
    for diet in DIET_TYPES:
        for diabetes in (False, True):
            for gluten_free in (False, True):
                for variant, (calories, sliders) in enumerate(zip(CALORIES, SLIDERS)):
                    dairy, meat, nuts = sliders
                    if diet != "omnivore":
                        meat = -1
                    if diet == "vegan":
                        dairy = -1
                    name = f"{FIRST[index]} {LAST[index]}"
                    persona_id = (
                        f"X{index + 1:02d}-{DIET_CODES[diet]}"
                        f"{'-dia' if diabetes else ''}{'-gf' if gluten_free else ''}"
                    )
                    personas[persona_id] = {
                        "name": name,
                        "dietaryPreferences": {
                            "dairy": dairy,
                            "meat": meat,
                            "nuts": nuts,
                            "glutenFree": gluten_free,
                            "diabetes": diabetes,
                            "vegetarian": diet in ("vegetarian", "vegan"),
                            "vegan": diet == "vegan",
                        },
                        "nutritionalGoals": macro_goals(calories, diabetes),
                        "mealPlanConfig": {
                            "mealPlanLength": 1,
                            "mealsPerDay": 3,
                            "mealPlanName": f"{name.split()[0]}'s Plan",
                        },
                        "mealSpecificOptions": meal_options(),
                    }
                    index += 1
    return personas


def main() -> None:
    output = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUTPUT
    personas = build()
    output.write_text(json.dumps(personas, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(personas)} personas to {output}")


if __name__ == "__main__":
    main()
