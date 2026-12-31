"""The premium designs: every one draws, and a new picture never changes the words or loses a post.
Run: python -m unittest discover tests"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from agent import main, premium, visuals, writer
from agent.common import load_config

SAMPLES = {
    "cover": {"headline": "One\nTwo", "line": "l"},
    "redline": {"before": "It was", "wrong": "a mistake.", "truth": "It was not."},
    "lockscreen": {"items": [{"title": "t", "text": "x", "time": "3:07"}] * 4, "line": "l"},
    "parcel": {"headline": "h", "stamps": ["a", "b", "c"], "note": "n"},
    "giant": {"big": "59%", "line": "l"},
    "versus": {"left": {"title": "a"}, "right": {"title": "b"}},
    "receipt": {"title": "t", "items": [{"name": "a", "value": "1"}] * 4, "total": "x"},
    "flood": {"noise": "ok", "signal": "no", "line": "l"},
}


def has_chrome():
    try:
        return bool(premium.chrome())
    except RuntimeError:
        return False


class PremiumTest(unittest.TestCase):
    def test_every_listed_design_exists_and_has_a_spec(self):
        self.assertEqual(set(SAMPLES), set(premium.DESIGNS))
        for v in main.SERIES_VISUALS + main.POST_VISUALS:
            self.assertFalse(v.startswith("blocks:"), v)
            self.assertTrue(writer.visual_spec(v))
        for k in premium.DESIGNS:
            self.assertEqual(main.medium("look:" + k), "gif" if k in premium.ANIMATED else "image")
        data = writer.ensure_visual({"visual": {"headline": "x"}}, "look:cover")
        self.assertEqual((data["visual"]["type"], data["visual"]["design"], data["visual"]["family"]), ("look", "cover", "cover"))

    @unittest.skipUnless(has_chrome(), "needs Chrome")
    def test_every_design_draws(self):
        with tempfile.TemporaryDirectory() as t:
            for k, v in SAMPLES.items():
                out = visuals.render_visual(Path(t) / f"{k}.jpg", {"type": "look", "design": k, **v}, "A Name", "", None)
                self.assertEqual(Path(out).suffix, ".gif" if k in premium.ANIMATED else ".jpg")
                self.assertTrue((Path(t) / f"{k}.jpg").exists())

    def run_request(self, item, draw):
        d = {"id": 5, "status": "approved", "text": "Hook\n\nBody\n\n#Old #Tags", "visual": {"type": "blocks"}, "topic": "cloud",
             "subject": "s", "scheduled_date": "2026-12-30", "scheduled_time": "13:00", "image": "a.jpg"}
        with tempfile.TemporaryDirectory() as t, mock.patch.object(main, "ROOT", Path(t)), mock.patch.object(main, "save_state"), \
                mock.patch.object(main, "render"), mock.patch.object(main, "send_draft") as send, \
                mock.patch.object(premium, "render", draw), mock.patch.object(main.telegram, "send_text"):
            (Path(t) / "data").mkdir()
            (Path(t) / "data" / "requests-v2.json").write_text(json.dumps({"new_look": [item]}))
            main.rewrite_requested(load_config(), {"drafts": [d]})
        return d, send

    def test_new_look_keeps_the_words_and_asks_again(self):
        item = {"id": 5, "visual": {"type": "look", "design": "cover"}, "hashtags": "#New #Ones", "note": "n"}
        d, send = self.run_request(item, mock.Mock())
        self.assertEqual(d["text"], "Hook\n\nBody\n\n#New #Ones")
        self.assertEqual((d["status"], d["reserved_slot"]), ("pending", ["2026-12-30", "13:00"]))
        send.assert_called_once()
        self.assertEqual(d["approved_version"]["text"], "Hook\n\nBody\n\n#Old #Tags")
        d, send = self.run_request(item, mock.Mock(side_effect=RuntimeError("no Chrome")))
        self.assertEqual((d["status"], d["text"]), ("approved", "Hook\n\nBody\n\n#Old #Tags"))
        self.assertNotIn("approved_version", d)
        send.assert_not_called()
        better = {**item, "text": "Better words", "hashtags": "", "subject": "New"}
        d, send = self.run_request(better, mock.Mock())
        self.assertEqual((d["text"], d["subject"], d["approved_version"]["text"]), ("Better words", "New", "Hook\n\nBody\n\n#Old #Tags"))
        d, send = self.run_request(better, mock.Mock(side_effect=RuntimeError("no Chrome")))
        self.assertEqual((d["status"], d["text"], d["subject"]), ("approved", "Hook\n\nBody\n\n#Old #Tags", "s"))
        d, send = self.run_request({**item, "no_fallback": True}, mock.Mock())
        self.assertEqual((d["status"], "approved_version" in d), ("pending", False))
        d, send = self.run_request({"id": 5}, mock.Mock())
        self.assertEqual(d["status"], "approved")
        send.assert_not_called()

    def test_the_approved_version_goes_out_unless_he_approves_the_new_one(self):
        from datetime import datetime
        from zoneinfo import ZoneInfo
        old = {"text": "old", "visual": {}, "image_style": "leader", "scheduled_date": "2026-12-30", "scheduled_time": "13:00"}
        new = {"id": 5, "subject": "s", "text": "new", "image": "data/images/n.jpg", "media": "data/images/n.gif", "scheduled_date": None,
               "reserved_slot": ["2026-12-30", "13:00"]}
        for status, clock, want in (("pending", "12:59", ("pending", "new", None)), ("pending", "13:00", ("approved", "old", "2026-12-30")),
                                    ("rejected", "09:00", ("rejected", "new", None)), ("rejected", "13:00", ("rejected", "new", None)), ("approved", "09:00", ("approved", "new", None))):
            with tempfile.TemporaryDirectory() as t, mock.patch.object(main, "ROOT", Path(t)), mock.patch.object(main, "save_state"), \
                    mock.patch.object(main.telegram, "send_text"), \
                    mock.patch.object(main, "now_local", lambda c: datetime.fromisoformat(f"2026-12-30T{clock}").replace(tzinfo=ZoneInfo("Asia/Kolkata"))):
                images = Path(t) / "data" / "images"
                images.mkdir(parents=True)
                for f in ("n.jpg", "n.gif", "approved-o.jpg"):
                    (images / f).write_bytes(b"x")
                d = {**new, "status": status, "approved_version": {**old, "image": "data/images/approved-o.jpg", "media": None}}
                if status == "rejected":
                    d["being_replaced"] = True
                main.settle_new_looks({}, {"drafts": [d]})
                self.assertEqual((d["status"], d["text"], d["scheduled_date"]), want)
                self.assertEqual("being_replaced" in d, status == "rejected")  # a Reject always brings a different draft
                if d["text"] == "old":
                    self.assertEqual(main.post_file(d).name, "approved-o.jpg")

    @unittest.skipUnless(has_chrome(), "needs Chrome")
    def test_deck_and_new_year_draw(self):
        arts = [["dots", 59], ["escape"], ["crowd"], ["clock", 6], ["missing"], ["hours"], ["drop", 22.4], ["names", ["a", "b"]]]
        deck = {"type": "numbers", "title": "2026", "slides": [{"big": "1", "title": "t", "art": a} for a in arts]}
        with tempfile.TemporaryDirectory() as t:
            with mock.patch("agent.specials.numbers", side_effect=AssertionError), mock.patch("agent.specials.new_year", side_effect=AssertionError):
                self.assertTrue(str(visuals.render_visual(Path(t) / "a.jpg", deck, "n", "", None)).endswith(".gif"))
                self.assertTrue(str(visuals.render_visual(Path(t) / "b.jpg", {"type": "new_year", "year": 2027, "title": "t"}, "n", "", None)).endswith(".gif"))


if __name__ == "__main__":
    unittest.main()
