"""Timezone conversion checks shared by both Gradio form entry points."""
from datetime import date, time
import unittest
from shared.form_utils import local_timestamp

class TimestampTests(unittest.TestCase):
    def test_dst_gap_and_ambiguous_time_are_rejected(self):
        for day in [date(2026,3,29), date(2026,10,25)]:
            with self.subTest(day=day), self.assertRaises(ValueError):
                local_timestamp(day,time(2,30),"Europe/Copenhagen","Arrival")

    def test_valid_local_time_uses_destination_offset(self):
        self.assertEqual(local_timestamp(date(2026,12,10),time(10),"Asia/Tokyo","Arrival"), "2026-12-10T10:00:00+09:00")
