"""Command cheat sheets for all DevOps tools, twice a week."""
import json
import re
import unittest
from unittest import mock

from agent import bespoke, main, writer
from agent.common import ROOT, load_config

SHEET = {"subject": "Docker sheet", "headline": "Docker by task", "text": "Hook\n\nTry it?\n\n#Docker #DevOps", "pages": [{"title": "Run", "content": "docker ps"}],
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
        pages, _ = bespoke.pages_of((ROOT / d["visual"]["file"]).read_text(encoding="utf-8"))
        self.assertEqual((len(pages), len(re.findall("font:700 28px/36px Mono", pages[0]))), (1, 20))
        with mock.patch.object(writer, "_call", side_effect=[json.dumps(SHEET), '{"passes": true}']), mock.patch.object(main, "fresh_content", lambda *a, **k: None):
            d = main.make_lane_draft(self.cfg, self.state, self.lane, "2027-01-06", "09:00")
        self.assertEqual((d["sheet"], d["lesson"], d["lesson_note"]), (self.lane["tools"][1], SHEET["pages"], ""))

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


if __name__ == "__main__":
    unittest.main()
