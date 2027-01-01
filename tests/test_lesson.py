import json
import unittest
from unittest import mock

from PIL import Image

from agent import designer, main, writer
from agent.common import ROOT, load_config

LESSON = {"inside": "The whole path on one page.", "pages": [{"title": "Map", "content": "draw the kitchen"}], "sources": ["https://docs.x/y"]}
TEXT = "Hook line\n\nBody.\n\nWhich one?\n\n📘 DevOps from Zero · Day 8/33\n\n#DevOps #CI"


class Lesson(unittest.TestCase):
    def test_lesson_line_stands_before_the_question(self):
        with mock.patch.object(writer, "_call", side_effect=[json.dumps(LESSON), '{"passes": true, "fix": ""}']):
            d = writer.add_lesson({"text": TEXT, "sources": []}, "Jenkins", "fresh:moving", "2027-01-02")
        self.assertEqual(d["text"], TEXT.replace("Which one?", "📌 The whole path on one page.\n\nWhich one?"))
        self.assertEqual((d["lesson"], d["sources"], d["lesson_note"]), (LESSON["pages"], ["https://docs.x/y"], ""))

    def test_a_lesson_that_fails_the_learner_test_is_corrected_or_marked(self):
        bad, good = '{"passes": false, "fix": "Step 2 has no result", "open": "Step 2 ka result nahi likha."}', '{"passes": true, "fix": ""}'
        better = json.dumps({**LESSON, "pages": [{"title": "Map", "content": "better"}]})
        with mock.patch.object(writer, "_call", side_effect=[json.dumps(LESSON), bad, better, good]) as c:
            d = writer.add_lesson({"text": TEXT}, "Jenkins", "fresh:image", "2027-01-02")
        self.assertIn("Step 2 has no result", c.call_args_list[2][0][1][0]["content"])
        self.assertEqual((d["lesson"][0]["content"], d["lesson_note"]), ("better", ""))
        with mock.patch.object(writer, "_call", side_effect=[json.dumps(LESSON), bad] + [better, bad] * 2):
            d = writer.add_lesson({"text": TEXT}, "Jenkins", "fresh:moving", "2027-01-02")
        self.assertEqual(d["lesson_note"], "⚠️ Approve se pehle dekh lo: Step 2 ka result nahi likha.\n\n")

    def test_a_failed_drawing_takes_its_promise_along(self):
        d = {"id": 1, "text": TEXT.replace("Which", "📌 Eight pages.\n\nWhich"), "subject": "s", "topic": "cloud", "headline": "h", "lesson": LESSON["pages"],
             "lesson_note": "x", "series": {"ep": 8, "total": 33}, "visual": {"type": "bespoke", "kind": "moving"}}
        with mock.patch.object(designer, "design", side_effect=[RuntimeError("late"), {"type": "bespoke", "html": "x"}]) as draw:
            main.fresh_design(load_config(), d, {"drafts": []})
        self.assertEqual([c[0][1] for c in draw.call_args_list], ["moving", "image"])
        self.assertEqual((d["text"], "lesson" in d, "lesson_note" in d), (TEXT, False, False))
        self.assertIn("sirf ek picture", d["design_note"])

    def test_every_learning_day_can_hold_a_whole_lesson(self):
        self.assertTrue(all(v.partition(":")[2] in ("moving", "image") for v in main.SERIES_VISUALS))

    def test_no_lesson_never_costs_the_draft_and_polls_need_none(self):
        with mock.patch.object(writer, "_call", side_effect=RuntimeError("no")) as c:
            self.assertEqual(writer.add_lesson({"text": TEXT}, "x", "fresh:image", "2027-01-02")["text"], TEXT)
            writer.add_lesson({"text": TEXT}, "x", "poll", "2027-01-02")
        self.assertEqual(c.call_count, 1)

    def test_designer_gets_the_lesson(self):
        d = {"id": 1, "text": TEXT, "subject": "s", "lesson": LESSON["pages"]}
        with mock.patch.object(designer, "_ask", side_effect=writer.ClaudeUnavailable("x", "x")) as ask, mock.patch.object(designer, "ideas", lambda *a: []), \
                self.assertRaises(writer.ClaudeUnavailable):
            designer.design(d, "moving", [], "2027-01-02", "Sagar Kerhalkar")
        self.assertIn("draw the kitchen", ask.call_args[0][0])

    def test_day_7_is_ready_once_and_renders(self):
        cfg = load_config()
        pos = next(i for i, e in enumerate(main.series_episodes(cfg)) if e[0] == "DevOps from Zero" and e[1] == 7)
        with mock.patch.object(writer, "write_series_post", side_effect=RuntimeError("must not write")):
            d = main.write_episode(cfg, {"drafts": []}, pos)
            self.assertIn("Day 7/33", d["text"])
            old = {"id": 1, "status": "rejected", "text": "an older draft", "series": {"pos": pos, "ep": 7}}
            self.assertEqual(main.write_episode(cfg, {"drafts": [old]}, pos)["text"], d["text"])  # rejected before this one was made
            with self.assertRaises(RuntimeError):  # this one rejected: a different one is written
                main.write_episode(cfg, {"drafts": [old, {**old, "id": 2, "text": d["text"], "series_style": "ready"}]}, pos)
        self.assertTrue((ROOT / d["visual"]["film"]).exists())
