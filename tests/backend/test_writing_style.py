import unittest
from unittest.mock import patch

from backend.examples.day10_style import DIRECT, GROUPS, STORIES
from backend.services.nlp_service import style_surface, surface
from backend.services.writing_style import analyze_samples


class WritingStyleTests(unittest.TestCase):
    def test_bounds_before_analysis(self):
        with patch("backend.services.writing_style.style_surface") as analyze:
            for invalid in ([""] * 6, ["x" * 5001], ["a" * 4000] * 4, [None], "private"):
                with self.assertRaises(ValueError):
                    analyze_samples(invalid)
            analyze.assert_not_called()
        result = analyze_samples(["a" * 5000] * 3 + ["", ""])
        self.assertEqual(len(result["samples"]), 5)

    def test_no_evidence(self):
        self.assertEqual(analyze_samples([])["status"], "insufficient_evidence")
        result = analyze_samples([" ", "？!", "Hello.", "word " * 60 + "\n!\n?"])
        self.assertEqual([r["status"] for r in result["samples"]],
                         ["empty", "no_words", "too_short", "too_short"])
        self.assertEqual(result["samples"][2]["metrics"]["word_count"], 1)
        self.assertEqual(result["aggregate"], {})

    def test_duplicate_is_not_a_vote(self):
        with patch("backend.services.writing_style.style_surface", wraps=style_surface) as extract:
            result = analyze_samples([STORIES[0], STORIES[0].replace("\n", "\r\n") + " "])
        self.assertEqual(extract.call_count, 1)
        self.assertEqual(result["samples"][1]["duplicate_of"], 1)
        self.assertEqual(result["suggestions"], [])
        self.assertEqual(result["status"], "insufficient_evidence")

    def test_conservative_identity(self):
        rows = analyze_samples(["Café?", "Cafe\u0301?", "café?", "Café!", "Café\n\n?"])["samples"]
        self.assertEqual([r["sample"] for r in rows if r["status"] == "duplicate"], [2])

    def test_evidence_and_features(self):
        text = "🛠 We can ship! We CAN wait.\r\n\r\n- I’m using C# and Docker Compose.\n* Why #Python？"
        m = analyze_samples([text])["samples"][0]["metrics"]
        self.assertEqual(m["first_person"], 3)
        self.assertEqual(m["contractions"], 1)
        self.assertEqual((m["questions"], m["exclamations"]), (1, 1))
        self.assertEqual((m["hashtags"], m["list_lines"]), (1, 2))
        self.assertEqual(m["paragraphs"], 2)
        self.assertEqual(sum(m["paragraph_words"]), m["word_count"])
        self.assertEqual(m["paragraph_word_sd"], abs(m["paragraph_words"][0] - m["paragraph_words"][1]) / 2)
        self.assertTrue(m["closing_question"])
        hits = m["repeated_openings"][0]
        self.assertEqual([h["text"] for h in hits], ["We can", "We CAN"])
        for hit in hits + m["technical_terms"]:
            self.assertEqual(text[hit["start"]:hit["end"]], hit["text"])

    def test_shared_surface_preserves_number_behavior(self):
        self.assertEqual(len(surface("Python 3.13")[2]), 2)
        self.assertEqual([e.kind for e in style_surface("Python 3.13")[2]], ["technology"])

    def test_groups(self):
        self.assertFalse(analyze_samples(DIRECT)["suggestions"])
        result = analyze_samples(STORIES)
        self.assertEqual(result["eligible_count"], 2)
        self.assertEqual(result["aggregate"]["numeric"]["first_person_per_100"]["median"], 12)
        self.assertEqual([s["field"] for s in result["suggestions"]], ["first_person", "ending"])
        mixed = analyze_samples(GROUPS["C"])
        self.assertEqual(mixed["suggestions"], [])
        self.assertEqual(mixed["aggregate"]["patterns"]["closing_question"],
                         {"samples": [2], "eligible": 2, "support": 1, "mixed": True})

    def test_long_sample_and_support_cutoff(self):
        long = " ".join([DIRECT[0]] * 10)
        result = analyze_samples([*STORIES, long])
        self.assertEqual(result["aggregate"]["numeric"]["word_count"],
                         {"min": 50, "median": 50, "max": 530, "spread": 480, "count": 3})
        self.assertEqual(result["suggestions"], [])
        result = analyze_samples([*STORIES, long, "Yesterday " + STORIES[0]])
        self.assertEqual(result["suggestions"][0]["samples"], [1, 2, 4])
        self.assertNotIn("lexical_diversity", result["aggregate"]["numeric"])
