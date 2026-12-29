"""The Telegram chat stays clean: one card per draft, the card shows its state, old cards go, one summary a day.
Run: python -m unittest discover tests"""
import unittest
from datetime import datetime
from unittest import mock
from zoneinfo import ZoneInfo

from agent import main, telegram
from agent.common import load_config


class Chat:
    """A pretend Telegram chat with the rules that matter here."""
    def __init__(self):
        self.msgs, self.last = {}, 100

    def add(self, text="", rows=None, media=False, mine=True):
        self.last += 1
        self.msgs[self.last] = {"text": text, "rows": rows, "media": media, "mine": mine}
        return self.last

    def try_call(self, method, message_id=None, reply_markup=None, caption=None):
        m = self.msgs.get(message_id)
        if not m or not m["mine"]:
            return False, "Bad Request: message can't be edited", 0
        if method == "editMessageCaption":
            if not m["media"]:
                return False, "Bad Request: there is no caption in the message to edit", 0
            m["text"] = caption
            return True, {}, 0
        raise AssertionError(method)

    def set_buttons(self, i, rows):
        m = self.msgs.get(i)
        if not m or not m["mine"] or (m["rows"] or []) == rows:
            return False, "Bad Request: message is not modified", 0
        m["rows"] = rows
        return True, {"text": m["text"]}, 0

    def delete(self, i):
        return self.msgs.pop(i, None) is not None


class CardsTest(unittest.TestCase):
    def setUp(self):
        self.chat, self.cfg = Chat(), load_config()
        self.now = datetime(2026, 12, 29, 19, 40, tzinfo=ZoneInfo("Asia/Kolkata"))
        c = self.chat
        for p in (mock.patch.object(telegram, "try_call", c.try_call), mock.patch.object(telegram, "set_buttons", c.set_buttons),
                  mock.patch.object(telegram, "delete", c.delete), mock.patch.object(telegram, "send_text", c.add),
                  mock.patch.object(telegram, "send_buttons", lambda t, rows: c.add(t, rows)),
                  mock.patch.object(main, "save_state", lambda s: None),
                  mock.patch.object(main, "now_local", lambda cfg: self.now)):
            p.start()
            self.addCleanup(p.stop)

    def draft(self, i, status, **kw):
        return {"id": i, "status": status, "subject": f"s{i}", "text": "text", "scheduled_date": None,
                "cards": [{"title": "part of the post, not of the chat"}], **kw}

    def old_card(self, i):
        pic = self.chat.add(f"Draft #{i}", media=True)
        return pic, self.chat.add(f"note\nDraft #{i} · s{i}\n\ntext", rows=[[("✅ Approve", f"approve:{i}")]])

    def labels(self, mid):
        return [b[0] for row in self.chat.msgs[mid]["rows"] for b in row]

    def test_card_shows_the_state_and_only_one_card_stays(self):
        d = self.draft(5, "pending")
        state = {"drafts": [d]}
        main.send_draft(d)
        first = d["tg_buttons"]
        main.send_draft(d)
        self.assertNotIn(first, self.chat.msgs)
        d.update(status="approved", scheduled_date="2026-12-31", scheduled_time="13:00")
        main.refresh_cards(state)
        self.assertEqual(self.labels(d["tg_buttons"])[0], "✅ Approved · Thu 31 Dec 13:00")
        d.update(status="rejected", being_replaced=True)
        main.refresh_cards(state)
        self.assertEqual(len(self.labels(d["tg_buttons"])), 1)
        d.pop("being_replaced")
        main.refresh_cards(state)
        self.assertEqual(self.chat.msgs, {})

    def test_clean_up_keeps_only_the_newest_card_of_open_drafts(self):
        his = self.chat.add("Draft do", mine=False)
        note = self.chat.add("✅ Scheduled")
        gone, old, posted = self.old_card(1), self.old_card(2), self.old_card(3)
        new, waiting = self.old_card(2), self.old_card(4)
        state = {"drafts": [self.draft(1, "rejected"), self.draft(2, "approved", scheduled_date="2026-12-30", scheduled_time="13:00"),
                            self.draft(3, "posted", posted_at="2026-12-29T18:29+05:30"),
                            self.draft(4, "pending", reserved_slot=["2026-12-31", "09:00"])]}
        for _ in range(60):
            main.clean_old_cards(self.cfg, state)
            main.refresh_cards(state)
        self.assertTrue(all(len(d["cards"]) == 1 and isinstance(d["cards"][0], dict) for d in state["drafts"]))
        self.assertEqual([m for m in self.chat.msgs if m <= waiting[1]], [his, note, *posted, *new, *waiting])
        self.assertEqual(self.labels(new[1])[0], "✅ Approved · Wed 30 Dec 13:00")
        self.assertEqual(self.labels(waiting[1])[0], "✅ Approve")
        self.assertEqual(self.chat.msgs[posted[1]]["rows"], [])
        texts = [m["text"] for i, m in self.chat.msgs.items() if i > waiting[1]]
        self.assertEqual(len(texts), 1)  # the "cleaning" line is gone, one summary is left
        self.assertIn("18:29 s3", texts[0])
        self.assertIn("Wed 30 Dec: 4 post, 1 approved, 3 draft aana baaki", texts[0])
        self.assertIn("13:00 s2 ✅ approved", texts[0])
        self.assertIn("09:00 s4 ⏳", texts[0])

    def test_taps_are_answered_during_the_clean_up(self):
        for i in range(5):
            self.old_card(9)
        state = {"drafts": [self.draft(9, "rejected")]}
        clock = iter(range(0, 1000, 2))
        with mock.patch("time.time", lambda: next(clock)), mock.patch.object(main, "quick_taps") as taps:
            main.clean_old_cards(self.cfg, state)
        self.assertGreater(taps.call_count, 5)

    def test_one_summary_a_day(self):
        state = {"drafts": [], "card_sweep": {"left": 0}}
        main.daily_summary(self.cfg, state)
        self.assertEqual(self.chat.msgs, {})
        p = mock.patch.object(main, "past_time", lambda cfg, t: self.now.strftime("%H:%M") >= t)
        p.start()
        self.addCleanup(p.stop)
        self.now = self.now.replace(hour=21, minute=31)
        main.daily_summary(self.cfg, state)
        main.daily_summary(self.cfg, state)
        self.assertEqual(len(self.chat.msgs), 1)


if __name__ == "__main__":
    unittest.main()
