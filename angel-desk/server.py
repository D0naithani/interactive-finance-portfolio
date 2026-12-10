"""Single-user localhost demo with persistent SQLite state and an on-device model."""
import argparse
import csv
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sqlite3
import subprocess
import threading
import webbrowser

from controls import allocate, parse_statement, reconcile, usd
from demo import seed

ROOT = Path(__file__).resolve().parent
STATUSES = ("Missing", "Signature pending", "Complete")


def view(deal):
    rows = reconcile(allocate(deal["amount"], deal["investors"]), deal["bank"])
    exceptions = [row for row in rows if row["status"] != "Matched"]
    pending = [doc for doc in deal["docs"] if doc["status"] != "Complete"]
    matched = sum(row["received"] for row in rows if row["status"] == "Matched")
    funding = "Funded" if not exceptions else "Funding in progress" if matched else "Awaiting funding"
    stage = "Closed" if deal["closed"] else "Ready to close" if not (exceptions or pending) else "In closing"
    return dict(deal, rows=rows, exceptions=exceptions, pending=pending, matched=matched,
                funding=funding, progress=stage)


def followup(deal, target):
    if deal["closed"]:
        raise ValueError("This deal is closed.")
    state = deal if "rows" in deal else view(deal)
    if target == "founder":
        if not state["pending"]:
            raise ValueError("The closing checklist is complete.")
        facts = [f'{doc["name"]} ({doc["status"].lower()})' for doc in state["pending"]]
        return dict(name=deal["founder"], email=deal["email"], company=deal["name"],
                    subject=f'{deal["name"]} closing documents', facts=facts,
                    request="Ask for the outstanding documents and signatures.")
    investor = next((item for item in deal["investors"] if item["ref"] == target), None)
    row = next((item for item in state["exceptions"] if item["ref"] == target), None)
    if investor is None or row is None or row["status"] not in ("Awaiting wire", "Amount mismatch"):
        raise ValueError("Select an investor with a missing wire or a confirmed amount variance.")
    facts = [f'Expected commitment {usd(row["expected"])}', f'Wire reference {row["ref"]}']
    if row["received"] is None:
        facts.append("No matching receipt appears in this statement.")
    else:
        facts.append(f'The statement shows {usd(row["received"])}. '
                     f'The receipt is {"short" if row["variance"] < 0 else "over"} by {usd(abs(row["variance"]))}.')
    return dict(name=investor["name"], email=investor["email"], company=deal["name"],
                subject=f'{deal["name"]} funding follow-up', facts=facts,
                request="Ask the investor to confirm the transfer details so operations can reconcile the wire.")


def draft_prompt(context):
    facts = "\n".join(f"- {fact}" for fact in context["facts"])
    return (f'Draft only the body of a friendly operations email to {context["name"]} about '
            f'{context["company"]}. {context["request"]} Use only the fictional facts below. '
            f"No invented dates, payment instructions, or confirmations. Keep it under 100 words.\n\n{facts}")


def draft_body(context, model):
    if model:
        try:
            result = subprocess.run([str(model)], input=draft_prompt(context), capture_output=True,
                                    text=True, timeout=32, check=True)
            body = result.stdout.strip()
            if 10 <= len(body) <= 2000:
                return body, "Live AI · Apple Intelligence"
        except (OSError, subprocess.SubprocessError):
            pass
    facts = "\n".join(f"• {fact}" for fact in context["facts"])
    ask = ("Could you send the outstanding items or let me know where each stands?"
           if context["subject"].endswith("documents") else
           "Could you confirm the transfer amount and reference so I can reconcile it on our side?")
    return (f'Hi {context["name"]},\n\nI’m following up on {context["company"]}.\n\n'
            f'{facts}\n\n{ask}\n\nThank you,\nDeal Operations'), "Template fallback"


class Desk:
    def __init__(self, path, model=None):
        self.path = path
        self.model = model
        self.lock = threading.Lock()
        with sqlite3.connect(self.path) as db:
            db.execute("CREATE TABLE IF NOT EXISTS desk (id INTEGER PRIMARY KEY, data TEXT NOT NULL)")
            db.execute("INSERT OR IGNORE INTO desk VALUES (1, ?)", (json.dumps(seed()),))

    def state(self, db):
        return json.loads(db.execute("SELECT data FROM desk WHERE id=1").fetchone()[0])

    def get(self):
        with self.lock, sqlite3.connect(self.path) as db:
            deals = [view(deal) for deal in self.state(db)]
            for deal in deals:
                targets = ["founder", *(item["ref"] for item in deal["investors"])]
                deal["prompts"] = {}
                for target in targets:
                    try:
                        deal["prompts"][target] = draft_prompt(followup(deal, target))
                    except ValueError:
                        continue
            return dict(deals=deals, live_ai=bool(self.model))

    def mutate(self, values):
        action = values.get("action")
        target = values.get("target")
        if action == "draft":
            current = next((d for d in self.get()["deals"] if d["id"] == values.get("deal")), None)
            if current is None:
                raise ValueError("Select a deal.")
            context = followup(current, target)
            with self.lock, sqlite3.connect(self.path) as db:
                original = next(d for d in self.state(db) if d["id"] == current["id"])["drafts"].get(target)
                if original and original["status"] == "Sent (simulated)":
                    raise ValueError("This follow-up is already in the simulated outbox.")
            body, source = draft_body({k: v for k, v in context.items() if k != "email"}, self.model)
        with self.lock, sqlite3.connect(self.path) as db:
            deals = self.state(db)
            if action == "reset":
                deals = seed()
            else:
                deal = next((item for item in deals if item["id"] == values.get("deal")), None)
                if deal is None or deal["closed"]:
                    raise ValueError("Select an open deal.")
                message = self.apply(deal, action, target, values,
                                     (context, body, source, original) if action == "draft" else None)
                deal["activity"].insert(0, dict(text=message, at=datetime.now(timezone.utc).isoformat()))
            db.execute("UPDATE desk SET data=? WHERE id=1", (json.dumps(deals),))
        return self.get()

    def apply(self, deal, action, target, values, generated):
        if action == "statement":
            deal["bank"] = parse_statement(values.get("csv"))
            return f'Imported {len(deal["bank"])} statement rows and recalculated funding.'
        if action == "document":
            status = values.get("status")
            doc = next((item for item in deal["docs"] if item["id"] == target), None)
            if doc is None or status not in STATUSES:
                raise ValueError("Select a valid checklist item and status.")
            doc["status"] = status
            return f'{doc["name"]} → {status.lower()}.'
        if action == "close":
            if view(deal)["progress"] != "Ready to close":
                raise ValueError("Reconcile every wire and complete the checklist before closing.")
            deal["closed"] = True
            for draft in deal["drafts"].values():
                if draft["status"] != "Sent (simulated)":
                    draft["status"] = "Archived on close"
            return "Deal closed."
        current = deal["drafts"].get(target) if isinstance(target, str) else None
        if action == "import_draft":
            if current and current["status"] == "Sent (simulated)":
                raise ValueError("This follow-up is already in the simulated outbox.")
            context = followup(deal, target)
            if values.get("prompt") != draft_prompt(context):
                raise ValueError("Deal facts changed. Copy the updated prompt and try again.")
            body = values.get("body")
            if not isinstance(body, str) or not 10 <= len(body.strip()) <= 2000:
                raise ValueError("Paste a draft between 10 and 2,000 characters.")
            deal["drafts"][target] = dict(context=context, body=body.strip(),
                                          source="Imported AI draft", status="Needs approval")
            return f'Imported an AI draft for {context["name"]}.'
        if action == "draft":
            context, body, source, original = generated
            if followup(deal, target) != context or current != original:
                raise ValueError("Deal details changed during drafting. Generate a fresh draft.")
            deal["drafts"][target] = dict(context=context, body=body, source=source, status="Needs approval")
            return f'Created a follow-up draft for {context["name"]}.'
        if action not in ("approve", "send") or not current:
            raise ValueError("Generate a draft before reviewing or sending.")
        if current["context"] != followup(deal, target):
            raise ValueError("Underlying facts changed. Generate a fresh draft.")
        if action == "approve":
            if current["status"] == "Sent (simulated)":
                raise ValueError("This follow-up was already simulated.")
            edited = values.get("body")
            if not isinstance(edited, str) or not 10 <= len(edited.strip()) <= 2000:
                raise ValueError("Review a draft body between 10 and 2,000 characters.")
            current.update(body=edited.strip(), status="Approved")
            return f'Operator approved the follow-up for {current["context"]["name"]}.'
        body = values.get("body")
        if current["status"] != "Approved" or not isinstance(body, str) or body.strip() != current["body"]:
            raise ValueError("Approve the exact draft text before sending.")
        current["status"] = "Sent (simulated)"
        return f'Queued follow-up to {current["context"]["email"]} in the simulated outbox.'


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, data, kind):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def json(self, status, data):
        self.reply(status, json.dumps(data).encode(), "application/json")

    def do_GET(self):
        if self.path == "/":
            self.reply(200, (ROOT / "index.html").read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/state":
            self.json(200, self.server.desk.get())
        else:
            self.json(404, {"error": "Page not found."})

    def do_POST(self):
        if self.path != "/action":
            self.json(404, {"error": "Page not found."})
            return
        try:
            origin = self.headers.get("Origin")
            if origin and origin != f'http://{self.headers.get("Host")}':
                self.json(403, {"error": "Use the local demo tab."})
                return
            size = int(self.headers.get("Content-Length", 0))
            if self.headers.get_content_type() != "application/json" or not 0 < size <= 16000:
                raise ValueError("Expected a JSON request under 16 KB.")
            values = json.loads(self.rfile.read(size))
            if not isinstance(values, dict):
                raise ValueError("Expected an action object.")
            self.json(200, self.server.desk.mutate(values))
        except (ValueError, csv.Error) as error:
            self.json(400, {"error": str(error)})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--db", type=Path, default=ROOT / "demo.sqlite3")
    parser.add_argument("--model", type=Path)
    parser.add_argument("--open", action="store_true")
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    server.desk = Desk(args.db, args.model)
    url = f"http://127.0.0.1:{args.port}"
    print(f"Angel Desk · {url} · {'on-device AI' if args.model else 'template mode'}", flush=True)
    if args.open:
        webbrowser.open(url)
    server.serve_forever()


if __name__ == "__main__":
    main()
