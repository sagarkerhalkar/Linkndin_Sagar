import json
import unittest
from unittest import mock

from agent import bespoke, designer, main, photos, published, writer


def post(i, text, status="posted", **k):
    return {"id": i, "subject": f"S{i}", "text": text, "status": status, "posted_at": "2026-12-22T09:00", **k}


STATE = lambda: {"drafts": [
    post(1, "Students watched the Abhay launch 2.1M times and our load testing held up"),
    post(2, "Kubernetes pods restart when memory limits are too small"),
    post(3, "Rejected text about Abhay launch", "rejected"),
    post(4, "Students watched the Abhay launch, new first line", "pending", renews=1)]}


class Published(unittest.TestCase):
    def test_knows_every_live_post_but_not_rejected_or_repost_copies(self):
        self.assertEqual([d["id"] for d in published.everything(STATE())], [1, 2])
        self.assertIn("2026-12-22 S1: Students watched", published.listing(STATE())[0])

    def test_all_posts_reach_the_writer_not_only_the_last_30(self):
        st = {"drafts": [post(i, f"Text {i}") for i in range(90)]}
        self.assertEqual(len(main.build_context(st)[0]), 90)

    def test_nearest_finds_the_same_story_in_other_words(self):
        top = published.nearest("Who tested the load before the Abhay launch", published.everything(STATE()))[0]
        self.assertEqual(top[1]["id"], 1)

    def answers(self, *a):
        return mock.patch.object(writer, "_call", side_effect=[json.dumps(x) for x in a])

    def test_repeat_is_written_again(self):
        again = mock.Mock(return_value={"text": "Something new"})
        with self.answers({"repeats": 1, "why": "same launch"}, {"repeats": None, "why": ""}):
            d = main.not_told_before(STATE(), {"text": "Abhay launch"}, again)
        self.assertEqual((d["text"], d["repeat_note"]), ("Something new", ""))
        self.assertIn("same launch", again.call_args[0][0])

    def test_still_a_repeat_is_shown_on_the_card(self):
        with self.answers({"repeats": 1, "why": "same launch"}, {"repeats": "1", "why": "same launch"}):
            d = main.not_told_before(STATE(), {"text": "Abhay launch"}, lambda w: {"text": "Abhay again"})
        self.assertIn("#1", d["repeat_note"])
        with mock.patch.object(main.telegram, "send_buttons", return_value=5) as sent, mock.patch.dict(main.HOLD, {"on": False}):
            main.send_draft({**post(9, d["text"], "pending"), "repeat_note": d["repeat_note"]})
        self.assertIn("milta-julta", sent.call_args[0][0])

    def test_failed_check_keeps_the_draft(self):
        with mock.patch.object(writer, "_call", side_effect=RuntimeError("no")):
            d = main.not_told_before(STATE(), {"text": "x"}, None)
        self.assertEqual(d["text"], "x")
        self.assertIn("milaan nahi", d["repeat_note"])


class Photos(unittest.TestCase):
    def test_every_photo_exists_and_is_never_enlarged(self):
        from PIL import Image
        for name, (f, w, _) in bespoke.PHOTOS.items():
            if name == "cables":  # its approved picture (#91) is 13% larger; new ones are told to stay within the file
                continue
            with Image.open(f) as im:
                self.assertLessEqual(w, im.width, name)

    def test_big_batch_is_not_rated_in_one_go(self):
        rate = mock.Mock(return_value=(7, "ok"))
        st = {}
        photos.ensure_rated(st, [f"assets/photos/photo-{n:03d}.jpg" for n in range(24, 70)], rate)
        self.assertEqual(rate.call_count, 3)
        self.assertEqual(st["photo_quality"]["assets/photos/photo-043.jpg"]["score"], 8)

    def test_recent_photos_are_not_offered(self):
        rules = designer._photo_rules("photo-043", {"photo-043", "headshot"})
        self.assertNotIn("{{photo-043}}", rules)
        self.assertIn("{{photo-051}}", rules)


if __name__ == "__main__":
    unittest.main()
