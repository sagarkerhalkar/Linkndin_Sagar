"""When Claude refuses the token, drafting pauses but approvals and scheduled posts must keep working.
Run: python -m unittest discover tests"""
import json
import os
import subprocess
import tempfile
import time
import unittest
from datetime import timedelta
from pathlib import Path
from unittest import mock

from agent import content, linkedin, main, telegram, writer
from agent.common import load_config, now_local

REFUSED = ("Claude Code can't use your Claude subscription, usually because your plan has ended or a payment is past "
           "due · Pay or renew at https://claude.ai/settings/billing")


def reply(result, is_error):
    return subprocess.CompletedProcess([], int(is_error), json.dumps({"is_error": is_error, "result": result}), "")


class ClaudeUnavailableTest(unittest.TestCase):
    def setUp(self):
        self.cfg = load_config()
        self.now = now_local(self.cfg)
        self.sent, self.updates, self.posted = [], [], []
        yesterday = (self.now - timedelta(days=1)).isoformat(timespec="minutes")
        self.state = {
            "telegram_offset": 0, "telegram_chat_id": "1", "next_id": 4, "topic_index": 0,
            "leader_cards_v2": True, "hashtags_v2": True,
            "drafts": [
                {"id": 1, "status": "posted", "topic": "devops_tools", "subject": "Day 1", "text": "x", "feedback": [],
                 "posted_at": yesterday, "analysis_done": ["first"], "stats_asked": True, "scheduled_date": yesterday[:10],
                 "series": {"name": "Linux Shell Scripting from Zero", "ep": 1, "total": 10, "pos": 0}},
                {"id": 2, "status": "approved", "topic": "cloud", "subject": "Due", "text": "due post", "feedback": [],
                 "scheduled_date": yesterday[:10], "scheduled_time": "09:00"},
                {"id": 3, "status": "pending", "topic": "cloud", "subject": "Waiting", "text": "y", "feedback": [],
                 "scheduled_date": None}]}
        writer._blocked.update(until=0.0, kind="", ok=False)
        main.RETRY_AT.clear()
        self.claude = mock.Mock(return_value=reply(REFUSED, True))
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = {"CLAUDE_CODE_OAUTH_TOKEN": "t", "TELEGRAM_BOT_TOKEN": "t", "TELEGRAM_CHAT_ID": ""}
        for p in (mock.patch.dict(os.environ, env),
                  mock.patch.object(writer.subprocess, "run", self.claude),
                  mock.patch.object(content, "HIST", Path(tmp.name) / "history.json"),
                  mock.patch.object(main, "load_state", lambda: self.state),
                  mock.patch.object(main, "save_state", lambda s: None),
                  mock.patch.object(main, "render", lambda *a, **k: None),
                  mock.patch.object(main, "send_draft", lambda *a, **k: None),
                  mock.patch.object(main, "cleanup_old", mock.Mock(__name__="cleanup_old")),
                  mock.patch.object(main, "collect_stats", mock.Mock(__name__="collect_stats")),
                  mock.patch.object(main, "remind", mock.Mock(__name__="remind")),
                  mock.patch.object(telegram, "log", lambda *a: None),
                  mock.patch.object(telegram, "answer_button", lambda *a: None),
                  mock.patch.object(telegram, "send_text", self.sent.append),
                  mock.patch.object(telegram, "get_updates", lambda o: [self.updates.pop(0)] if self.updates else []),
                  mock.patch.object(linkedin, "create_post", lambda text, *a, **k: self.posted.append(text) or "urn")):
            p.start()
            self.addCleanup(p.stop)

    def say(self, text):
        self.updates.append({"update_id": self.state["telegram_offset"] + 1, "message": {"chat": {"id": 1, "type": "private"}, "text": text}})

    def draft(self, i):
        return main.find_draft(self.state, i)

    def test_run_survives_and_publishes_approved_post(self):
        main.run()
        self.assertEqual(self.posted, ["due post\n\n#NextToppers"])
        self.assertEqual(self.draft(2)["status"], "posted")

    def test_background_work_does_not_hammer_claude_and_alerts_once(self):
        main.run()
        calls = self.claude.call_count
        self.assertGreater(calls, 0)
        for _ in range(5):
            main.run()
        self.assertEqual(self.claude.call_count, calls)
        self.assertEqual(self.sent.count(main.AI_DOWN_TEXT["account"]), 1)
        self.assertFalse(any(self.state.get("lane_done", {}).values()))  # today's lanes are still owed

    def test_approve_button_and_typed_approve_work(self):
        for how in ("button", "text"):
            with self.subTest(how):
                self.draft(3).update(status="pending", scheduled_date=None)
                if how == "button":
                    self.updates.append({"update_id": self.state["telegram_offset"] + 1, "callback_query": {"id": "c", "from": {"id": 1}, "data": "approve:3"}})
                else:
                    self.say("Approve 3")
                telegram.CHAT["id"] = "1"
                main.process_telegram(self.cfg, self.state)
                self.assertEqual(self.draft(3)["status"], "approved")
                self.assertFalse([s for s in self.sent if "Error" in s])

    def test_reject_stands_and_explains_missing_new_draft(self):
        self.updates.append({"update_id": self.state["telegram_offset"] + 1, "callback_query": {"id": "c", "from": {"id": 1}, "data": "reject:3"}})
        telegram.CHAT["id"] = "1"
        main.process_telegram(self.cfg, self.state)
        self.assertEqual(self.draft(3)["status"], "rejected")
        for _ in range(2):
            main.step(main.make_replacements, self.cfg, self.state)
        self.assertEqual(self.sent.count(main.AI_DOWN_TEXT["account"]), 1)
        self.assertTrue(self.draft(3)["being_replaced"])  # written as soon as Claude is back

    def test_unclear_text_is_never_taken_as_approval(self):
        for text in ("approve mat karo", "3 approve nahi", "draft do", "approve 3 kal"):
            self.assertEqual(main.simple_command(text, 3), [])

    def test_recovery_is_announced(self):
        main.run()
        writer._blocked["until"] = 0.0
        self.claude.return_value = reply("ok", False)
        writer._call("s", [{"role": "user", "content": "hi"}])
        main.report_ai_status(self.cfg, self.state)
        self.assertIn("wapas chal raha hai", self.sent[-1])
        self.assertNotIn("ai_down_alert", self.state)

    def test_token_pasted_with_line_breaks_is_repaired(self):
        self.claude.return_value = reply("ok", False)
        for raw in ("sk-ant-oat01-abc_\n  DEF-9 \n", 'CLAUDE_CODE_OAUTH_TOKEN="sk-ant-oat01-abc_DEF-9"'):
            with mock.patch.dict(os.environ, {"CLAUDE_CODE_OAUTH_TOKEN": raw}):
                writer._call("s", [{"role": "user", "content": "hi"}])
                self.assertNotIn("abc", writer.token_shape())
            self.assertEqual(self.claude.call_args.kwargs["env"]["CLAUDE_CODE_OAUTH_TOKEN"], "sk-ant-oat01-abc_DEF-9")

    def tap(self, data, n=1):
        self.updates.append({"update_id": n, "callback_query": {"id": "c", "from": {"id": 1}, "data": data}})

    def test_post_now_works_while_a_draft_is_being_written_and_posts_once(self):
        self.draft(2)["status"] = "rejected"
        telegram.CHAT["id"] = "1"
        posted_during_draft = []

        def slow_claude(*a, **k):
            time.sleep(4)
            posted_during_draft.append(list(self.posted))
            return reply("ok", False)
        self.claude.side_effect = slow_claude

        def write_draft(cfg, state):
            self.tap("post_now:3", 1)
            self.tap("post_now:3", 2)
            writer._call("s", [{"role": "user", "content": "write"}])
        main.step(write_draft, self.cfg, self.state, needs_ai=True)
        self.assertEqual(posted_during_draft[0], ["y\n\n#NextToppers"])
        main.process_telegram(self.cfg, self.state)
        self.assertEqual(self.posted, ["y\n\n#NextToppers"])
        self.assertIn("pehle hi", " ".join(self.sent))
        self.assertIsNone(writer.WHILE_WAITING["fn"])

    def test_other_messages_wait_for_the_draft_to_finish(self):
        self.draft(2)["status"] = "rejected"
        telegram.CHAT["id"] = "1"
        self.say("list")
        main.quick_taps(self.cfg, self.state)
        self.assertEqual(self.state["telegram_offset"], 0)

    def test_post_now_on_a_later_series_day_asks_for_the_earlier_one(self):
        for i, pos in ((4, 1), (5, 2)):
            self.state["drafts"].append({"id": i, "status": "pending", "topic": "t", "subject": "s", "text": f"day{pos}",
                                         "feedback": [], "scheduled_date": None,
                                         "series": {"name": "L", "ep": pos + 1, "total": 10, "pos": pos}})
        telegram.CHAT["id"] = "1"
        self.tap("post_now:5")
        main.process_telegram(self.cfg, self.state)
        self.assertEqual(self.posted, [])
        self.assertEqual([self.draft(i)["status"] for i in (4, 5)], ["pending", "pending"])
        self.assertIn("Pehle Day 2", self.sent[-1])

    def test_rejected_series_day_comes_back_as_a_different_post_for_the_same_day(self):
        self.state["drafts"].append({"id": 4, "status": "pending", "topic": "t", "subject": "s", "text": "old day two",
                                     "feedback": [], "scheduled_date": None, "reserved_slot": ["2099-01-01", "13:00"],
                                     "series": {"name": "L", "ep": 2, "total": 10, "pos": 1}})
        self.state["next_id"] = 5
        telegram.CHAT["id"] = "1"
        self.tap("reject:4")
        seen = {}

        def write(name, ep, total, topic, *a, **k):
            seen.update(ep=ep, avoid=k["avoid_texts"])
            return {"subject": "fresh", "text": "a completely new take", "headline": "h", "points": [], "sources": []}
        with mock.patch.object(writer, "write_series_post", write):
            main.process_telegram(self.cfg, self.state)
            main.make_replacements(self.cfg, self.state)
        new = self.draft(5)
        self.assertEqual((new["status"], new["series"]["ep"], new["reserved_slot"]), ("pending", 2, ["2099-01-01", "13:00"]))
        self.assertEqual((seen["ep"], seen["avoid"]), (2, ["old day two"]))
        self.assertEqual(self.draft(4)["replaced_by"], 5)

    def test_ordinary_errors_are_not_account_errors(self):
        self.claude.return_value = reply("Something odd happened", True)
        with self.assertRaises(RuntimeError) as c:
            writer._call("s", [{"role": "user", "content": "hi"}])
        self.assertNotIsInstance(c.exception, writer.ClaudeUnavailable)
        self.assertEqual(writer.ai_blocked(), "")


if __name__ == "__main__":
    unittest.main()
