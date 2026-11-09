import json
from datetime import datetime
from pathlib import Path
import unittest
from unittest.mock import patch
from modules.restaurants import recommend

def search_restaurants(_):
    return json.loads((Path(__file__).parent / 'fixtures/restaurants.json').read_text())

def data():
    return json.loads((Path(__file__).resolve().parents[1]/"shared/sample_input.json").read_text())

class RestaurantTests(unittest.TestCase):
    def setUp(self):
        mock = patch('modules.restaurants.recommendations.search_restaurants', side_effect=search_restaurants)
        mock.start()
        self.addCleanup(mock.stop)
    def test_vegetarian_and_party_budget(self):
        result = recommend(data())
        self.assertEqual([r.id for r in result.recommendations], ["demo-budget","demo-unknown"])
        self.assertEqual(result.recommendations[0].estimated_meal_price, 130)
        self.assertEqual(result.status,"partial")
    def test_tight_budget(self):
        p = data()
        p["food"]["preferred_meal_budget"] = 10
        result = recommend(p)
        self.assertEqual([r.id for r in result.recommendations],["demo-unknown"])
        self.assertTrue(result.recommendations[0].confirmation_required)
    def test_no_results(self):
        p = data()
        p["destination"]["city"] = "Aarhus"
        self.assertFalse(recommend(p).recommendations)
    def test_known_closed(self):
        rows = search_restaurants(data())
        result = recommend(data(),candidates=[rows[0]],meal_at=datetime.fromisoformat("2026-12-13T12:00:00+01:00"))
        self.assertFalse(result.recommendations)
    def test_open_and_cuisine_ranking(self):
        p = data()
        p["food"]["preferred_meal_budget"] = 500
        p["food"]["cuisines"] = ["Nordic"]
        result = recommend(p,meal_at=datetime.fromisoformat("2026-12-10T12:00:00+01:00"))
        self.assertEqual(result.recommendations[0].id,"demo-green")
    def test_allergen_conflict_and_uncertainty(self):
        p = data()
        p["food"]["preferred_meal_budget"] = 500
        p["food"]["allergies"] = ["nuts"]
        result = recommend(p)
        self.assertNotIn("demo-green",[r.id for r in result.recommendations])
        self.assertTrue(all(r.allergy_status=="requires_confirmation" for r in result.recommendations))
    def test_missing_dietary_option_excluded(self):
        p = data()
        p["food"]["dietary_restrictions"] = ["halal"]
        self.assertFalse(recommend(p).recommendations)
    def test_radius_requires_known_coordinates(self):
        result = recommend(data(),origin=(55.68,12.57),max_distance_km=0.1)
        self.assertEqual([r.id for r in result.recommendations],["demo-budget"])
    def test_outside_trip_and_naive_time(self):
        self.assertFalse(recommend(data(),meal_at=datetime.fromisoformat("2026-12-09T12:00:00+01:00")).recommendations)
        with self.assertRaises(ValueError):
            recommend(data(),meal_at=datetime(2026,12,10,12))
    def test_whole_trip_ceiling_and_serialization(self):
        p=data()
        p["budget"]["food_limit"]=100
        result=recommend(p)
        self.assertEqual([r.id for r in result.recommendations],["demo-unknown"])
        self.assertIn("dietary_options", result.model_dump(mode="json")["recommendations"][0])
    def test_currency_mismatch_unknown(self):
        rows=search_restaurants(data())[:1]
        rows[0]["currency"]="EUR"
        result=recommend(data(),candidates=rows)
        self.assertIsNone(result.recommendations[0].estimated_meal_price)
        self.assertIn("Currency conversion",result.recommendations[0].confirmation_required[0])
