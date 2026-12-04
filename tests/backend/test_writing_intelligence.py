import unittest

from pydantic import ValidationError

from backend.schemas.writing_intelligence import WritingIntelligenceProfile
from backend.services.nlp_service import analyze_text


class FoundationTests(unittest.TestCase):
    def test_technical_evidence_and_determinism(self):
        source = "  🚀 Docker Compose!\nDocker Compose with Python 3.13, Node.js, C++, C#, FastAPI, Redis, React and PostgreSQL."
        profile = analyze_text(source)
        self.assertEqual(profile.source, source)
        self.assertEqual(profile, analyze_text(source))
        self.assertEqual(profile.primary_topic.text, "Docker Compose")
        self.assertEqual(len(profile.keywords[0].occurrences), 2)
        self.assertEqual(len(profile.sentences), 2)
        self.assertEqual({e.evidence.text for e in profile.entities if e.kind == "technology"},
                         {"Docker Compose", "Python 3.13", "Node.js", "C++", "C#", "FastAPI", "Redis", "React", "PostgreSQL"})
        raw = profile.model_dump()
        raw["primary_topic"]["start"] += 1
        with self.assertRaises(ValidationError):
            WritingIntelligenceProfile.model_validate(raw)

    def test_nontechnical_and_negation(self):
        profile = analyze_text("We tried pottery. Pottery didn’t crack!")
        self.assertEqual(profile.primary_topic.text, "pottery")
        self.assertIn("didn’t", [t.text for t in profile.tokens])
        self.assertFalse(profile.entities)
        self.assertEqual(profile.keywords[0].rank_score, 8)

    def test_boundaries(self):
        for source in ["", "  ", "!", "Redis", "the and"]:
            self.assertIsNone(analyze_text(source).primary_topic)
        with self.assertRaises(TypeError):
            analyze_text(None)
        with self.assertRaises(ValueError):
            analyze_text("x" * 5001)
        profile = analyze_text("Dr. Lee tried api_client v2.1.\nNo change…")
        self.assertEqual(len(profile.sentences), 2)
        self.assertIn("api_client", [t.text for t in profile.tokens])
