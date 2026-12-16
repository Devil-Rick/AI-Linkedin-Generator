import unittest

from backend.services.nlp_service import analyze_text


CASES = [
    "I am genuinely excited about what I learned today.",
    "I was frustrated by Docker networking, but I was relieved when the containers finally connected.",
    "I couldn't wait to try the new approach in another project.",
    "FastAPI supports asynchronous endpoints using async def.",
    "I wasn't excited about the initial implementation.",
    "My teammate was excited about the release.",
    "I tried to configure Redis, but the connection kept failing.",
    "After implementing concurrent LLM requests, I finally understood why asynchronous execution matters.",
    "Docker.",
    "I think developers should understand container networking before deploying distributed services.",
    "I can't believe this happened.",
    "I tried pottery for the first time. The first attempt cracked, but the second one survived.",
]


class ContextTests(unittest.TestCase):
    def test_cases(self):
        expected = [["excitement"], ["frustration","relief"], ["excitement"]] + [[]]*9
        for source, labels in zip(CASES, expected):
            with self.subTest(source=source):
                p = analyze_text(source)
                self.assertEqual(p, analyze_text(source))
                self.assertEqual([e.label for e in p.emotions if e.author_emotion() or
                                  (e.basis == "inferred" and e.actor is None)], labels)
                for s in p.emotions + p.intents + p.experiences:
                    self.assertEqual(source[s.evidence.start:s.evidence.end], s.evidence.text)
        self.assertEqual(analyze_text(CASES[2]).emotions[0].basis, "inferred")
        self.assertEqual(analyze_text(CASES[9]).intents[0].label, "professional_opinion")
        p = analyze_text(CASES[-1])
        self.assertEqual(sum(s.label == "outcome" for s in p.experiences), 2)

    def test_scope(self):
        for source in ["I never felt proud.", "I was not excited.", "If I was excited, you would know.",
                       "My colleague said “I was proud.”", "I expected to be disappointed, but it worked.",
                       "My colleague was excited, but I wasn't."]:
            self.assertFalse([e for e in analyze_text(source).emotions if e.author_emotion()])
        p = analyze_text("🚀 I was confused initially. The documentation was frustrating. After running the example, it finally made sense. I was excited to experiment further.")
        self.assertEqual([s.label for s in p.emotions], ["confusion","frustration","excitement"])
        self.assertIn("discovery", [s.label for s in p.experiences])
