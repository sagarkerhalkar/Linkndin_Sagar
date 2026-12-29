"""All remaining series days are drafted early, one slot a day, and never go out of order.
Run: python -m unittest discover tests"""
import unittest
from datetime import datetime
from unittest import mock
from zoneinfo import ZoneInfo

from agent import main
from agent.common import load_config


class SeriesAheadTest(unittest.TestCase):
    def setUp(self):
        self.cfg = {**load_config(), "series_ahead": 40, "series_style_version": 1}
        self.total = len(main.series_episodes(self.cfg))
        self.at("2026-12-29T18:00")
        self.fail_drafts = False
        self.state = {"next_id": 2, "drafts": [self.ep(1, 10, "posted", posted_at="2026-12-25T13:00+05:30")]}
        for name, fn in {"now_local": lambda cfg: self.now, "series_draft": self.fake_draft,
                         "save_state": lambda s: None}.items():
            p = mock.patch.object(main, name, fn)
            p.start()
            self.addCleanup(p.stop)

    def at(self, t):
        self.now = datetime.fromisoformat(t).replace(tzinfo=ZoneInfo("Asia/Kolkata"))

    def ep(self, i, pos, status, **kw):
        return {"id": i, "status": status, "subject": f"p{pos}", "scheduled_date": None,
                "series": {"name": "s", "ep": pos - 9, "total": 33, "pos": pos}, **kw}

    def fake_draft(self, cfg, state, pos, slot):
        if self.fail_drafts:
            raise RuntimeError("no draft")
        d = self.ep(state["next_id"], pos, "pending", reserved_slot=list(slot), style_v=cfg["series_style_version"])
        state["drafts"].append(d)
        state["next_id"] += 1
        return d

    def fill(self):
        for _ in range(60):
            main.draft_series_ahead(self.cfg, self.state)

    def slots(self):
        return [main.slot_of(self.cfg, d) if d["status"] == "approved" else tuple(d["reserved_slot"])
                for d in main.live_episodes(self.state)]

    def approve(self, d):
        d["scheduled_date"], d["scheduled_time"] = d.pop("reserved_slot")
        d["status"] = "approved"

    def test_every_remaining_day_once_on_consecutive_days(self):
        self.fill()
        live = main.live_episodes(self.state)
        self.assertEqual([main.spos(d) for d in live], list(range(11, self.total)))
        self.assertEqual(self.slots()[0], ("2026-12-30", "13:00"))
        self.assertEqual(self.slots()[2], ("2027-01-01", "13:00"))
        self.assertEqual(len({s[0] for s in self.slots()}), len(live))

    def test_unapproved_day_holds_back_later_approved_days(self):
        self.fill()
        live = main.live_episodes(self.state)
        self.approve(live[1])
        self.at("2026-12-31T13:00")  # day 2 was never approved, day 3's slot is now
        main.keep_series_in_order(self.cfg, self.state)
        self.assertEqual(self.slots()[:2], [("2027-01-01", "13:00"), ("2027-01-02", "13:00")])
        self.assertEqual(live[1]["status"], "approved")

    def test_waiting_days_move_up_when_a_day_is_posted_early(self):
        self.fill()
        first, second, third = main.live_episodes(self.state)[:3]
        self.approve(third)
        first.update(status="posted", posted_at="2026-12-29T18:37+05:30")
        main.keep_series_in_order(self.cfg, self.state)
        self.assertEqual(self.slots()[:3], [("2026-12-30", "13:00"), ("2026-12-31", "13:00"), ("2027-01-01", "13:00")])
        self.assertEqual(third["status"], "approved")

    def test_a_date_he_chose_himself_is_kept(self):
        self.fill()
        first = main.live_episodes(self.state)[0]
        self.approve(first)
        first.update(scheduled_date="2027-01-05", own_date=True)
        main.keep_series_in_order(self.cfg, self.state)
        self.assertEqual(self.slots()[:2], [("2027-01-05", "13:00"), ("2027-01-06", "13:00")])

    def test_due_approved_day_is_not_moved(self):
        self.fill()
        self.approve(main.live_episodes(self.state)[0])
        before = self.slots()
        self.at("2026-12-30T13:00")
        main.keep_series_in_order(self.cfg, self.state)
        self.assertEqual(self.slots(), before)

    def test_new_style_rewrites_waiting_days_but_not_approved_ones(self):
        self.fill()
        old = main.live_episodes(self.state)
        slots = self.slots()
        self.approve(old[0])
        self.cfg["series_style_version"] = 2
        self.fail_drafts = True
        with self.assertRaises(RuntimeError):
            main.draft_series_ahead(self.cfg, self.state)
        self.assertEqual(old[1]["status"], "pending")  # nothing is lost when writing fails
        self.fail_drafts = False
        self.fill()
        live = main.live_episodes(self.state)
        self.assertIs(live[0], old[0])
        self.assertTrue(all(d["style_v"] == 2 for d in live[1:]))
        self.assertEqual(old[1]["replaced_by"], live[1]["id"])
        self.assertEqual(self.slots(), slots)

    def test_rejected_day_is_drafted_again(self):
        self.fill()
        main.live_episodes(self.state)[4]["status"] = "rejected"
        self.fill()
        self.assertEqual([main.spos(d) for d in main.live_episodes(self.state)], list(range(11, self.total)))


if __name__ == "__main__":
    unittest.main()
