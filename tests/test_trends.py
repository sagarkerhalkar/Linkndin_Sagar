"""The daily trend check feeds the news post, and the agent learns from public numbers without inventing views.
Run: python -m unittest discover tests"""
import json
import unittest
from datetime import datetime
from unittest import mock
from zoneinfo import ZoneInfo

from agent import main, writer
from agent.common import load_config


def trend(area, score, **kw):
    return {"area": area, "story": f"{area} story", "why": "w", "angle": "a", "date": "2026-12-29",
            "source": "https://example.com/x", "score": score, **kw}


class TrendsTest(unittest.TestCase):
    def setUp(self):
        self.cfg = load_config()
        writer.init(self.cfg)
        self.at("2026-12-29T09:00")
        self.made = []
        self.state = {"drafts": [], "next_id": 1}
        for obj, name, fn in ((main, "now_local", lambda cfg: self.now), (main, "save_state", lambda s: None),
                              (main, "new_draft", self.fake_new)):
            p = mock.patch.object(obj, name, fn)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch("agent.common.now_local", lambda cfg: self.now)
        p.start()
        self.addCleanup(p.stop)
        self.news = next(l for l in self.cfg["daily_lanes"] if l["key"] == "it_news")

    def at(self, t):
        self.now = datetime.fromisoformat(t).replace(tzinfo=ZoneInfo("Asia/Kolkata"))

    def fake_new(self, cfg, state, topic=None, slot=None, lane=None, note=""):
        d = {"id": state["next_id"], "status": "pending", "topic": topic["key"], "lane": lane, "subject": "s",
             "reserved_slot": list(slot), "brief": topic["brief"], "note": note}
        state["next_id"] += 1
        state["drafts"].append(d)
        self.made.append(d)
        return d

    def test_every_configured_area_is_a_real_topic(self):
        keys = {t["key"] for t in self.cfg["topics"]}
        self.assertLessEqual({a["key"] for a in self.cfg["trend_areas"]}, keys)
        self.assertLessEqual(set(self.news["topics"]), keys)

    def test_find_trends_drops_unsourced_and_unknown_areas(self):
        items = [trend("cloud", 4), trend("ai_agents", 9), trend("cloud", 10, source=""), trend("cooking", 10)]
        with mock.patch.object(writer, "_call", lambda *a, **k: json.dumps({"trends": items})):
            got = writer.find_trends("2026-12-29", self.cfg["trend_areas"], [], "")
        self.assertEqual([(t["area"], t["score"]) for t in got], [("ai_agents", 9), ("cloud", 4)])

    def test_checks_once_a_day_and_stops_after_three_failures(self):
        calls = []
        with mock.patch.object(writer, "find_trends", lambda *a: calls.append(1) or []):
            main.ensure_trends(self.cfg, self.state)
            main.ensure_trends(self.cfg, self.state)
        self.assertEqual(len(calls), 1)
        self.at("2026-12-30T09:00")
        boom = mock.Mock(side_effect=ValueError("bad json"))
        with mock.patch.object(writer, "find_trends", boom):
            for _ in range(5):
                try:
                    main.ensure_trends(self.cfg, self.state)
                except ValueError:
                    pass
        self.assertEqual(boom.call_count, 3)

    def test_news_uses_strongest_unused_story_then_falls_back(self):
        self.state["trends"] = {"date": "2026-12-29", "items": [trend("ai_agents", 9), trend("cloud", 7)]}
        for _ in range(3):
            main.make_lane_draft(self.cfg, self.state, self.news, "2026-12-29", "18:00")
        self.assertEqual([d["topic"] for d in self.made][:2], ["ai_agents", "cloud"])
        self.assertIn("https://example.com/x", self.made[0]["brief"])
        self.assertIn("🔥", self.made[0]["note"])
        self.assertEqual(self.made[2]["topic"], self.news["topics"][2])
        self.assertNotIn("TRENDING NOW", self.made[2]["brief"])

    def test_story_is_kept_when_claude_is_unavailable(self):
        self.state["trends"] = {"date": "2026-12-29", "items": [trend("cloud", 7)]}
        with mock.patch.object(main, "new_draft", mock.Mock(side_effect=writer.ClaudeUnavailable("x"))):
            main.make_lane_draft(self.cfg, self.state, self.news, "2026-12-29", "18:00")
        self.assertNotIn("used", self.state["trends"]["items"][0])

    def test_old_trends_are_not_used(self):
        self.state["trends"] = {"date": "2026-12-26", "items": [trend("cloud", 7)]}
        self.assertIsNone(main.pick_trend(self.cfg, self.state, ["cloud"]))

    def test_all_of_tomorrows_posts_are_written_the_evening_before(self):
        lanes = lambda: [(d["lane"], d["reserved_slot"][0]) for d in self.made]
        self.at("2026-12-29T16:30")
        main.ensure_daily_lanes(self.cfg, self.state)
        self.assertNotIn(("it_news", "2026-12-30"), lanes())
        self.at("2026-12-29T17:30")
        main.ensure_daily_lanes(self.cfg, self.state)
        self.assertIn(("it_news", "2026-12-30"), lanes())
        self.assertIn(("it_leadership", "2026-12-30"), lanes())
        self.assertEqual(len(lanes()), len(set(lanes())))

    def test_at_least_every_second_post_is_involving_and_formats_do_not_repeat(self):
        state, seen = {"drafts": []}, []
        for i in range(40):
            series = i % 3 == 1
            v = main.next_visual(state, "series" if series else "post")
            kind, _, fam = v.partition(":")
            state["drafts"].append({"id": i, "status": "posted", "visual": {"type": kind, "family": fam or None},
                                    "scheduled_date": f"2026-{i // 28 + 1:02d}-{i % 28 + 1:02d}",
                                    **({"series": {"ep": i}} if series else {})})
            seen.append((series, main.visual_family(v)))
        for kind in (True, False):
            mine = [f in main.INVOLVING for s, f in seen if s == kind]
            self.assertTrue(all(a or b for a, b in zip(mine, mine[1:])), seen)
        fams = [f for _, f in seen]  # every drawing is new, so a form may come back, but not twice in a row unless it is a still
        # (a learning day is always a film since 31 Dec 2026, whatever came before it)
        self.assertTrue(all(a != b or a == "image" or seen[i + 1][0] for i, (a, b) in enumerate(zip(fams, fams[1:]))), fams)
        self.assertTrue(all(f != "poll" or f not in fams[max(0, i - 6):i] for i, f in enumerate(fams)), fams)

    def test_learns_from_public_numbers_with_views_unknown(self):
        d = {"id": 7, "status": "posted", "topic": "nexttoppers", "text": "hook\nbody #X", "subject": "s"}
        with mock.patch.object(main, "PUBLIC_STATS") as f:
            f.read_text.return_value = json.dumps({"posts": {"7": {"reactions": 12, "comments": 0}}})
            text = main.performance_summary({"drafts": [d]})
            self.assertIn("unknown views, 12 reactions", text)
            self.assertEqual(len(main.stats_rows({"drafts": [d]})), 1)
            d["stats"] = {"impressions": 900, "reactions": 13, "comments": 1}
            self.assertIn("900 views, 13 reactions", main.performance_summary({"drafts": [d]}))
        self.assertNotIn("public", json.dumps(d))


if __name__ == "__main__":
    unittest.main()
