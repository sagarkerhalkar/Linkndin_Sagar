"""'Change' on a learning-series post must rewrite the SAME episode, never jump to another topic.
Run: python -m unittest discover tests"""
import copy
import unittest

from agent import main, telegram, writer
from agent.common import load_config


class SeriesChangeTest(unittest.TestCase):
    def setUp(self):
        self.cfg = load_config()
        self.calls = []
        self.patches = {
            (telegram, "send_text"): lambda *a, **k: None, (telegram, "send_photo"): lambda *a, **k: None,
            (telegram, "send_buttons"): lambda *a, **k: None, (main, "save_state"): lambda s: None,
            (main, "render"): lambda *a, **k: None, (writer, "update_learnings"): lambda *a: None,
            (writer, "write_series_post"): self.fake_series,
            (writer, "write_post"): lambda *a, **k: self.fail("change on a series post must not call write_post"),
        }
        self.saved = {k: getattr(*k) for k in self.patches}
        for (mod, name), fn in self.patches.items():
            setattr(mod, name, fn)

    def tearDown(self):
        for (mod, name), fn in self.saved.items():
            setattr(mod, name, fn)

    def fake_series(self, name, ep, total, topic, prev, nxt, today, change_request=None, previous=None,
                    style_index=0, avoid_texts=None, visual=None, **k):
        self.avoid = avoid_texts
        self.calls.append((name, ep, topic, change_request))
        return {"subject": f"Day {ep} better", "headline": "h", "subline": "", "points": [], "sources": [],
                "viral_tip": "", "text": f"{name} | Day {ep}\n{topic}"}

    def test_change_keeps_same_episode_and_slot(self):
        d = {"id": 38, "status": "approved", "topic": "devops_tools", "subject": "Navigation", "feedback": [],
             "text": "Linux Shell Scripting from Zero | Day 2 ...", "scheduled_date": "2026-12-15",
             "scheduled_time": "08:00", "series": {"name": "Linux Shell Scripting from Zero", "ep": 2, "total": 10, "pos": 1}}
        state = {"drafts": [d], "series_pos": 2}
        main.change_draft(self.cfg, state, d, "dubara banao, achha nahi laga")
        name, ep, topic, req = self.calls[-1]
        self.assertEqual((name, ep), ("Linux Shell Scripting from Zero", 2))
        self.assertIn("Files and navigation", topic)
        self.assertEqual(d["reserved_slot"], ["2026-12-15", "08:00"])
        self.assertEqual(state["series_pos"], 2)  # series does not move ahead
        self.assertIn("Day 2", d["text"])

    def test_series_order_linux_before_devops(self):
        eps = main.series_episodes(self.cfg)
        names = [e[0] for e in eps]
        self.assertEqual(names[0], "Linux Shell Scripting from Zero")
        last_linux = max(i for i, n in enumerate(names) if n.startswith("Linux"))
        first_devops = min(i for i, n in enumerate(names) if n.startswith("DevOps"))
        self.assertLess(last_linux, first_devops)


if __name__ == "__main__":
    unittest.main()


class ApproveMessageTest(unittest.TestCase):
    def test_approve_rejected_points_to_new_version(self):
        cfg = load_config()
        sent = []
        saved = (telegram.send_text, telegram.send_buttons, telegram.send_photo, main.save_state)
        telegram.send_text = lambda t, *a, **k: sent.append(t)
        telegram.send_buttons = lambda t, *a, **k: sent.append(t)
        telegram.send_photo = lambda *a, **k: None
        main.save_state = lambda s: None
        try:
            old = {"id": 38, "status": "rejected", "subject": "Old", "replaced_by": 39, "feedback": []}
            new = {"id": 39, "status": "pending", "subject": "New", "feedback": [], "text": "t", "image": None,
                   "reserved_slot": ["2099-12-15", "08:00"],
                   "series": {"name": "Linux Shell Scripting from Zero", "ep": 2, "total": 10, "pos": 1}}
            state = {"drafts": [old, new]}
            main.do_actions(cfg, state, [{"action": "approve", "ids": [38], "instructions": "", "count": 0, "days": 0,
                                          "start_offset": 0, "date": "", "time": ""}], "")
            self.assertTrue(any("approve 39" in m for m in sent))
            saved_ul = writer.update_learnings
            writer.update_learnings = lambda *a: None
            main.photos.feedback = lambda *a, **k: None
            main.do_actions(cfg, state, [{"action": "approve", "ids": [39], "instructions": "", "count": 0, "days": 0,
                                          "start_offset": 0, "date": "", "time": ""}], "")
            writer.update_learnings = saved_ul
            self.assertEqual((new["scheduled_date"], new["scheduled_time"]), ("2099-12-15", "08:00"))
            self.assertIn("Linux Shell Scripting Day 2", sent[-1])
        finally:
            telegram.send_text, telegram.send_buttons, telegram.send_photo, main.save_state = saved


class RejectVariesTest(unittest.TestCase):
    def test_rewrite_gets_old_versions_and_new_style(self):
        cfg = load_config()
        seen = []

        def fake(name, ep, total, topic, prev, nxt, today, change_request=None, previous=None, style_index=0,
                 avoid_texts=None, visual=None, **k):
            seen.append((style_index, list(avoid_texts or [])))
            # first attempt copies an old version, second is new
            text = (avoid_texts or ["x"])[0] if len(seen) == 1 else "Completely different post about namei and x bits"
            return {"subject": "s", "headline": "h", "subline": "", "points": [], "sources": [], "viral_tip": "",
                    "text": text}
        saved = writer.write_series_post
        writer.write_series_post = fake
        try:
            state = {"drafts": [
                {"id": 38, "status": "rejected", "text": "Old version one about keycards and rooms",
                 "series": {"name": "Linux Shell Scripting from Zero", "ep": 2, "total": 10, "pos": 1}}]}
            data = main.write_episode(cfg, state, 1, change_request="same hai, badlo",
                                      current_text="Old version two about keycards")
            self.assertEqual(len(seen), 2)  # retried because the first was a copy
            self.assertIn("Old version one about keycards and rooms", seen[0][1])
            self.assertNotEqual(seen[0][0], seen[1][0])  # different style on retry
            self.assertIn("namei", data["text"])
        finally:
            writer.write_series_post = saved


class SeriesDayTrackingTest(unittest.TestCase):
    """Day 4 posted while another Day 4 copy was still approved -> next must be Day 5, the copy retired."""

    def test_next_day_after_posted_day4(self):
        cfg = load_config()
        made = []
        saved = (main.series_draft, main.save_state, telegram.send_text, telegram.send_buttons, telegram.send_photo)
        main.series_draft = lambda cfg, state, pos=None, slot=None: made.append(pos)
        main.save_state = lambda s: None
        telegram.send_text = telegram.send_buttons = telegram.send_photo = lambda *a, **k: None
        try:
            S = lambda ep: {"name": "Linux Shell Scripting from Zero", "ep": ep, "total": 10, "pos": ep - 1}
            state = {"drafts": [
                {"id": 44, "status": "posted", "series": S(3), "posted_at": "2026-12-16T11:00+05:30"},
                {"id": 46, "status": "approved", "series": S(4), "scheduled_date": "2026-12-19", "scheduled_time": "15:00"},
                {"id": 47, "status": "posted", "series": S(4), "posted_at": "2026-12-17T11:00+05:30"},
            ]}
            self.assertEqual(main.series_next_pos(state), 4)  # pos 4 = Day 5
            main.ensure_next_series(cfg, state)
            self.assertEqual(state["drafts"][1]["status"], "rejected")  # duplicate Day 4 never posts
            self.assertEqual(made, [4])
            made.clear()
            main.do_actions(cfg, state, [{"action": "series", "ids": [], "instructions": "", "count": 1, "days": 0,
                                          "start_offset": 0, "date": "", "time": ""}], "give me day 5 post")
            self.assertEqual(made, [4])
        finally:
            main.series_draft, main.save_state, telegram.send_text, telegram.send_buttons, telegram.send_photo = saved
