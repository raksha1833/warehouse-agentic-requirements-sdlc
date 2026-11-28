"""
Regression tests for the deterministic SDLC rules engine.
Run with: python -m unittest discover -s tests
No LLM call or knowledge base needed - this only exercises src/sdlc_rules.py,
which is the point: the ranking logic should be testable on its own.
"""
import unittest

from src.schemas import SDLCFactors
from src.sdlc_rules import score_sdlc_options


class TestSDLCRules(unittest.TestCase):
    def test_deterministic(self):
        factors = SDLCFactors("moderate", "moderate", "moderate", "moderate", False)
        self.assertEqual(score_sdlc_options(factors), score_sdlc_options(factors))

    def test_stable_requirements_favor_waterfall_over_spiral(self):
        factors = SDLCFactors("stable", "low", "low", "low", False)
        names = [o.name for o in score_sdlc_options(factors)]
        self.assertIn("Waterfall", names)
        self.assertNotIn("Spiral", names)

    def test_safety_critical_ranks_v_model_highest(self):
        factors = SDLCFactors("moderate", "high", "high", "low", True)
        options = score_sdlc_options(factors)
        self.assertEqual(options[0].name, "V-Model")

    def test_frequent_change_favors_agile_scrum(self):
        factors = SDLCFactors("volatile", "low", "low", "high", False)
        options = score_sdlc_options(factors)
        self.assertEqual(options[0].name, "Agile Scrum")


if __name__ == "__main__":
    unittest.main()
