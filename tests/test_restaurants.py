import unittest
from modules.restaurants import recommend
from tests.test_integration import preferences

class ModuleTests(unittest.TestCase):
    def test_scaffold_reports_missing_provider(self):
        result = recommend(preferences())
        self.assertEqual(result.agent, "restaurants")
        self.assertEqual(result.status, "partial")
        self.assertFalse(result.recommendations)
