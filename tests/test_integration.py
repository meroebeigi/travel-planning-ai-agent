import json
from pathlib import Path
import unittest
from unittest.mock import patch
from copy import deepcopy
from pydantic import ValidationError
from shared.validation import validate_preferences, budget_warnings
from agent.orchestrator import plan

def data():
    return json.loads((Path(__file__).resolve().parents[1] / "shared/sample_input.json").read_text())

def preferences():
    return validate_preferences(data())

class ContractTests(unittest.TestCase):
    def test_sample_and_roundtrip(self):
        p = preferences()
        self.assertEqual(validate_preferences(p.model_dump(mode="json")), p)
    def test_reject_invalid_requests(self):
        cases = [
            ("trip.departure_at", "2026-12-09T18:00:00+01:00"),
            ("budget.total", -1), ("travelers.children", 1),
            ("accommodation.max_price_per_night", None),
            ("flights.search_requested", True),
            ("trip.arrival_at", "2026-12-10T10:00:00+00:00"),
        ]
        for path, value in cases:
            with self.subTest(path=path):
                item = data()
                obj = item
                keys = path.split(".")
                for key in keys[:-1]:
                    obj = obj[key]
                obj[keys[-1]] = value
                with self.assertRaises((ValueError, ValidationError)):
                    validate_preferences(item)
    def test_unknown_field_rejected(self):
        item = data()
        item["flight"] = item.pop("flights")
        with self.assertRaises(ValidationError):
            validate_preferences(item)
    def test_train_without_flight(self):
        item = data()
        item["trip"]["arrival_mode"] = "train"
        item.pop("flights")
        self.assertEqual(validate_preferences(item).trip.arrival_mode, "train")
    def test_booked_hotel_and_unknown_cost(self):
        item = data()
        item["accommodation"].update(already_booked=True, name="Fictional Hotel", types=[], max_price_per_night=None)
        self.assertTrue(budget_warnings(validate_preferences(item)))
    def test_no_hotel_same_day(self):
        item = data()
        item["trip"]["departure_at"] = "2026-12-10T18:00:00+01:00"
        item["accommodation"] = {"needed": False}
        validate_preferences(item)
    def test_scaffolds_do_not_claim_complete_itinerary(self):
        with patch("modules.restaurants.provider.search_google", return_value=[]):
            result = plan(data())
        self.assertEqual(result["status"], "prototype_incomplete")
        self.assertEqual(len(result["modules"]), 3)

if __name__ == "__main__":
    unittest.main()
