"""The opening rewrite may only touch the first paragraph; it once removed a post's main point.
Run: python -m unittest discover tests"""
import json
import unittest
from unittest import mock

from agent import writer


class HookTest(unittest.TestCase):
    def rewrite(self, text):
        out = json.dumps({"hooks": ["a"] * 5, "best": 0, "opening": "New line one.\nNew line two."})
        with mock.patch.object(writer, "_call", lambda *a, **k: out), mock.patch.dict(writer.CONTENT, bp=None):
            return writer.viral_hook(text)

    def test_second_paragraph_survives_in_a_short_post(self):
        got = self.rewrite("Old opening.\n\nWhoever fixed it at 3 AM gets the morning off.\n\nHow do you do it?\n\n#OnCall")
        self.assertEqual(got, "New line one.\nNew line two.\n\nWhoever fixed it at 3 AM gets the morning off."
                              "\n\nHow do you do it?\n\n#OnCall")

    def test_series_label_and_second_paragraph_survive(self):
        for gap in ("\n", "\n\n"):
            got = self.rewrite("DevOps · Day 3/33" + gap + "Old opening.\n\nThe point.\n\n#Git")
            self.assertTrue(got.startswith("DevOps · Day 3/33\nNew line one."), got)
            self.assertIn("The point.", got)
            self.assertNotIn("Old opening.", got)

    def test_opening_is_written_for_everyone_and_sees_what_follows(self):
        seen = []
        with mock.patch.object(writer, "_call", lambda s, m, **k: seen.append(m[0]["content"]) or "{}"):
            writer.viral_hook("Old opening.\n\nThe next paragraph.\n\n#Git")
        self.assertIn("will be:\n\nThe next paragraph.", seen[0])
        self.assertIn("NO tool name", seen[0])

    def test_topic_tags_only_fill_a_gap(self):
        self.assertNotIn("#Kubernetes", writer.ensure_hashtags("Hi\n\n#DevOps #Jira #Slack", "devops_tools"))
        self.assertEqual(writer.ensure_hashtags("Hi\n\n#Jira", "devops_tools").count("#"), 4)  # 3 + the company tag


if __name__ == "__main__":
    unittest.main()
