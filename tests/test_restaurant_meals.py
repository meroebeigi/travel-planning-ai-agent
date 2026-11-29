import unittest
from modules.restaurants import RestaurantCandidate, RestaurantResult
from modules.restaurants.main_restaurant import group_meals

def venue(id, kind, services=None):
    return RestaurantCandidate(id=id, name=id, currency="DKK", explanation="Unknown price",
        cuisine=[], dietary_options=[], dietary_status="unverified", allergy_status="none_reported",
        data_status="live_openstreetmap", reason="Unknown price", score=1,
        venue_type=kind, meal_services=services or {})

class MealTests(unittest.TestCase):
    def test_category_matching_and_explicit_denial(self):
        r=RestaurantResult(agent="restaurants", status="partial", recommendations=[
            venue("cafe", "cafe"), venue("restaurant", "restaurant", {"breakfast":"yes", "dinner":"no"}),
            venue("bakery", "bakery"), venue("ice", "ice_cream")])
        groups=group_meals(r)
        self.assertEqual(groups["breakfast"]["options"][0]["restaurant"]["id"], "restaurant")
        self.assertFalse(groups["dinner"]["options"])
        self.assertIn("ice", [i["restaurant"]["id"] for i in groups["snacks"]["options"]])
        self.assertEqual(groups["breakfast"]["options"][1]["meal_suitability"], "requires_confirmation")
    def test_no_results_and_optional_snacks(self):
        groups=group_meals(RestaurantResult(agent="restaurants",status="error"),include_snacks=False)
        self.assertEqual(set(groups), {"breakfast","lunch","dinner"})
        self.assertTrue(all(not g["options"] for g in groups.values()))
    def test_import_interface_preserved(self):
        from modules import restaurants
        self.assertTrue(callable(restaurants.recommend))
