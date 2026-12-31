"""Neighbouring series days never arrive in the same medium (Day 4 and Day 5 were both swipe PDFs).
Run: python -m unittest discover tests"""
import unittest

from agent import main
from agent.common import load_config


def day(n, visual, status="pending"):
    fam = visual.split(":")[-1]
    return {"id": n, "status": status, "visual": {"type": "blocks", "family": fam} if ":" in visual else {"type": visual},
            "series": {"name": "S", "ep": n, "total": 33, "pos": n - 1}, "reserved_slot": [f"2027-01-{n:02d}", "13:00"]}


class MediaTest(unittest.TestCase):
    def test_medium(self):
        for v, m in {"quiz": "pdf", "blocks:story_slides": "pdf", "story_slides": "pdf", "gif": "gif", "quiz_gif": "gif",
                     "blocks:animated_tree": "gif", "poll": "poll", "chat": "image", "blocks:notes": "image"}.items():
            self.assertEqual(main.medium(v), m, v)

    def test_quiz_pdf_never_follows_story_slides(self):
        for start in range(len(main.SERIES_VISUALS)):
            state = {"drafts": [day(4, "blocks:story_slides", "approved")], "visual_index_series": start}
            self.assertNotEqual(main.medium(main.next_visual(state, "series", pos=4)), "pdf")

    def test_nothing_new_is_a_pdf(self):  # 31 Dec: "no one read pdf"
        for v in main.SERIES_VISUALS + main.POST_VISUALS + [x for l in load_config()["daily_lanes"] for x in l.get("visuals", [])]:
            self.assertNotEqual(main.medium(v), "pdf", v)

    def test_posts_next_to_each_other_differ(self):
        state, seen = {"drafts": []}, []
        for n in range(1, 29):
            v = main.next_visual(state)
            state["drafts"].append({**day(n, v), "series": None})
            seen.append(main.medium(v))
        self.assertFalse([a for a, b in zip(seen, seen[1:]) if a == b == "gif"])


if __name__ == "__main__":
    unittest.main()
