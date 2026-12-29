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
        d, send = self.run_request(item, mock.Mock(side_effect=RuntimeError("no Chrome")))
        self.assertEqual((d["status"], d["text"], d["image"]), ("approved", "Hook\n\nBody\n\n#Old #Tags", "a.jpg"))
        send.assert_not_called()
        d, send = self.run_request({"id": 5}, mock.Mock())
        self.assertEqual(d["status"], "approved")
        send.assert_not_called()


if __name__ == "__main__":
    unittest.main()
