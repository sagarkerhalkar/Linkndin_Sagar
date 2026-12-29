"""Important days get their own post, in place of that slot's usual one, without touching drafts he already has.
Run: python -m unittest discover tests"""
import unittest
from datetime import date, datetime
from unittest import mock
from zoneinfo import ZoneInfo

import yaml

from agent import main, writer
from agent.common import ROOT, load_config


class SpecialDaysTest(unittest.TestCase):
    def setUp(self):
        self.cfg = load_config()
        writer.init(self.cfg)
        self.now = datetime(2026, 12, 29, 19, 0, tzinfo=ZoneInfo("Asia/Kolkata"))
        self.state = {"drafts": [], "next_id": 1}
        self.calls = []
        for obj, name, fn in ((main, "now_local", lambda cfg: self.now), (main, "save_state", lambda s: None),
                              (main, "new_draft", self.fake_new), (writer, "ai_blocked", lambda: False)):
            p = mock.patch.object(obj, name, fn)
            p.start()
            self.addCleanup(p.stop)

    def fake_new(self, cfg, state, topic=None, slot=None, lane=None, note="", visual=None, special=None):
        d = {"id": state["next_id"], "status": "pending", "topic": topic["key"], "lane": lane, "special": special,
             "reserved_slot": list(slot), "brief": topic["brief"], "visual": {"type": visual}, "note": note}
        state["next_id"] += 1
        state["drafts"].append(d)
        self.calls.append(d)
        return d

    def slots(self):
        return [(d["special"], d["reserved_slot"]) for d in self.calls if d["special"]]

    def test_list_is_valid(self):
        days = yaml.safe_load((ROOT / "assets" / "special_days.yaml").read_text())["days"]
        times = {l["time"] for l in self.cfg["daily_lanes"]}
        self.assertEqual(len(days), len({d["date"] for d in days}))
        for d in days:
            date.fromisoformat(d["date"] if len(d["date"]) == 10 else "2028-" + d["date"])
            for p in d["posts"]:
                self.assertIn(p["time"], times)
                self.assertTrue(p["brief"])
                if p.get("visual"):
                    writer.visual_spec(p["visual"])

    def test_year_end_and_new_year_are_drafted_now_in_order(self):
        main.ensure_special_days(self.cfg, self.state)
        self.assertEqual(self.slots(), [("2026-12-31:09:00", ["2026-12-31", "09:00"]),
                                        ("2026-12-31:18:00", ["2026-12-31", "18:00"]),
                                        ("2027-01-01:09:00", ["2027-01-01", "09:00"])])
        self.assertIn("Hugging Face", self.calls[0]["brief"])
        main.ensure_special_days(self.cfg, self.state)
        self.assertEqual(len(self.calls), 3)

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

    def test_usual_posts_make_room(self):
        self.now = datetime(2026, 12, 31, 8, 30, tzinfo=ZoneInfo("Asia/Kolkata"))
        main.ensure_daily_lanes(self.cfg, self.state)
        self.assertEqual([d for d in self.calls if d["reserved_slot"][0] == "2026-12-31"], [])
        self.assertEqual(main.replaced_lanes(self.cfg, self.state, date(2027, 1, 1)), {"it_leadership"})
        self.assertEqual(main.replaced_lanes(self.cfg, self.state, date(2027, 1, 5)), set())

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


if __name__ == "__main__":
    unittest.main()
