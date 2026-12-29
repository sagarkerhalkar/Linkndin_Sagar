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

    def test_every_style_writes_a_labelled_post_and_only_fact_styles_search(self):
        writer.init(load_config())
        draft = {"subject": "s", "headline": "h", "text": "Everyday line.\n\nBody.\n\nQuestion?\n\n#DevOps #Git #SRE"}
        for i, (name, _, search) in enumerate(writer.SERIES_STYLES):
            calls = []

            def call(system, messages, tools=None, **k):
                calls.append((messages[-1]["content"], tools))
                return "<post_json>" + json.dumps(draft) + "</post_json>"
            with mock.patch.object(writer, "_call", call), mock.patch.object(writer, "polish", lambda t: t), \
                    mock.patch.object(writer, "viral_hook", lambda t: t):
                got = writer.write_series_post("DevOps from Zero", 3, 33, "Git hosting", "a", "b", "2026-12-29",
                                               style_index=i, visual=None)
            self.assertIn(name, calls[0][0])
            self.assertEqual(bool(calls[0][1]), search)
            self.assertTrue(got["text"].startswith("Everyday line."))
            self.assertEqual(got["text"].count("Day 3/33"), 1)


if __name__ == "__main__":
    unittest.main()
