# Per-meal budget ranges — schema 1.2

The shared source of truth remains shared/models.py. New optional food.meal_budgets keys are breakfast, lunch, dinner and snacks. Each value contains minimum (nonnegative), maximum (positive, >= minimum), and strict_maximum (default false). Amounts are per person in budget.currency. Both bounds must be supplied or the meal omitted. Currency changes require users to review amounts; no automatic FX conversion is performed.

Example:
```json
"meal_budgets": {
  "breakfast": {"minimum": 50, "maximum": 100, "strict_maximum": false},
  "lunch": {"minimum": 100, "maximum": 180, "strict_maximum": false},
  "dinner": {"minimum": 150, "maximum": 300, "strict_maximum": true}
}
```

Existing 1.1 inputs remain accepted. The Streamlit form now emits 1.2. The legacy preferred_meal_budget is still accepted as a whole-party target for older inputs; when meal_budgets is supplied, per-meal grouping owns the meal-level comparison. Whole-trip food and total ceilings remain whole-party constraints.

Google priceRange is requested and normalized with its original currency. Google startPrice is inclusive and endPrice is exclusive; missing endPrice means unbounded above, not zero. Missing or invalid ranges remain null. Price categories are never converted into made-up amounts.

Results compare the general provider venue range against each meal:
- in_range: venue range lies within the user's interval.
- below_maximum: range is below the maximum and extends below the preferred minimum.
- cheaper: cheaper than the preferred minimum; retained.
- overlap: some prices may fit, but maximum cannot be established; confirmation required.
- above_budget: minimum exceeds meal maximum; excluded.
- unknown: no numeric range or different currency; confirmation required.

Strict maximum excludes overlap and unknown estimates. It filters provider estimates, not a guarantee of the final bill. General venue ranges may be unsuitable for a particular breakfast/snack menu; always label this limitation. Whole-party estimates multiply by adults+children without assumed child discounts. The coordinator must still allocate meals and verify cumulative spending, drinks, service charges and other unknown costs. A general venue range is not silently used as an exact meal cost.

Scope: no shared input fields were renamed, and meal budgets are not re-asked inside the restaurant module. Coordinate adoption of schema 1.2 through the shared PR before teammates build against it.

Source: https://developers.google.com/maps/documentation/places/web-service/reference/rest/v1/places#PriceRange
