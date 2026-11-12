from decimal import Decimal
import unittest
from pydantic import ValidationError
from shared.models import TripPreferences, MealBudget, VenuePriceRange
from modules.restaurants.google_places import normalize_price_range, FIELDS
from modules.restaurants.meals import group_meals
from modules.restaurants import RestaurantResult
from tests.test_restaurant_meals import venue
from tests.test_integration import data
import tests.test_form as form

class MealBudgetTests(unittest.TestCase):
    def preferences(self, strict=False):
        p=data()
        p["food"]["meal_budgets"]={"lunch":{"minimum":100,"maximum":200,"strict_maximum":strict}}
        return TripPreferences.model_validate(p)
    def candidate(self, low=100, high=180, currency="DKK"):
        v=venue("test","restaurant")
        v.price_range=VenuePriceRange(minimum=low,maximum=high,currency=currency)
        return v
    def options(self,v,strict=False):
        return group_meals(RestaurantResult(agent="restaurants",status="partial",recommendations=[v]),
                           preferences=self.preferences(strict))["lunch"]["options"]
    def test_invalid_ranges(self):
        for lo,hi in [(200,100),(-1,100),(0,0)]:
            with self.assertRaises(ValidationError):
                MealBudget(minimum=lo,maximum=hi)
    def test_fit_categories(self):
        for low,high,status in [(100,180,"in_range"),(40,80,"cheaper"),(80,180,"below_maximum"),(150,250,"overlap"),(150,None,"overlap")]:
            with self.subTest(status=status,low=low):
                self.assertEqual(self.options(self.candidate(low,high))[0]["budget_fit"],status)
        self.assertFalse(self.options(self.candidate(201,300)))
    def test_strict_and_currency(self):
        self.assertFalse(self.options(self.candidate(150,250),True))
        self.assertFalse(self.options(self.candidate(150,None),True))
        self.assertFalse(self.options(self.candidate(currency="EUR"),True))
        self.assertEqual(self.options(self.candidate(currency="EUR"))[0]["budget_fit"],"unknown")
        v=venue("missing","restaurant")
        self.assertFalse(self.options(v,True))
        self.assertEqual(self.options(v)[0]["budget_fit"],"unknown")
    def test_money_fraction_and_open_end(self):
        r=normalize_price_range({"startPrice":{"currencyCode":"DKK","units":"100","nanos":500000000}})
        self.assertEqual(r["minimum"],"100.5")
        self.assertIsNone(r["maximum"])
        self.assertIsNone(normalize_price_range({"startPrice":{"currencyCode":"DKK","units":"100"},"endPrice":{"currencyCode":"EUR","units":"200"}}))
        self.assertIn("places.priceRange",FIELDS)
    def test_party_food_limit(self):
        p=self.preferences()
        p.budget.food_limit=Decimal(100)
        result=RestaurantResult(agent="restaurants",status="partial",recommendations=[self.candidate()])
        self.assertFalse(group_meals(result,preferences=p)["lunch"]["options"])
    def test_form_saves_per_person_ranges_and_rejects_half_range(self):
        app=form.FormTests().filled()
        app.text_input(key="lunch_min").set_value("100")
        app.text_input(key="lunch_max").set_value("200")
        app.checkbox(key="lunch_strict").check()
        app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertFalse(app.error)
        saved=app.session_state["preferences"]
        self.assertEqual(saved["schema_version"],"1.2")
        self.assertEqual(saved["food"]["meal_budgets"]["lunch"]["maximum"],"200")
        self.assertTrue(saved["food"]["meal_budgets"]["lunch"]["strict_maximum"])
        app.text_input(key="lunch_max").set_value("").run()
        app.button[0].click().run()
        self.assertTrue(app.error)

