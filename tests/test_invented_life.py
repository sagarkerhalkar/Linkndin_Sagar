"""Nothing made up about his life goes out under his name, and a quiz never renders without its questions.
Run: python -m unittest discover tests"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from agent import visuals, writer


class InventedLifeTest(unittest.TestCase):
    def fix(self, data, fixes, **k):
        with mock.patch.object(writer, "_call", lambda *a, **kw: json.dumps({"fixes": fixes})):
            return writer.drop_invented_life(data, **k)

    def test_replaces_in_text_and_image(self):
        d = self.fix({"text": "Three cooks. On teams I've watched, they didn't. " + "x" * 60,
                      "visual": {"type": "cover", "subtitle": "9 to 10 AM: I only read"}},
                     [{"quote": "On teams I've watched, they didn't.", "replacement": "Sometimes they don't."},
                      {"quote": "9 to 10 AM: I only read", "replacement": "Read before you reply"}])
        self.assertIn("Sometimes they don't.", d["text"])
        self.assertEqual(d["visual"], {"type": "cover", "subtitle": "Read before you reply"})

    def test_keeps_the_post_if_the_check_fails_or_guts_it(self):
        t = "A whole post that is long enough to matter."
        self.assertEqual(self.fix({"text": t}, [{"quote": t, "replacement": ""}])["text"], t)
        with mock.patch.object(writer, "_call", side_effect=ValueError):
            self.assertEqual(writer.drop_invented_life({"text": t})["text"], t)

    def test_facts_are_checked_against_the_sources(self):
        seen = {}

        def call(system, messages, tools=None, **k):
            seen.update(p=messages[0]["content"], tools=tools)
            return json.dumps({"fixes": [{"quote": "a network change", "replacement": "an earlier fix of its own"}]})
        with mock.patch.object(writer, "_call", call):
            d = writer.drop_invented_life({"text": "Microsoft traced the outage to a network change, not an attack.",
                                           "sources": ["https://example.com/report"]})
        self.assertIn("https://example.com/report", seen["p"])
        self.assertTrue(seen["tools"])
        self.assertIn("an earlier fix of its own", d["text"])

    def test_quiz_with_short_key_shows_its_questions(self):
        seen = []
        with mock.patch.object(visuals, "quiz_gif", lambda out, v, *a: seen.append(v)):
            visuals.render_visual("x.jpg", {"type": "quiz_gif", "title": "t", "questions": [
                {"q": "One?", "options": ["a", "b"]}, {"q": "Two?", "options": ["a", "b"]}]}, "n", "r", None)
            with self.assertRaises(ValueError):
                visuals.render_visual("x.jpg", {"type": "quiz_gif", "title": "t", "questions": []}, "n", "r", None)
        self.assertEqual([q["question"] for q in seen[0]["questions"]], ["One?", "Two?"])


if __name__ == "__main__":
    unittest.main()
