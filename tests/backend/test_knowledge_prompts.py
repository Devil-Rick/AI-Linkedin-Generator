"""Focused offline selection and message contract checks."""
from dataclasses import replace
import json
import unittest
from unittest.mock import patch

from backend.examples.day12_prompts import capture, CASES
from backend.services import knowledge, knowledge_context as ctx
from backend.services.prompt_service import PromptService, REFERENCE_RULES
from tests.backend.test_knowledge_context import hit


class KnowledgePrompts(unittest.TestCase):
    def test_ranked_fallback(self):
        for scores, expected in [([.51, .40, .39], [.51, .40]), ([.31584, .31], [.31584]),
                                 ([.30], [.30]), ([.29999], []), ([], [])]:
            rows = [hit(str(i), similarity=s, document_id=i) for i, s in enumerate(scores)]
            with patch.object(knowledge, "search_candidates", return_value=knowledge.SearchResult(rows)) as search:
                result = ctx.select_context(None, "PostgreSQL lock waits", enabled=True)
                search.assert_called_once()
                self.assertEqual([h["similarity"] for h in result.passages], expected)
        oversized = hit("x " * 600, similarity=.39)
        self.assertFalse(ctx.pack([oversized, hit("second", similarity=.35)], .40, .30).passages)
        self.assertFalse(ctx.pack([hit("weak", similarity=.31)], .40, .32).passages)

    def test_no_evidence(self):
        args = ("  I tried pgvector.\nStill unsure.  ", "Practical", "Peers", None)
        original = PromptService.build_prompts(*args)
        self.assertEqual(json.loads(original[0].user)["source"], args[0])
        for status in ("disabled", "empty", "no_relevant_context", "unavailable"):
            self.assertEqual(original, PromptService.build_prompts(*args, knowledge=ctx.Selection(status)))

    def test_changed_snapshot(self):
        selected = ctx.pack([hit("technical example")], .4)
        for bad in [replace(selected, evidence='{"source":"replaced"}'),
                    replace(selected, passages=(hit("x " * 600),)), replace(selected, passages=selected.passages * 4)]:
            with self.assertRaises(ValueError):
                PromptService.build_prompts("A brief", "Practical", "Peers", None, knowledge=bad)

    def test_captures(self):
        examples = capture()
        a = examples["A_learning"]["after"]
        self.assertNotEqual(a["gemini"], a["groq"])
        for name, record in examples.items():
            source, heading, text = CASES[name]
            if name in ("D_irrelevant", "G_no_hits"):
                self.assertEqual(record["status"], "no_relevant_context")
                self.assertEqual(record["before"], record["after"])
                continue
            for writer in ("gemini", "groq"):
                system, human = record["after"][writer]
                base, original = record["before"][writer]
                self.assertEqual([system["role"], human["role"]], ["system", "human"])
                self.assertEqual(system["content"], base["content"] + REFERENCE_RULES)
                data = json.loads(human["content"])
                self.assertEqual(data.pop("supporting_knowledge"),
                                 [dict(reference="K1", headings=[heading], page=1, text=text)])
                self.assertEqual(data, json.loads(original["content"]))
                self.assertEqual(data["source"], source)
                self.assertEqual(data["requirements"]["style"], "Practical")
                self.assertNotIn("narrative", data["writing_preferences"])
                self.assertNotIn("Private fixture title", human["content"])
