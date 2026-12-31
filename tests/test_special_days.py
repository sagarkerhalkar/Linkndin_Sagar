"""Important days get their own post, in place of that slot's usual one, without touching drafts he already has.
Run: python -m unittest discover tests"""
import json
import unittest
from datetime import date, datetime
from unittest import mock
from zoneinfo import ZoneInfo

import yaml

from agent import main, writer
from agent.common import ROOT, load_config


NEW_DRAFT = main.new_draft


class SpecialDaysTest(unittest.TestCase):
    def setUp(self):
        self.cfg = {**load_config(), "special_days_ahead": 3}
        writer.init(self.cfg)
        self.now = datetime(2026, 12, 29, 19, 0, tzinfo=ZoneInfo("Asia/Kolkata"))
        self.state = {"drafts": [], "next_id": 1}
        self.calls = []
        for obj, name, fn in ((main, "now_local", lambda cfg: self.now), (main, "save_state", lambda s: None),
                              (main, "new_draft", self.fake_new), (writer, "ai_blocked", lambda: False)):
            p = mock.patch.object(obj, name, fn)
            p.start()
            self.addCleanup(p.stop)

    def fake_new(self, cfg, state, topic=None, slot=None, lane=None, note="", visual=None, special=None, ready=None):
        d = {"id": state["next_id"], "status": "pending", "topic": topic["key"], "lane": lane, "special": special,
             "reserved_slot": list(slot), "brief": topic["brief"], "visual": {"type": visual}, "note": note, "ready": ready}
        state["next_id"] += 1
        state["drafts"].append(d)
        self.calls.append(d)
        return d

    def slots(self):
        return [(d["special"], d["reserved_slot"]) for d in self.calls if d["special"]]

    def test_list_is_valid(self):
        days = yaml.safe_load((ROOT / "assets" / "special_days.yaml").read_text())["days"]
        times = {"09:00", "11:00", "16:00", "18:00", "20:00"}
        self.assertEqual(len(days), len({d["date"] for d in days}))
        for d in days:
            date.fromisoformat(d["date"] if len(d["date"]) == 10 else "2028-" + d["date"])
            self.assertIn(len(d["posts"]), (1, 2))
            for p in d["posts"]:
                if p.get("ready"):
                    self.assertTrue(json.loads((ROOT / p["ready"]).read_text())["text"])
                self.assertIn(p["time"], times)
                self.assertTrue(p["brief"])
                if p.get("visual"):
                    writer.visual_spec(p["visual"])

    def test_year_end_and_new_year_are_drafted_now_in_order(self):
        main.ensure_special_days(self.cfg, self.state)
        self.assertEqual(self.slots(), [("2026-12-31:09:00", ["2026-12-31", "09:00"]),
                                        ("2026-12-31:18:00", ["2026-12-31", "18:00"]),
                                        ("2027-01-01:09:00", ["2027-01-01", "09:00"]),
                                        ("2027-01-01:16:00", ["2027-01-01", "16:00"])])
        self.assertIn("Hugging Face", self.calls[0]["brief"])
        main.ensure_special_days(self.cfg, self.state)
        self.assertEqual(len(self.calls), 4)

    def test_rejected_comes_back_new_but_not_forever(self):
        for _ in range(5):
            main.ensure_special_days(self.cfg, self.state)
            for d in self.state["drafts"]:
                d["status"] = "rejected"
        self.assertEqual(sum(d["special"] == "2026-12-31:09:00" for d in self.calls), 3)

    def test_existing_approved_draft_keeps_its_slot(self):
        old = {"id": 50, "status": "approved", "lane": "it_leadership", "scheduled_date": "2026-12-31", "scheduled_time": "09:00"}
        self.state["drafts"].append(old)
        main.ensure_special_days(self.cfg, self.state)
        self.assertEqual(self.calls[0]["reserved_slot"], ["2026-12-31", "11:00"])
        self.assertEqual((old["status"], old["scheduled_time"]), ("approved", "09:00"))

    def test_three_posts_on_a_normal_day_and_four_or_five_on_a_special_one(self):
        from datetime import timedelta
        for n in range(366):
            day = date(2026, 12, 30) + timedelta(days=n)
            plan = main.day_plan(self.cfg, day)
            times = [t for t, _, _ in plan]
            usual = 2 if date(2027, 1, 2) <= day <= date(2027, 1, 8) else 3  # his test week: the learning post and one more
            self.assertEqual(len(plan), usual + len(main.special_posts(day)), day)
            self.assertEqual(len(times), len(set(times)), day)
        self.assertEqual([x[:2] for x in main.day_plan(self.cfg, date(2027, 1, 1))],
                         [("09:00", "special"), ("11:00", "lane"), ("13:00", "series"), ("16:00", "special"), ("18:00", "lane")])
        self.assertEqual([t for t, _, _ in main.day_plan(self.cfg, date(2026, 12, 31))], ["09:00", "11:00", "13:00", "16:00", "18:00"])
        self.assertNotIn("it_leadership", [x[2] for x in main.day_plan(self.cfg, date(2027, 1, 10))])  # a usual Sunday
        self.assertEqual([[x[2] for x in main.day_plan(self.cfg, date(2027, 1, d)) if x[1] == "lane"] for d in (2, 3, 4, 5)],
                         [["cheat_sheet"], ["it_leadership"], ["it_leadership"], ["it_news"]])
        week = [x[2] for d in range(11, 18) for x in main.day_plan(self.cfg, date(2027, 1, d)) if x[1] == "lane"]
        self.assertEqual(week.count("cheat_sheet"), 2)

    def test_usual_posts_move_to_a_free_time(self):
        self.cfg = {**self.cfg, "daily_lanes": [{k: v for k, v in l.items() if k != "draft_from"} for l in self.cfg["daily_lanes"]]}
        self.now = datetime(2026, 12, 30, 17, 30, tzinfo=ZoneInfo("Asia/Kolkata"))
        main.ensure_daily_lanes(self.cfg, self.state)
        self.assertEqual([d["reserved_slot"][1] for d in self.calls if d["reserved_slot"][0] == "2026-12-31"], ["11:00", "16:00"])

    def test_finished_post_is_used_as_it_is(self):
        self.now = datetime(2026, 12, 31, 9, 30, tzinfo=ZoneInfo("Asia/Kolkata"))
        main.ensure_special_days(self.cfg, self.state)
        d = next(x for x in self.calls if x["special"] == "2027-01-01:16:00")
        self.state["drafts"] = []
        sent = []
        with mock.patch.object(main, "now_local", lambda cfg: self.now), mock.patch.object(main, "save_state"), \
                mock.patch.object(main, "render"), mock.patch.object(main, "send_draft", lambda x, note="": sent.append(x)), \
                mock.patch.object(writer, "_call", side_effect=AssertionError("no Claude call needed")):
            new = NEW_DRAFT(self.cfg, self.state, topic=main.special_topic(d["special"]), slot=d["reserved_slot"],
                            lane="special_day", visual="poll", special=d["special"], ready=d["ready"])
        self.assertEqual(new["visual"]["type"], "poll")
        self.assertEqual(sent, [new])

    def test_exact_date_wins_over_yearly(self):
        self.assertEqual(len(main.special_posts(date(2026, 12, 31))), 2)
        self.assertIn("Guru Nanak", main.special_posts(date(2027, 11, 14))[0][1])
        self.assertEqual(main.special_posts(date(2028, 11, 14))[0][1], "Children's Day")

    def test_prompt_uses_the_brief_not_the_weekly_news_rule(self):
        seen = {}
        def call(system, messages, **k):
            seen["p"] = messages[0]["content"]
            raise RuntimeError("stop")
        with mock.patch.object(writer, "_call", call), self.assertRaises(RuntimeError):
            writer.write_post(main.special_topic("2026-12-31:09:00"), [], [], "2026-12-29", visual="blocks:animated_timeline")
        self.assertIn("made for THIS day", seen["p"])
        self.assertNotIn("FRESHNESS", seen["p"])

    def test_special_designs_render_and_replace_the_old_version(self):
        import json
        import tempfile
        from pathlib import Path
        from agent import visuals
        slide = {"tag": "Cloud", "big": "6 months", "title": "a title", "text": "a text", "source": "a source"}
        with tempfile.TemporaryDirectory() as t:
            for v, ext in (({"type": "numbers", "title": "2026", "subtitle": "s", "slides": [slide] * 3, "question": "q"}, ".pdf"),
                           ({"type": "new_year", "year": 2027, "greetings": ["Happy New Year"], "title": "t"}, ".gif")):
                out = visuals.render_visual(Path(t) / "x.jpg", v, "n", "r", None)
                self.assertTrue(str(out).endswith(ext))
            with self.assertRaises(ValueError):
                visuals.render_visual(Path(t) / "x.jpg", {"type": "numbers", "title": "2026", "slides": []}, "n", "r", None)
            (Path(t) / "data").mkdir()
            (Path(t) / "data" / "requests-v2.json").write_text(json.dumps({"set_text": [
                {"special": "2026-12-31:09:00", "text": "New text #A #B #C", "note": "new"}]}))
            old = {"id": 7, "status": "approved", "special": "2026-12-31:09:00", "text": "Old", "topic": "special_day",
                   "subject": "s", "scheduled_date": "2026-12-31", "scheduled_time": "09:00"}
            self.state["drafts"].append(old)
            with mock.patch.object(main, "ROOT", Path(t)), mock.patch.object(main, "render"), \
                    mock.patch.object(main, "send_draft") as send:
                main.rewrite_requested(self.cfg, self.state)
        self.assertIn("New text", old["text"])
        self.assertEqual((old["status"], old["reserved_slot"], old["scheduled_date"]), ("pending", ["2026-12-31", "09:00"], None))
        send.assert_called_once()


if __name__ == "__main__":
    unittest.main()
