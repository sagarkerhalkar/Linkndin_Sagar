"""Hashtags are chosen for each post, and a failed lookup never loses the post."""
import json
import unittest
from unittest import mock

from agent import writer

POST = "A hook.\n\nA body about #Git.\n\n📘 DevOps from Zero · Day 6/33\n\n#DevOps #Kubernetes"


class HashtagTest(unittest.TestCase):
    def pick(self, wide, specific):
        with mock.patch.object(writer, "_call", return_value=json.dumps({"wide": wide, "specific": specific})):
            return writer.choose_hashtags(POST, ["#Linux"])

    def test_new_tags_replace_the_old_line_only(self):
        out = self.pick(["#CyberSecurity", "#Technology"], ["Xbox Live", "#Git", "#Outage"])
        self.assertEqual(out, POST.replace("#DevOps #Kubernetes", "#CyberSecurity #XboxLive #Outage"))

    def test_too_few_or_an_error_keeps_the_post(self):
        self.assertEqual(self.pick(["#Technology"], ["#Git"]), POST)
        with mock.patch.object(writer, "_call", side_effect=RuntimeError("x")):
            self.assertEqual(writer.choose_hashtags(POST), POST)


if __name__ == "__main__":
    unittest.main()
