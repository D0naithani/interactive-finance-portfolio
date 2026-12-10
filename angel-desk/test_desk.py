import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from controls import allocate, parse_statement, reconcile
from server import Desk, Handler

CORRECTED = "reference,amount_usd\nNAC-101,75000\nNAC-102,37500\nNAC-103,12500"
BODY = "Hi Maya, could you send the signed SAFE and board consent? Thank you."


class DeskTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "test.sqlite3"
        self.desk = Desk(self.path)

    def state(self):
        return self.desk.get()["deals"][0]

    def action(self, action, target="founder", **values):
        return self.desk.mutate(dict(action=action, target=target, deal="nacre", **values))["deals"][0]

    def test_exact_cent_allocation(self):
        investors = [dict(weight=1), dict(weight=1), dict(weight=1)]
        self.assertEqual([row["expected"] for row in allocate(100, investors)], [34, 33, 33])

    def test_opening_funding_and_close_guards(self):
        state = self.state()
        self.assertEqual(state["matched"], 7500000)
        self.assertEqual([row["status"] for row in state["rows"]],
                         ["Matched", "Amount mismatch", "Awaiting wire"])
        self.assertEqual(state["rows"][1]["variance"], -250000)
        with self.assertRaisesRegex(ValueError, "before closing"):
            self.action("close")
        self.assertEqual(self.action("statement", csv=CORRECTED)["funding"], "Funded")
        for doc in (0, 1):
            state = self.action("document", doc, status="Complete")
        self.assertEqual(state["progress"], "Ready to close")
        self.assertEqual(self.action("close")["progress"], "Closed")
        self.assertEqual(Desk(self.path).get()["deals"][0]["progress"], "Closed")
        self.assertEqual(self.action("reset")["progress"], "In closing")

    def test_duplicate_and_unmatched_receipts(self):
        bank = parse_statement(CORRECTED + "\nNAC-101,75000\nOTHER,10")
        rows = reconcile(self.state()["rows"][:3], bank)
        self.assertEqual(rows[0]["status"], "Duplicate reference")
        self.assertIsNone(rows[0]["received"])
        self.assertEqual(rows[-1]["status"], "Unmatched receipt")
        state = self.action("statement", csv=CORRECTED + "\nNAC-101,75000")
        self.assertEqual(state["matched"], 5000000)
        with self.assertRaises(ValueError):
            self.action("statement", csv="reference,amount_usd\nNAC-101,12.345")
        self.assertEqual(self.state()["matched"], 5000000)

    def test_approval_locks_edited_text_and_repeat_sends(self):
        state = self.action("draft")
        self.assertEqual(state["drafts"]["founder"]["source"], "Template fallback")
        with self.assertRaisesRegex(ValueError, "Approve"):
            self.action("send", body=BODY)
        self.action("approve", body=BODY)
        with self.assertRaisesRegex(ValueError, "exact draft"):
            self.action("send", body=BODY + " Edited.")
        output = self.action("send", body=BODY)["drafts"]["founder"]
        self.assertEqual(output["status"], "Sent (simulated)")
        with self.assertRaisesRegex(ValueError, "Approve"):
            self.action("send", body=BODY)

    def test_stale_approval_and_investor_context(self):
        self.action("draft", "NAC-102")
        draft = self.state()["drafts"]["NAC-102"]
        self.assertIn("$2,500.00", draft["body"])
        self.assertNotIn("NAC-103", draft["body"])
        self.action("approve", "NAC-102", body=draft["body"])
        self.action("statement", csv=CORRECTED)
        with self.assertRaisesRegex(ValueError, "missing wire"):
            self.action("send", "NAC-102", body=draft["body"])

    def test_imported_ai_has_same_approval_gate(self):
        prompt = self.state()["prompts"]["founder"]
        self.assertIn("Board consent", prompt)
        self.assertNotIn("NAC-", prompt)
        draft = self.action("import_draft", prompt=prompt, body=BODY)["drafts"]["founder"]
        self.assertEqual(draft["source"], "Imported AI draft")
        with self.assertRaisesRegex(ValueError, "Approve"):
            self.action("send", body=BODY)
        self.action("document", 1, status="Complete")
        with self.assertRaisesRegex(ValueError, "facts changed"):
            self.action("import_draft", prompt=prompt, body=BODY)

    def test_live_model_adapter_and_fallback(self):
        self.desk.model = Path("/test/model")
        with patch("server.subprocess.run", return_value=SimpleNamespace(stdout=BODY)) as model:
            draft = self.action("draft")["drafts"]["founder"]
            self.assertEqual(draft["source"], "Live AI · Apple Intelligence")
            self.assertIn("Board consent", model.call_args.kwargs["input"])
            self.assertNotIn("@", model.call_args.kwargs["input"])
        with patch("server.subprocess.run", side_effect=OSError):
            self.assertEqual(self.action("draft")["drafts"]["founder"]["source"], "Template fallback")

    def test_http_routes_without_a_listener(self):
        handler = object.__new__(Handler)
        handler.server = SimpleNamespace(desk=self.desk)
        with patch.object(handler, "reply") as reply:
            handler.path = "/"
            handler.do_GET()
            self.assertIn(b"Investment operations", reply.call_args.args[1])
            handler.path = "/state"
            handler.do_GET()
            self.assertEqual(json.loads(reply.call_args.args[1])["deals"][0]["id"], "nacre")
            payload = json.dumps(dict(action="close", deal="nacre")).encode()
            handler.path = "/action"
            handler.rfile = io.BytesIO(payload)
            handler.headers = SimpleNamespace(get={"Content-Length": str(len(payload))}.get,
                                              get_content_type=lambda:"application/json")
            handler.do_POST()
            self.assertEqual(reply.call_args.args[0], 400)


if __name__ == "__main__":
    unittest.main()
