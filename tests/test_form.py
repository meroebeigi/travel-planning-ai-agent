from datetime import date, time
from pathlib import Path
APP = str(Path(__file__).resolve().parents[1] / 'app.py')
import unittest
from streamlit.testing.v1 import AppTest
from shared.validation import validate_preferences
from shared.form_utils import local_timestamp

class FormTests(unittest.TestCase):
    def filled(self):
        app = AppTest.from_file(APP, default_timeout=15).run()
        app.date_input(key="arrival_date").set_value(date(2026,12,10))
        app.date_input(key="departure_date").set_value(date(2026,12,13))
        app.time_input(key="arrival_time").set_value(time(10))
        app.time_input(key="departure_time").set_value(time(18))
        app.text_input(key="arrival_location").set_value("Copenhagen Central Station")
        app.text_input(key="departure_location").set_value("Copenhagen Central Station")
        app.text_input(key="total").set_value("6000")
        app.run()
        app.date_input(key="checkin").set_value(date(2026,12,10))
        app.date_input(key="checkout").set_value(date(2026,12,13))
        app.text_input(key="nightly").set_value("800")
        return app
    def test_save_shared_dictionary(self):
        app = self.filled()
        app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertFalse(app.error, [e.value for e in app.error])
        saved = app.session_state["preferences"]
        validate_preferences(saved)
        self.assertEqual(saved["trip"]["arrival_mode"], "train")
        self.assertTrue(app.success)
        app.text_input(key="city").set_value("Aarhus").run()
        self.assertNotIn("preferences", app.session_state)
    def test_missing_fields_block_save(self):
        app = AppTest.from_file(APP).run()
        app.button[0].click().run()
        self.assertTrue(app.error)
        self.assertNotIn("preferences", app.session_state)
    def test_booked_hotel_and_nonflight_clears_flights(self):
        app = self.filled()
        app.selectbox(key="mode").select("flight").run()
        app.selectbox(key="flight_booked").select("Yes").run()
        app.text_input(key="flight_cost").set_value("1000")
        app.checkbox(key="hotel_booked").check().run()
        app.text_input(key="hotel_name").set_value("Fictional Hotel")
        app.selectbox(key="mode").select("train").run()
        app.button[0].click().run()
        self.assertFalse(app.error, [e.value for e in app.error])
        saved = app.session_state["preferences"]
        self.assertIsNone(saved["flights"]["booked_total_cost"])
        self.assertIsNone(saved["accommodation"]["max_price_per_night"])
        self.assertEqual(saved["accommodation"]["name"], "Fictional Hotel")
    def test_dst_times(self):
        for day in [date(2026,3,29), date(2026,10,25)]:
            with self.assertRaises(ValueError):
                local_timestamp(day,time(2,30),"Europe/Copenhagen","Arrival")
