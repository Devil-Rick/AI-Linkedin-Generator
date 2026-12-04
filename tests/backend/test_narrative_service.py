import unittest
from backend.services.nlp_service import analyze_text

CASES = [
    "I was frustrated by Docker networking, but I was relieved when the containers finally connected.",
    "After implementing concurrent LLM requests, I finally understood why asynchronous execution matters.",
    "FastAPI supports asynchronous endpoints using async def.",
    "I tried configuring Redis, but the connection kept failing.",
    "I think developers should understand container networking before deploying distributed services.",
    "I completed my first FastAPI project today. I'm proud of what I built.",
    "Docker.",
    "I tried pottery for the first time. The first attempt cracked, but the second one survived.",
    "I can't believe this happened.",
    "finally got redis working lol took me ages but now it works",
]


class NarrativeTests(unittest.TestCase):
    def test_cases(self):
        directions = ["experience","learning","educational_explanation","unresolved_problem","opinion",
                      "achievement","general","experience","general","experience"]
        for source, expected in zip(CASES, directions):
            p = analyze_text(source)
            self.assertEqual(p.narrative_plan.primary.strategy, expected)
            self.assertEqual(p, analyze_text(source))
        self.assertIsNone(analyze_text(CASES[3]).narrative_plan.alternative)
        self.assertEqual(analyze_text(CASES[1]).narrative_plan.alternative.strategy, "technical_insight")
        self.assertEqual(analyze_text(CASES[6]).style_signals, [])

    def test_metrics(self):
        p = analyze_text("I'm here!\n\nYou and they are here?")
        f = p.linguistic_features
        self.assertEqual(f.sentence_lengths, [2,5])
        self.assertEqual((f.average_sentence_length,f.sentence_length_sd), (3.5,1.5))
        self.assertEqual((f.first_person,f.second_person,f.third_person,f.contractions), (1,1,1,1))
        self.assertEqual((f.paragraphs,f.questions,f.exclamations,f.lexical_diversity), (2,1,1,6/7))
        self.assertIsNone(analyze_text("").linguistic_features.lexical_diversity)

    def test_conflicting_intents_and_emotions(self):
        p = analyze_text("FastAPI supports endpoints using async def. I think developers should learn it.")
        self.assertEqual(p.narrative_plan.primary.strategy,"opinion")
        self.assertEqual(p.narrative_plan.alternative.strategy,"educational_explanation")
        self.assertEqual(analyze_text("I couldn't wait to try this.").narrative_plan.emotion_guidance,"suggest_tone_only")
        self.assertEqual(analyze_text(CASES[0]).narrative_plan.emotion_guidance,"preserve_explicit_in_order")
