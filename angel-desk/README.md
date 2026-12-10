# Angel Desk

A local investment operations POC using three fictional deals and USD amounts. One Python server serves the dashboard and stores demo changes in SQLite. It adapts the integer-cent allocation and duplicate-quarantine rules from the Interactive Systems Lab portfolio. The new demo tracks a single USD closing per deal and lets an operator resolve exceptions, update document statuses, review drafts and close the deal.

## Run on the Mac

1. Clone this repository or download its ZIP, then open the **angel-desk** folder.
2. Double-click **Start_Angel_Desk.command**. You can also open Terminal, type `bash ` (with a trailing space), drag the launcher into Terminal and press Return.
3. Keep Terminal open while you record. The browser opens at **http://127.0.0.1:8765**. Use **Reset demo** to restore the opening scenario.

Python 3 is required. The launcher attempts to enable Apple Intelligence on supported Macs. It runs with template drafting if the model is unavailable. You can use ChatGPT through **Use ChatGPT for this draft**, which generates a prompt from the selected recipient’s current deal facts. Paste the resulting email body back into the review queue. The draft displays its actual source. No email leaves the demo.

| Control | What the demo verifies |
|---|---|
| Allocation | Investor allocations add up exactly to the deal amount in cents. |
| Bank reconciliation | A reference must appear once and match the expected amount to count toward funding. Missing, duplicate, unmatched and amount-variance rows are surfaced. |
| Closing checklist | Missing documents and pending signatures appear in the action queue. The close button becomes available when all checklist items and reconciliation controls clear. |
| Draft approval | The exact approved body can be simulated as sent. Editing the body or changing underlying follow-up facts requires a fresh review. The activity feed records the approval and simulation. |

Bank statement import replaces the selected deal’s snapshot. The corrected sample clears both Nacre funding exceptions. Document controls track status only. The demo uses no bank feed, mailbox or signature provider.

On any computer with Python 3, you can also run `python3 server.py` from `angel-desk` and open `http://127.0.0.1:8765`. This starts in template mode with the ChatGPT drafting handoff available.

Run the checks from `angel-desk` with `python3 -B -m unittest -v`.
