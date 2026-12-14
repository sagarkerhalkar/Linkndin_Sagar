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

    def fake_series(self, name, ep, total, topic, prev, nxt, today, change_request=None, previous=None):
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
