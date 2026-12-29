"""News, leadership and Next Toppers posts must invite many people to reply, and never ask for made-up stories.
Run: python -m unittest discover tests"""
import json
import unittest
from unittest import mock

from agent import content, writer
from agent.common import load_config

DRAFT = {"subject": "Quiet people", "headline": "h", "subline": "s", "text": "Line one.\n\nLine two?\n\n#DevOps #SRE #Linux"}


class ReachTest(unittest.TestCase):
    def setUp(self):
        self.cfg = load_config()
        writer.init(self.cfg)
        self.prompts = []

    def write(self, **kw):
        def call(system, messages, **k):
            self.prompts.append(messages[-1]["content"])
            return "<post_json>" + json.dumps(DRAFT) + "</post_json>"
        topic = next(t for t in self.cfg["topics"] if t["key"] == "nexttoppers")
        with mock.patch.object(writer, "_call", call), mock.patch.object(writer, "polish", lambda t: t), \
                mock.patch.object(writer, "viral_hook", lambda t: t):
            writer.write_post(topic, [], [], "2026-12-29", **kw)
        return self.prompts[0]

    def test_new_post_and_rewrite_both_get_the_reach_rules(self):
        self.assertIn(writer.REACH, self.write())
        self.prompts.clear()
        self.assertIn(writer.REACH, self.write(previous="old text", change_request="shorter"))

    def test_posts_always_invite_a_reply_and_series_keeps_all_closings(self):
        with mock.patch.object(content, "_hist", lambda: []):
            seen = {content.pick_blueprint("post")["closing"][0] for _ in range(300)}
            series = {content.pick_blueprint("series")["closing"][0] for _ in range(600)}
            quiz = content.pick_blueprint("post", lock={"closing": "score"})["closing"][0]
        self.assertEqual(seen, content.INVITING)
        self.assertIn("try_it", series)
        self.assertEqual(quiz, "score")

    def test_no_prompt_asks_for_an_unsourced_personal_moment(self):
        self.assertNotIn("use a specific moment from his own work", self.write())
        story = next(f for f in writer.FORMATS if f["name"] == "personal story")
        self.assertIn("Never make up", story["how"])


if __name__ == "__main__":
    unittest.main()
