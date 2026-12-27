import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import helper
import jump_core as core


class Core(unittest.TestCase):
    def test_version(self):
        self.assertEqual(core.VERSION, "0.2")

    def test_seats_hosts(self):
        web = [s for s in core.SEATS if s["kind"] == "web"]
        self.assertEqual(len(web), 10)
        self.assertTrue(all(s.get("host") for s in web))

    def test_packet_carries_patterns_pion_antagree(self):
        p = core.build_packet("Do X", ["short plain"], "decided Y because Z", "Grok")
        self.assertIn("short plain", p)
        self.assertIn("decided Y", p)
        self.assertIn("Do not just agree", p)
        self.assertIn("Do X", p)

    def test_risky_and_secrets(self):
        self.assertIn("delete", core.risky_prompt("delete the file"))
        self.assertTrue(core.find_secrets("api_key=abc123456789"))
        self.assertFalse(core.find_secrets("plan my next step"))

    def test_capture_ticks(self):
        rec = core.capture_reply("Grok", "Always keep it short and plain please. " * 3,
                                 {"patterns": True, "context": True, "content": False})
        self.assertNotIn("content", rec)
        self.assertTrue(rec["patterns"])

    def test_synthesize_conflicts(self):
        recs = [core.capture_reply("A", "Use one packet for every seat always. " * 2,
                                   {"content": True}),
                core.capture_reply("B", "Use one packet for every seat always. But risk fails. " * 2,
                                   {"content": True})]
        syn = core.synthesize(recs)
        self.assertTrue(syn["best"])
        self.assertIn("not proof", syn["note"])

    def test_summary_blocked_named(self):
        s = core.seat_status_summary([
            {"seat": "Grok", "state": "done"},
            {"seat": "Claude", "state": "blocked", "reason": "sign in"}])
        self.assertEqual(s["done_count"], 1)
        self.assertIn("Claude: sign in", s["blocked"])


class Helper(unittest.TestCase):
    def test_run_claim_result_finish(self):
        rid = helper.new_run("prompt", [
            {"name": "Grok", "host": "grok.com", "packet": "P"},
            {"name": "Claude", "host": "claude.ai", "packet": "P"}], timeout=60)
        job = helper.claim_job("grok.com")
        self.assertEqual(job["seat"], "Grok")
        self.assertIsNone(helper.claim_job("grok.com"))
        self.assertTrue(helper.post_result(rid, "Grok", "done", reply="hi"))
        self.assertTrue(helper.post_result(rid, "Claude", "blocked",
                                           reason="no composer"))
        st = helper.run_status(rid)
        self.assertTrue(st["finished"])

    def test_timeout_drops_stalled(self):
        rid = helper.new_run("p", [{"name": "Grok", "host": "grok.com",
                                    "packet": "P"}], timeout=-1)
        st = helper.run_status(rid)
        self.assertEqual(st["seats"][0]["state"], "blocked")
        self.assertIn("timeout", st["seats"][0]["reason"])


if __name__ == "__main__":
    unittest.main()
