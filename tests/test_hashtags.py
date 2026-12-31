"""Hashtags are chosen for each post, and a failed lookup never loses the post."""
import json
import unittest
from unittest import mock

from agent import main, writer

POST = "A hook.\n\nA body about #Git.\n\n📘 DevOps from Zero · Day 6/33\n\n#DevOps #Kubernetes"


class HashtagTest(unittest.TestCase):
    def pick(self, wide, specific):
        with mock.patch.object(writer, "_call", return_value=json.dumps({"wide": wide, "specific": specific})):
            return writer.choose_hashtags(POST, ["#Linux"])

    def test_new_tags_replace_the_old_line_only(self):
        out = self.pick(["#CyberSecurity", "#Technology"], ["Xbox Live", "#Git", "#Outage"])
        self.assertEqual(out, POST.replace("#DevOps #Kubernetes", "#CyberSecurity #XboxLive #NextToppers"))

    def test_too_few_or_an_error_keeps_the_post(self):
        self.assertEqual(self.pick(["#Technology"], ["#Git"]), POST + " #NextToppers")
        with mock.patch.object(writer, "_call", side_effect=RuntimeError("x")):
            self.assertEqual(writer.choose_hashtags(POST), POST + " #NextToppers")

    def test_company_tag_once_in_its_own_spelling_and_five_at_most(self):
        tag = writer.with_company_tag
        self.assertEqual(tag("Hi.\n\n#A1 #B #C #D #E"), "Hi.\n\n#A1 #B #C #D #NextToppers")
        self.assertEqual(tag("Hi.\n\n#nexttoppers #DevOps"), "Hi.\n\n#DevOps #NextToppers")
        self.assertEqual(tag("Hi."), "Hi.\n\n#NextToppers")
        self.assertEqual(tag("Proud of #NextTopper today.\n\n#EdTech"), "Proud of #NextToppers today.\n\n#EdTech")
        self.assertEqual(tag(tag(POST)), tag(POST))

    def test_a_post_approved_before_the_rule_gets_it_when_it_goes_out(self):
        d = {"id": 1, "status": "approved", "text": POST, "subject": "s", "scheduled_date": "2020-01-01", "scheduled_time": "09:00"}
        with mock.patch.object(main.linkedin, "create_post", return_value="urn") as post, \
                mock.patch.object(main, "save_state"), mock.patch.object(main, "git_save"), mock.patch.object(main, "telegram"):
            main.publish_due({"name": "x", "timezone": "Asia/Kolkata"}, {"drafts": [d]}, only=d)
        self.assertTrue(post.call_args.args[0].endswith("#Kubernetes #NextToppers"))
        self.assertEqual(d["status"], "posted")


if __name__ == "__main__":
    unittest.main()
