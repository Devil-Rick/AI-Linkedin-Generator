import unittest
from unittest.mock import patch

from tests.benchmarks.day03_prepare import BASELINE, CASES, prepare


class HistoricalBenchmarkTests(unittest.TestCase):
    def test_original_arms_do_not_follow_production(self):
        with patch("backend.services.prompt_service.PromptService.build_prompts", side_effect=AssertionError("changed production")):
            for _, source, _, _ in CASES:
                a, b, c = prepare(source)
                self.assertEqual(a.user, BASELINE.format(learning_text=source, style="Practical", audience="Professional peers"))
                self.assertEqual(b.system, c.system)
                self.assertNotIn("editorial angle", c.system)
                self.assertNotIn('"evidence":', c.user)
