import json
import unittest
from pathlib import Path
from preferences_form import build_app, build_preferences, save_preferences
from shared.models import TripPreferences

class SharedPreferencesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.form = build_app()
        cls.defaults = cls.form.preference_defaults

    def test_form_output_matches_shared_schema(self):
        result = build_preferences(dict(self.defaults))
        self.assertEqual(result["schema_version"], "1.2")
        self.assertEqual(result["destination"]["city"], "Aarhus")
        TripPreferences.model_validate(result)

    def test_invalid_input_clears_saved_output(self):
        for changes in ({"city": ""}, {"departure_date": "2026-12-09"}, {"lunch_max": ""}, {"children": 1, "ages": ""}):
            with self.subTest(changes=changes):
                values = dict(self.defaults, **changes)
                saved, payload, message, *_ = save_preferences(values)
                self.assertFalse(saved)
                self.assertFalse(payload)
                self.assertIn("Please check", message)

    def test_sample_and_generated_schema_match(self):
        root = Path(__file__).resolve().parents[1]
        sample = json.loads((root/"shared/sample_preferences.json").read_text(encoding="utf-8"))
        TripPreferences.model_validate(sample)
        schema = json.loads((root/"shared/preferences.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(schema, TripPreferences.model_json_schema())

    def test_booked_hotel_and_worldwide_timezone(self):
        values = dict(self.defaults, city="Tokyo", country="Japan", zone="Asia/Tokyo", hotel_booked=True, hotel_name="Booked hotel", hotel_types=[], nightly="")
        saved = build_preferences(values)
        self.assertTrue(saved["trip"]["arrival_at"].endswith("+09:00"))
        self.assertIsNone(saved["accommodation"]["max_price_per_night"])

    def test_full_and_standalone_apps_share_form_defaults(self):
        from ui.restaurant_results import build_app as build_full_app
        self.assertEqual(build_full_app().preference_defaults, self.defaults)
