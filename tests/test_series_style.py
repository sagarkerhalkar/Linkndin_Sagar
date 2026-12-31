"""Series days open with the hook, carry 'Day N' above the hashtags, and never ask for a command list.
Run: python -m unittest discover tests"""
import json
import unittest
from unittest import mock

from agent import content, main, writer
from agent.common import load_config

LABEL = "DevOps from Zero · Day 3/33"


class SeriesStyleTest(unittest.TestCase):
    def test_label_goes_above_hashtags_once(self):
        for text in ("Hook.\n\nBody.\n\n#DevOps #Git", f"DevOps · Day 3/33\nHook.\n\nBody.\n\n#DevOps #Git",
                     f"Hook.\n\nBody.\n\n📘 {LABEL}\n\n#DevOps #Git"):
            self.assertEqual(writer.place_series_label(text, LABEL), f"Hook.\n\nBody.\n\n📘 {LABEL}\n\n#DevOps #Git")
        self.assertEqual(writer.place_series_label("Hook.", LABEL), f"Hook.\n\n📘 {LABEL}")

    def test_label_is_not_treated_as_a_repeated_phrase(self):
        texts = [f"word{i} alone{i}\n\n📘 DevOps from Zero · Day {i}/33\n\n#Git" for i in range(1, 6)]
        self.assertEqual(content.repeated_phrases(texts), content.ALWAYS_BANNED)

    def test_every_style_starts_from_a_real_story_and_searches(self):
        writer.init(load_config())
        draft = {"subject": "s", "headline": "h", "text": "Everyday line.\n\nBody.\n\nQuestion?\n\n#DevOps #Git #SRE"}
        for i, (name, _, _) in enumerate(writer.SERIES_STYLES):
            calls = []

            def call(system, messages, tools=None, **k):
                calls.append((messages[-1]["content"], tools))
                return "<post_json>" + json.dumps(draft) + "</post_json>"
            with mock.patch.object(writer, "_call", call), mock.patch.object(writer, "polish", lambda t: t), \
                    mock.patch.object(writer, "viral_hook", lambda t: t):
                got = writer.write_series_post("DevOps from Zero", 3, 33, "Git hosting", "a", "b", "2026-12-29",
                                               style_index=i, visual=None, stories=["A world story"])
            self.assertIn(name, calls[0][0])
            self.assertTrue(calls[0][1])
            self.assertIn("START FROM A REAL STORY", calls[0][0])
            self.assertIn("A world story", calls[0][0])
            self.assertTrue(got["text"].startswith("Everyday line."))
            self.assertEqual(got["text"].count("Day 3/33"), 1)

    def test_weak_post_is_written_again_and_the_better_one_kept(self):
        cfg = load_config()
        writer.init(cfg)
        for scores, want in (([9], "v1"), ([5, 8], "v2"), ([6, 4], "v1")):
            made, left = [], list(scores)

            def write(*a, **k):
                made.append(k)
                return {"text": f"v{len(made)}"}
            state = {"drafts": [], "trends": {"date": "2999-01-01", "items": [
                {"area": "cloud", "story": "Big story", "date": "2026-12-29", "source": "https://x.y"}]}}
            with mock.patch.object(writer, "write_series_post", write), mock.patch.object(main, "fresh_content", lambda *a, **k: None), \
                    mock.patch.object(writer, "winning_check", lambda t: {"score": left.pop(0), "fix": "Stronger story"}):
                got = main.write_episode(cfg, state, 15)
            self.assertEqual(got["text"], want + "\n\n#NextToppers")
            self.assertIn("Big story", made[0]["stories"][0])
            self.assertEqual(len(made), len(scores))

    def test_new_year_edition_always_carries_the_wish(self):
        cfg = load_config()
        writer.init(cfg)
        self.assertIsNone(main.series_occasion("2027-01-02"))
        self.assertEqual(main.series_occasion("2028-01-01")["wish"], "Happy New Year")
        for opening, times in (("Six minutes was enough.", 1), ("Happy New Year! Six minutes was enough.", 1)):
            draft = {"subject": "s", "headline": "h", "text": opening + "\n\nBody.\n\n#DevOps #Git #SRE",
                     "visual": {"type": "quiz", "label": "x"}}
            seen = []

            def call(system, messages, tools=None, **k):
                seen.append(messages[-1]["content"])
                return "<post_json>" + json.dumps(draft) + "</post_json>"
            with mock.patch.object(writer, "_call", call), mock.patch.object(writer, "polish", lambda t: t), \
                    mock.patch.object(writer, "viral_hook", lambda t: t), \
                    mock.patch.object(writer, "drop_invented_life", lambda d, **k: d), \
                    mock.patch.object(writer, "winning_check", lambda t: {"score": 9, "fix": ""}):
                got = main.write_episode(cfg, {"drafts": []}, 15, day="2027-01-01")
            self.assertIn("New Year edition", seen[0])
            self.assertEqual(got["text"].count("Happy New Year"), times)
            self.assertTrue(got["text"].startswith("Happy New Year"))
            self.assertEqual(got["visual"]["label"], "Happy New Year 2027 · Day 6/33")


if __name__ == "__main__":
    unittest.main()
