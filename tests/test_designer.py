"""Every post gets a new drawing; nothing used before comes back; an old post is deleted only after the new one is out.
Run: python -m unittest discover tests"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image

from agent import bespoke, designer, main, writer
from agent.common import load_config


def answer(obj, colour, pages=1, photo="headshot"):
    page = f"<p style='background:{colour}'>Sagar Kerhalkar</p><img src='{{{{{photo}}}}}' style='width:300px'>"
    return f'<meta_json>{json.dumps({"object": obj, "photo": "headshot", "idea": 0})}</meta_json><design>{"<!--page-->".join([page] * pages)}</design>'


class DesignerTest(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        t = Path(self.t.name)
        self.p = [mock.patch.object(designer, "RECORD", t / "r.json"), mock.patch.object(designer, "STOCK", t / "s.json"),
                  mock.patch.object(designer, "ideas", lambda *a: json.loads((t / "s.json").read_text())),
                  mock.patch.object(bespoke, "draw", self.draw)]
        for p in self.p:
            p.start()
        designer._save(t / "s.json", [{"object": "a map", "inspired_by": "https://x"}, {"object": "a jar"}])

    def tearDown(self):
        for p in self.p:
            p.stop()
        self.t.cleanup()

    def draw(self, source, name):
        bespoke.pages_of(source)
        c = source.split("background:")[1].split("'")[0]
        return [Image.new("RGB", (108, 135), c) for _ in source.split("<!--page-->")]

    def run_design(self, answers, i=1, kind="image"):
        with mock.patch.object(designer, "_ask", side_effect=answers) as ask:
            v = designer.design({"id": i, "text": "t", "subject": "s"}, kind, [], "2027-01-01", "Sagar Kerhalkar")
        return v, ask

    def test_used_designs_never_come_back(self):
        ok = '{"score": 9, "fix": ""}'
        v, _ = self.run_design([answer("a map", "red"), ok])
        self.assertEqual((v["type"], v["object"], v["inspired_by"]), ("bespoke", "a map", "https://x"))
        self.assertEqual([i["object"] for i in designer._load(designer.STOCK)], ["a jar"])  # an idea is used once
        # same object in other colours, then another object in the same colours: both are drawn again
        v, ask = self.run_design([answer("A map", "blue"), answer("a boat", "red", photo="photo-051"),
                                    answer("a boat", "blue", photo="photo-051"), ok], i=2)
        self.assertEqual((v["object"], ask.call_count), ("a boat", 4))
        self.assertEqual([r["object"] for r in designer._load(designer.RECORD)], ["a map", "a boat"])

    def test_weak_or_broken_drawings_are_corrected_or_refused(self):
        v, ask = self.run_design(["nonsense", answer("x", "red", 2), answer("x", "red"), '{"score": 5, "fix": "bigger"}',
                                  answer("x", "red"), '{"score": 9, "fix": ""}'])
        self.assertEqual(ask.call_count, 6)
        with self.assertRaises(RuntimeError):
            self.run_design([answer("y", "blue"), '{"score": 4, "fix": "ugly"}'] * 4, i=3)

    def test_a_wrong_fact_is_corrected_in_the_text_not_in_the_picture(self):
        fact = '{"score": 6, "fix": "bigger", "post_fact": {"wrong": "Anyone can read any file.", "right": "Anyone can read its first lines."}}'
        for i, wish, text in ((1, "", "Hook. Anyone can read its first lines. #X"), (2, "other photo", "Hook. Anyone can read any file. #X")):
            drawn = answer("xy"[i - 1], ("red", "blue")[i - 1], photo=("headshot", "photo-051")[i - 1])
            d = {"id": i, "text": "Hook. Anyone can read any file. #X", "subject": "s"}
            with mock.patch.object(designer, "_ask", side_effect=[drawn, fact, drawn, '{"score": 9, "fix": "", "post_fact": null}']) as ask:
                designer.design(d, "image", [], "2027-01-01", "Sagar Kerhalkar", wish)
            self.assertEqual(d["text"], text)  # a text he has seen is never changed silently
            self.assertIn("Anyone can read any file.", designer.fact_line(d))
            self.assertEqual("The post now says" in ask.call_args_list[2][0][0], not wish)
            d["text"] = "He changed it."
            self.assertEqual(designer.fact_line(d), "")

    def test_post_never_waits_for_its_picture(self):
        d = {"id": 9, "text": "t", "subject": "s", "status": "pending", "visual": {"type": "bespoke", "kind": "image"}}
        with mock.patch.object(designer, "design", side_effect=RuntimeError("no")), \
                mock.patch.object(writer, "_call", return_value='{"headline": "h", "line": "l"}'):
            main.fresh_design(load_config(), d, {"drafts": [d]})
        self.assertEqual(d["visual"]["type"], "look")
        done = {**d, "visual": {"type": "bespoke", "html": "x"}}
        with mock.patch.object(designer, "design") as f:
            main.fresh_design(load_config(), done, {"drafts": [done]})
            f.assert_not_called()  # a finished drawing is only redrawn when he asks


class RenewTest(unittest.TestCase):
    def test_old_post_is_deleted_only_after_the_new_one_is_out(self):
        cfg = load_config()
        old = {"id": 1, "status": "posted", "posted_urn": "urn:old", "posted_at": "2026-12-31T09:00+05:30", "text": "same", "subject": "s",
               "topic": "cloud", "series": {"ep": 5, "pos": 4}}
        state = {"drafts": [old], "next_id": 2}
        with mock.patch.object(main, "save_state"), mock.patch.object(main, "render"), mock.patch.object(main, "send_draft"), \
                mock.patch.object(main.telegram, "send_text"), mock.patch.object(main.linkedin, "delete_post") as delete:
            d = main.renew_posted(cfg, state, old, ["2027-01-02", "20:00"])
            self.assertEqual((d["status"], d["text"], d.get("series")), ("pending", "same", None))
            main.finish_renewals(cfg, state)
            delete.assert_not_called()
            d["status"], d["being_replaced"] = "rejected", True  # Reject: the old post stays, another picture comes
            main.make_replacements(cfg, state)
            delete.assert_not_called()
            e = state["drafts"][-1]
            self.assertEqual((e["renews"], e["visual"]["kind"], e["status"]), (1, "moving", "pending"))
            e["status"], e["posted_urn"] = "posted", "urn:new"
            delete.side_effect = RuntimeError("busy")
            main.finish_renewals(cfg, state)
            self.assertEqual(old["posted_urn"], "urn:old")
            delete.side_effect, e["delete_after"] = None, ""
            main.finish_renewals(cfg, state)
            delete.assert_called_with("urn:old")
            self.assertEqual((old["posted_urn"], old["status"], e["status"]), ("urn:new", "posted", "renewed"))
            main.finish_renewals(cfg, state)
            self.assertEqual(delete.call_count, 2)

    def test_new_versions_come_one_day_before_not_all_at_once(self):
        from datetime import datetime
        cfg = load_config()
        state = {"drafts": [{"id": i, "status": "posted", "posted_urn": f"u{i}"} for i in (1, 2, 3)],
                 "renew_plan": [{"id": 1, "slot": ["2026-12-31", "20:00"]}, {"id": 2, "slot": ["2027-01-02", "20:00"]}, {"id": 3, "slot": ["2027-01-03", "20:00"]}]}
        sent = []
        with mock.patch.object(main, "save_state"), mock.patch.object(main, "renew_posted", lambda c, s, old, slot, v, text: sent.append((old["id"], slot[0]))):
            for at, want in (("2026-12-31T16:30", [(1, "2026-12-31")]), ("2027-01-01T16:59", [(1, "2026-12-31")]),
                             ("2027-01-01T17:01", [(1, "2026-12-31"), (2, "2027-01-02")])):
                with mock.patch.object(main, "now_local", return_value=datetime.fromisoformat(at + ":00+05:30")):
                    main.send_renewals(cfg, state)
                self.assertEqual(sent, want)
        self.assertEqual([x["id"] for x in state["renew_plan"]], [3])

    def test_refused_duplicate_loses_nothing(self):
        cfg = load_config()
        old = {"id": 1, "status": "posted", "posted_urn": "urn:old", "text": "same", "subject": "s"}
        d = {"id": 2, "renews": 1, "status": "approved", "scheduled_date": "2020-01-01", "scheduled_time": "20:00", "text": "same", "subject": "s"}
        state = {"drafts": [old, d]}
        reply = mock.Mock(status_code=422, text="Content is a duplicate of urn:li:share:1")
        with mock.patch.object(main, "save_state"), mock.patch.object(main.telegram, "send_text") as say, mock.patch.object(main.linkedin, "delete_post") as delete, \
                mock.patch.object(main.linkedin, "person_urn", return_value="p"), mock.patch.object(main.linkedin, "_headers", return_value={}), \
                mock.patch.object(main.linkedin.requests, "post", return_value=reply):
            main.publish_due(cfg, state)
            main.publish_due(cfg, state)
            main.finish_renewals(cfg, state)
        delete.assert_not_called()
        self.assertEqual((d["status"], old["posted_urn"], say.call_count), ("pending", "urn:old", 1))


if __name__ == "__main__":
    unittest.main()
