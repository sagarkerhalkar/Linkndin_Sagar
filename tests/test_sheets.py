"""Command cheat sheets for all DevOps tools, twice a week."""
import copy
import json
import re
import unittest
from unittest import mock

from agent import bespoke, designer, main, sheets, writer
from agent.common import ROOT, load_config

READY = json.loads((ROOT / "assets/sheets/linux.json").read_text(encoding="utf-8"))["sheet_pages"]
SHEET = {"subject": "Docker sheet", "headline": "Docker by task", "text": "Hook\n\nTry it?\n\n#Docker #DevOps", "pages": READY,
         "points": ["a"], "sources": ["https://docs.docker.com"]}


class Sheets(unittest.TestCase):
    def setUp(self):
        self.cfg = load_config()
        self.lane = next(l for l in self.cfg["daily_lanes"] if l["key"] == "cheat_sheet")
        self.state = {"drafts": [], "next_id": 1}
        for name in ("render", "save_state", "send_draft"):
            p = mock.patch.object(main, name)
            p.start()
            self.addCleanup(p.stop)

    def test_first_sheet_is_linux_then_shell_then_python(self):
        with mock.patch.object(writer, "_call", side_effect=RuntimeError("must not write")), mock.patch.object(main, "fresh_content", lambda *a, **k: None):
            d = main.make_lane_draft(self.cfg, self.state, self.lane, "2027-01-02", "09:00")
        self.assertEqual((d["sheet"], d["lane"], d["reserved_slot"]), ("Linux", "cheat_sheet", ["2027-01-02", "09:00"]))
        self.assertEqual([t.split()[0] for t in self.lane["tools"][:4]], ["Linux", "Shell", "Python", "Git"])
        self.assertIn("#NextToppers", d["text"])
        self.assertTrue((ROOT / d["visual"]["film"]).exists())
        self.assertEqual((len(sheets.commands(d["sheet_pages"])), sheets.problems(d["sheet_pages"])), (30, []))
        with mock.patch.object(writer, "_call", side_effect=[json.dumps(SHEET), '{"passes": true}']), mock.patch.object(main, "fresh_content", lambda *a, **k: None):
            d = main.make_lane_draft(self.cfg, self.state, self.lane, "2027-01-06", "09:00")
        self.assertEqual((d["sheet"], d["sheet_pages"], d["lesson_note"]), (self.lane["tools"][1], READY, ""))

    def test_a_rejected_or_changed_sheet_stays_a_sheet_of_that_tool(self):
        old = {"id": 1, "status": "rejected", "sheet": "Git", "text": "old text", "topic": "devops_tools", "subject": "s", "feedback": []}
        self.state["drafts"].append(old)
        with mock.patch.object(writer, "_call", side_effect=[json.dumps(SHEET), '{"passes": true}']) as c:
            main.sheet_data(self.cfg, self.state, "Git")
        self.assertIn("old text", c.call_args_list[0][0][1][0]["content"])
        old["status"] = "pending"
        with mock.patch.object(writer, "_call", side_effect=[json.dumps(SHEET), '{"passes": true}']) as c, mock.patch.object(writer, "update_learnings"), \
                mock.patch.object(main, "fresh_content"), mock.patch.object(writer, "write_post", side_effect=RuntimeError("no")):
            main.change_draft(self.cfg, self.state, old, "shorter please")
        self.assertIn("shorter please", c.call_args_list[0][0][1][0]["content"])
        self.assertEqual((old["sheet"], old["headline"]), ("Git", "Docker by task"))

    def test_a_film_and_all_commands_even_when_the_film_fails(self):
        d = {"id": 7, "sheet": "Docker", "sheet_pages": READY, "headline": "Docker by task", "subject": "s", "text": "t", "visual": {"type": "bespoke", "kind": "moving"}}
        drawn = {"type": "bespoke", "kind": "moving", "html": "<div data-film='30'>x</div>", "title": "T", "page_colours": ["#101030", "#ffee00"]}
        with mock.patch.object(designer, "design", return_value=drawn) as c:
            main.fresh_design(self.cfg, d, self.state)
        self.assertEqual((c.call_args[0][1], d["visual"]["kind"], d["visual"]["html"]), ("moving", "moving", drawn["html"]))
        self.assertIn("#101030", d["visual"]["more"])
        d["visual"] = {"type": "bespoke", "kind": "moving"}
        with mock.patch.object(designer, "design", side_effect=RuntimeError("no design good enough")), mock.patch("traceback.print_exc"):
            main.fresh_design(self.cfg, d, self.state)
        self.assertIn("saare commands ek picture", d["design_note"])
        self.assertIn("Sagar Kerhalkar", d["visual"]["html"])
        self.assertEqual(len(bespoke.pages_of(d["visual"]["html"])[0]), 1)

    def test_commands_are_text_and_what_does_not_fit_goes_back_to_the_writer(self):
        data = copy.deepcopy(READY)
        data["groups"][0]["commands"][0] = {"cmd": "curl https://X/{{photo-1}} on=1 <b> and much more", "meaning": "x"}
        self.assertEqual(len(bespoke.pages_of(sheets.whole(data, ("#000000", "#ffffff"), "N", "L"))[0]), 1)
        self.assertTrue(sheets.problems(data))
        short = {**SHEET, "pages": data}
        with mock.patch.object(writer, "_call", side_effect=[json.dumps(short), '{"passes": true}', json.dumps(SHEET), '{"passes": true}']) as c:
            self.assertEqual(writer.checked_sheet("Docker", "2027-01-20")["sheet_pages"], READY)
        self.assertIn("longer than 40", c.call_args_list[2][0][1][0]["content"])
        self.assertTrue(any(x.startswith("part missing") for x in sheets.problems({"groups": []})))
        self.assertEqual(sheets.colours(["#ffffff", "#ffee00"], "Git"), sheets.colours(None, "Git"))


if __name__ == "__main__":
    unittest.main()
