"""The whole Telegram flow on the learning series: approve, reject, change, post now, and the dates that follow.
Run: python -m unittest discover tests"""
import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

from agent import content, linkedin, main, telegram, writer
from agent.common import load_config


class ButtonsTest(unittest.TestCase):
    def setUp(self):
        self.cfg = {**load_config(), "series_days_before": 4, "daily_lanes": []}
        self.now = datetime(2026, 12, 29, 18, 0, tzinfo=ZoneInfo("Asia/Kolkata"))
        self.sent, self.drafts_sent, self.updates, self.posted = [], [], [], []
        self.n, self.version, self.during = 0, 0, []
        self.state = {"telegram_offset": 0, "next_id": 2, "topic_index": 0, "drafts": [
            {"id": 1, "status": "posted", "topic": "t", "subject": "d2", "text": "day 2", "feedback": [],
             "posted_at": "2026-12-28T13:00+05:30", "scheduled_date": "2026-12-28", "scheduled_time": "13:00",
             "series": {"name": "DevOps from Zero", "ep": 2, "total": 33, "pos": 11}}]}
        telegram.CHAT["id"] = "1"
        writer._blocked.update(until=0.0, kind="", ok=True)
        main.RETRY_AT.clear()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for p in (mock.patch.object(content, "HIST", Path(tmp.name) / "h.json"),
                  mock.patch.dict(os.environ, {"GITHUB_ACTIONS": ""}),
                  mock.patch.object(main, "now_local", lambda cfg: self.now),
                  mock.patch.object(main, "save_state", lambda s: None),
                  mock.patch.object(main, "render", lambda *a, **k: None),
                  mock.patch.object(main, "send_draft", lambda d, *a, **k: self.drafts_sent.append(d["id"])),
                  mock.patch.object(main.photos, "feedback", lambda *a: None),
                  mock.patch.object(writer, "update_learnings", lambda *a: None),
                  mock.patch.object(writer, "write_series_post", self.write),
                  mock.patch.object(telegram, "log", lambda *a: None),
                  mock.patch.object(telegram, "answer_button", lambda *a: None),
                  mock.patch.object(telegram, "send_text", self.sent.append),
                  mock.patch.object(telegram, "get_updates",
                                    lambda o: [u for u in self.updates if u["update_id"] >= o]),
                  mock.patch.object(linkedin, "create_post", lambda text, *a, **k: self.posted.append(text) or "urn")):
            p.start()
            self.addCleanup(p.stop)

    def write(self, name, ep, *a, **k):
        """Claude writes for minutes; taps made meanwhile are served through WHILE_WAITING."""
        for data in self.during:
            self.tap(data)
        self.during = []
        if writer.WHILE_WAITING["fn"]:
            writer.WHILE_WAITING["fn"]()
        self.version += 1
        return {"subject": f"s{self.version}", "text": f"day {ep} version {self.version}", "headline": "h",
                "points": [], "sources": []}

    def tap(self, data):
        self.n += 1
        self.updates.append({"update_id": self.n, "callback_query": {"id": "c", "from": {"id": 1}, "data": data}})

    def loop(self, *taps):
        for t in taps:
            self.tap(t)
        main.step(main.process_telegram, self.cfg, self.state)
        main.step(main.keep_series_in_order, self.cfg, self.state)
        main.step(main.publish_due, self.cfg, self.state)
        main.step(main.make_replacements, self.cfg, self.state, needs_ai=True)
        main.step(main.draft_series_ahead, self.cfg, self.state, needs_ai=True)

    def d(self, i):
        return main.find_draft(self.state, i)

    def day(self, ep):
        return next(x for x in main.live_episodes(self.state) if x["series"]["ep"] == ep)

    def test_whole_flow(self):
        for _ in range(4):
            self.loop()
        self.assertEqual([x["series"]["ep"] for x in main.live_episodes(self.state)], [3, 4, 5, 6])
        # approve days 4 and 5, then post day 3 early: 4 and 5 move to the 30th and 31st
        d3, d4, d5 = self.day(3), self.day(4), self.day(5)
        self.loop(f"approve:{d4['id']}", f"approve:{d5['id']}")
        self.assertEqual((d4["status"], d4["scheduled_date"]), ("approved", "2026-12-31"))
        self.loop(f"post_now:{d3['id']}", f"post_now:{d3['id']}")
        self.assertEqual(self.posted, [d3["text"]])
        self.assertEqual([(x["status"], x["scheduled_date"], x["scheduled_time"]) for x in (d4, d5)],
                         [("approved", "2026-12-30", "13:00"), ("approved", "2026-12-31", "13:00")])
        # reject day 6: one new, different version for the same day, even when tapped twice
        d6 = self.day(6)
        date6 = d6["reserved_slot"]
        self.loop(f"reject:{d6['id']}", f"reject:{d6['id']}")
        new6 = self.day(6)
        self.assertEqual(len([x for x in main.live_episodes(self.state) if x["series"]["ep"] == 6]), 1)
        self.assertNotEqual(new6["text"], d6["text"])
        self.assertEqual(new6["reserved_slot"], date6)
        self.assertEqual(d6["replaced_by"], new6["id"])
        # approve on the old version: says so, points to the new one, approves nothing by itself
        self.loop(f"approve:{d6['id']}")
        self.assertIn(f"#{new6['id']}", self.sent[-1])
        self.assertIn("purana version", self.sent[-1])
        self.assertEqual((self.drafts_sent[-1], new6["status"]), (new6["id"], "pending"))
        # change an approved day: same day and date, needs approval again
        main.do_actions(self.cfg, self.state, [{"action": "change", "ids": [d4["id"]], "instructions": "chhota karo"}], "")
        self.assertEqual((d4["status"], tuple(d4["reserved_slot"])), ("pending", ("2026-12-30", "13:00")))
        self.loop(f"approve:{d4['id']}")
        self.assertEqual((d4["status"], d4["scheduled_date"]), ("approved", "2026-12-30"))
        # on the day itself it goes out once, and nothing else does
        self.now = self.now.replace(day=30, hour=13, minute=0)
        for _ in range(3):
            self.loop()
        self.assertEqual(self.posted, [d3["text"], d4["text"]])
        self.assertEqual(d5["scheduled_date"], "2026-12-31")

    def test_approve_while_other_drafts_are_written_always_counts(self):
        self.loop()
        d3 = self.day(3)
        self.during = [f"approve:{d3['id']}"]
        self.loop()  # the agent is writing day 4 on its own
        self.assertEqual(d3["status"], "approved")
        d4 = self.day(4)
        self.loop()
        d5 = self.day(5)
        self.during = [f"approve:{d5['id']}"]
        self.loop(f"reject:{d4['id']}")  # the agent is writing a new day 4 because he rejected it
        self.assertEqual((d3["status"], d5["status"], d4["status"]), ("approved", "approved", "rejected"))
        self.assertEqual(sum("Scheduled" in s for s in self.sent), 2)  # each tap handled exactly once

    def test_unapproved_series_day_is_reminded_the_day_before_and_on_the_day(self):
        for _ in range(4):
            self.loop()
        d3, d4 = self.day(3), self.day(4)  # 30 and 31 December
        notes = []
        with mock.patch.object(main, "send_draft", lambda d, note="", **k: notes.append((d["id"], note))):
            def remind_at(day, hour):
                notes.clear()
                self.now = self.now.replace(day=day, hour=hour)
                main.remind(self.cfg, self.state)
                main.remind(self.cfg, self.state)
                return list(notes)
            evening = remind_at(29, 20)
            self.assertEqual([i for i, _ in evening], [d3["id"]])  # once, and only tomorrow's day
            self.assertIn("Day 3 kal 13:00", evening[0][1])
            self.assertEqual(remind_at(30, 10), [])  # the day itself is covered by approval_notices
        self.assertEqual(self.posted, [])

    def test_every_unapproved_post_gets_one_warning_and_one_skip_notice(self):
        news = {"id": 60, "status": "pending", "topic": "t", "subject": "internal", "headline": "News title", "text": "x",
                "feedback": [], "created": "2026-12-30T08:05+05:30", "scheduled_date": None, "reserved_slot": ["2026-12-30", "18:00"]}
        ok = {**news, "id": 61, "status": "approved", "scheduled_date": "2026-12-30", "scheduled_time": "18:00"}
        self.state["drafts"] += [news, ok]
        notes = []
        with mock.patch.object(main, "send_draft", lambda d, note="", **k: notes.append((d["id"], note))):
            for hour, minute in ((16, 59), (17, 0), (17, 30), (18, 0), (18, 1), (22, 0)):
                self.now = self.now.replace(day=30, hour=hour, minute=minute)
                main.approval_notices(self.cfg, self.state)
        self.assertEqual([i for i, _ in notes], [60, 60])
        self.assertIn("abhi approve nahi hua: News title", notes[0][1])
        self.assertIn("nahi gaya", notes[1][1])
        self.assertEqual(self.posted, [])

    def test_a_skipped_series_day_is_told_before_it_moves(self):
        self.loop()
        d3 = self.day(3)
        self.now = self.now.replace(day=30, hour=13, minute=0)
        notes = []
        with mock.patch.object(main, "send_draft", lambda d, note="", **k: notes.append(note)):
            main.quick_taps(self.cfg, self.state)
        self.assertIn("13:00 baje nahi gaya", notes[0])
        self.assertEqual(d3["reserved_slot"][0], "2026-12-31")

    def test_unanswered_new_look_of_a_series_day_posts_the_approved_version_on_time(self):
        self.loop()
        d3 = self.day(3)
        old = {"text": "approved words", "scheduled_date": "2026-12-30", "scheduled_time": "13:00", "image": None, "media": None}
        d3["approved_version"] = old
        self.now = self.now.replace(day=30, hour=13, minute=0)
        with mock.patch.object(main, "send_draft") as card:
            main.quick_taps(self.cfg, self.state)
            card.assert_not_called()
        self.assertEqual((d3["status"], self.posted), ("posted", ["approved words\n\n#NextToppers"]))

    def message(self, text):
        self.n += 1
        self.updates.append({"update_id": self.n, "message": {"chat": {"id": 1, "type": "private"}, **({"text": text} if text else {})}})
        main.process_telegram(self.cfg, self.state)

    def test_every_message_is_answered(self):
        act = {"ids": [], "instructions": "", "count": 0, "days": 0, "start_offset": 0, "date": "", "time": ""}
        with mock.patch.object(main.photos, "add_photo", lambda *a: None), \
                mock.patch.object(writer, "parse_command", return_value=[{**act, "action": "list", "date": "2026-12-31"}]) as parse:
            self.message("Cal ke kaun kaun se post hai")
            self.assertIn("Thu 31 Dec", self.sent[-1])
            self.assertNotIn("Wed 30 Dec", self.sent[-1])
            parse.return_value = []
            self.message("asdf")
            self.assertIn("samajh nahi paya", self.sent[-1])
            self.message("")  # a voice message or a sticker
            self.assertIn("sirf text", self.sent[-1])

    def test_message_during_writing_is_acknowledged_once(self):
        self.updates.append({"update_id": 5, "message": {"chat": {"id": 1, "type": "private"}, "text": "hello"}})
        main.quick_taps(self.cfg, self.state)
        main.quick_taps(self.cfg, self.state)
        self.assertEqual(sum("Message mil gaya" in s for s in self.sent), 1)

    def test_broken_connection_while_publishing_never_posts_twice(self):
        self.loop()
        d3 = self.day(3)
        broken = mock.Mock(side_effect=linkedin.MaybePosted("reset"))
        with mock.patch.object(linkedin, "create_post", broken):
            self.loop(f"post_now:{d3['id']}")
            self.now = self.now.replace(hour=19)
            self.loop()
        self.assertEqual((broken.call_count, d3["status"]), (1, "pending"))
        self.assertIn("pakka nahi", " ".join(self.sent))

    def test_only_a_reject_ever_replaces_a_draft(self):
        for _ in range(4):
            self.loop()
        before = [x["id"] for x in main.live_episodes(self.state)]
        for _ in range(5):
            self.loop()
        self.assertEqual([x["id"] for x in main.live_episodes(self.state)], before)

    def test_a_tap_is_answered_without_waiting_for_claude(self):
        self.loop()
        d3 = self.day(3)
        slow = mock.Mock(side_effect=AssertionError("Claude was asked before the tap was answered"))
        with mock.patch.object(writer, "update_learnings", slow), mock.patch.object(main, "series_draft", slow):
            self.tap(f"approve:{d3['id']}")
            main.process_telegram(self.cfg, self.state)
            self.assertEqual(d3["status"], "approved")
            self.tap(f"reject:{d3['id']}")
            main.process_telegram(self.cfg, self.state)
        self.assertEqual((d3["status"], d3["being_replaced"]), ("rejected", True))
        with mock.patch.object(writer, "update_learnings") as learned:
            main.learn_waiting(self.cfg, self.state)
            main.learn_waiting(self.cfg, self.state)
        learned.assert_called_once()

    def test_reject_works_while_another_draft_is_written(self):
        self.loop()
        d3 = self.day(3)
        self.during = [f"reject:{d3['id']}"]
        self.loop()  # writing day 4
        self.assertEqual(d3["status"], "rejected")
        self.loop()
        self.assertEqual([(x["series"]["ep"], x["reserved_slot"][0]) for x in main.live_episodes(self.state)][:2],
                         [(3, "2026-12-30"), (4, "2026-12-31")])

    def test_a_draft_being_changed_cannot_be_approved_or_posted_halfway(self):
        self.loop()
        d3 = self.day(3)
        self.during = [f"approve:{d3['id']}", f"post_now:{d3['id']}"]
        self.loop()  # not busy yet: both count
        self.assertEqual(len(self.posted), 1)
        d4 = self.day(4)
        self.during = [f"post_now:{d4['id']}"]
        main.do_actions(self.cfg, self.state, [{"action": "change", "ids": [d4["id"]], "instructions": "chhota"}], "")
        self.assertEqual((d4["status"], len(self.posted)), ("pending", 1))

    def test_rejected_special_day_is_not_written_twice(self):
        d = {"id": 50, "status": "rejected", "being_replaced": True, "special": "2026-12-31:09:00", "topic": "special_day",
             "subject": "x", "text": "x", "feedback": []}
        self.state["drafts"].append(d)
        with mock.patch.object(main, "new_draft") as new:
            main.make_replacements(self.cfg, self.state)
            new.assert_not_called()
        self.state["drafts"].append({**d, "id": 51, "status": "pending", "being_replaced": False})
        main.make_replacements(self.cfg, self.state)
        self.assertEqual(d["replaced_by"], 51)

    def test_telegram_rides_out_a_short_break(self):
        ok = mock.Mock(status_code=200)
        reset = telegram.requests.ConnectionError("reset")
        with mock.patch.object(telegram.requests, "post", side_effect=[reset, mock.Mock(status_code=502), ok]) as post, \
                mock.patch.object(telegram.time, "sleep"):
            self.assertIs(telegram._request("post", "u"), ok)
        self.assertEqual(post.call_count, 3)


if __name__ == "__main__":
    unittest.main()
