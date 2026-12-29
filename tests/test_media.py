"""Neighbouring series days never arrive in the same medium (Day 4 and Day 5 were both swipe PDFs).
Run: python -m unittest discover tests"""
import unittest

from agent import main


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

    def test_rewritten_day_differs_from_both_sides(self):
        for start in range(len(main.SERIES_VISUALS)):
            state = {"drafts": [day(4, "blocks:story_slides"), day(5, "quiz"), day(6, "gif")], "visual_index_series": start}
            v = main.next_visual(state, "series", exclude_id=5, pos=4)
            self.assertNotIn(main.medium(v), ("pdf", "gif"))

    def test_long_runs_keep_neighbours_apart(self):
        for start in range(len(main.SERIES_VISUALS)):
            state, seen = {"drafts": [], "visual_index_series": start}, []
            for n in range(1, 29):
                v = main.next_visual(state, "series", pos=n - 1)
                state["drafts"].append(day(n, v))
                seen.append(v)
            for a, b in zip(seen, seen[1:]):
                self.assertNotEqual(main.visual_family(a), main.visual_family(b))
                self.assertFalse(main.medium(a) == main.medium(b) != "image", (a, b))


if __name__ == "__main__":
    unittest.main()
