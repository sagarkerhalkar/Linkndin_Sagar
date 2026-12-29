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
        self.cfg = {**load_config(), "series_days_before": 40}
        self.total = len(main.series_episodes(self.cfg))
        self.at("2026-12-29T18:00")
        self.state = {"next_id": 2, "drafts": [self.ep(1, 10, "posted", posted_at="2026-12-25T13:00+05:30")]}
        for name, fn in {"now_local": lambda cfg: self.now, "series_draft": self.fake_draft,
                         "save_state": lambda s: None}.items():
            p = mock.patch.object(main, name, fn)
            p.start()
            self.addCleanup(p.stop)
        self.sent = []
        p = mock.patch.object(main.telegram, "send_text", self.sent.append)
        p.start()
        self.addCleanup(p.stop)

    def at(self, t):
        self.now = datetime.fromisoformat(t).replace(tzinfo=ZoneInfo("Asia/Kolkata"))

    def ep(self, i, pos, status, **kw):
        return {"id": i, "status": status, "subject": f"p{pos}", "scheduled_date": None,
                "series": {"name": "s", "ep": pos - 9, "total": 33, "pos": pos}, **kw}

    def fake_draft(self, cfg, state, pos, slot):
        d = self.ep(state["next_id"], pos, "pending", reserved_slot=list(slot))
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
        self.assertIn(f"#{third['id']}", self.sent[-1])  # he is told the new date
        n = len(self.sent)
        main.keep_series_in_order(self.cfg, self.state)
        self.assertEqual(len(self.sent), n)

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

    def test_rejected_day_is_drafted_again(self):
        self.fill()
        main.live_episodes(self.state)[4]["status"] = "rejected"
        self.fill()
        self.assertEqual([main.spos(d) for d in main.live_episodes(self.state)], list(range(11, self.total)))

    def dates(self):
        self.fill()
        return [d["series"]["ep"] for d in main.live_episodes(self.state)]

    def test_each_day_is_drafted_one_day_before(self):
        self.cfg["series_days_before"] = 1
        self.state["drafts"] += [self.ep(2, 13, "approved"), self.ep(3, 14, "approved")]
        self.state["next_id"] = 4
        self.state["drafts"][0].update(series={"name": "s", "ep": 3, "total": 33, "pos": 12}, posted_at="2026-12-29T18:37+05:30")
        for d, day in zip(self.state["drafts"][1:], ("2026-12-30", "2026-12-31")):
            d.update(scheduled_date=day, scheduled_time="13:00")
        for t in ("2026-12-29T19:30", "2026-12-30T12:00", "2026-12-31T08:59"):
            self.at(t)
            self.assertEqual(self.dates(), [4, 5])
        self.at("2026-12-31T09:00")
        self.assertEqual(self.dates(), [4, 5, 6])
        self.assertEqual(self.slots()[-1], ("2027-01-01", "13:00"))
        for d, day in zip(self.state["drafts"][1:3], ("2026-12-30", "2026-12-31")):
            d.update(status="posted", posted_at=f"{day}T13:00+05:30")
        self.at("2026-12-31T13:05")
        main.ensure_next_series(self.cfg, self.state)
        self.assertEqual(self.dates(), [6])
        self.at("2027-01-01T09:00")
        self.assertEqual(self.dates(), [6, 7])
        self.assertEqual(self.slots()[-1], ("2027-01-02", "13:00"))

    def test_early_post_does_not_bring_the_next_draft_too_early(self):
        self.cfg["series_days_before"] = 1
        self.at("2026-12-29T07:00")
        self.state["drafts"][0]["posted_at"] = "2026-12-29T06:50+05:30"
        main.ensure_next_series(self.cfg, self.state)
        self.assertEqual(len(self.state["drafts"]), 1)
        self.at("2026-12-29T09:00")
        main.ensure_next_series(self.cfg, self.state)
        self.assertEqual(self.slots(), [("2026-12-30", "13:00")])

    def test_withdrawn_days_are_marked_and_come_back_one_day_before(self):
        self.fill()
        live = main.live_episodes(self.state)
        for d in live[:4]:
            self.approve(d)
        self.cfg["series_days_before"] = 1
        main.withdraw_series(self.cfg, self.state, 13)
        self.assertEqual(self.dates(), [2, 3])  # approved days before it stay, nothing new is written yet
        self.assertTrue(all(d["status"] == "approved" for d in live[:2]))
        self.assertIn(f"Day 4 (#{live[2]['id']})", self.sent[-1])
        self.assertIn("wapas le liya", main.closed_note(self.state, live[2]["id"]))
        self.at("2026-12-31T09:00")
        self.dates()
        new = [d for d in main.live_episodes(self.state) if d["series"]["ep"] == 4][0]
        self.assertIn(f"#{new['id']}", main.closed_note(self.state, live[2]["id"]))


if __name__ == "__main__":
    unittest.main()
