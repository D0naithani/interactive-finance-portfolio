"""Integer-cent controls adapted from Diva Naithani's Interactive Systems Lab."""
from collections import defaultdict
import csv
import io
import re


def allocate(total, investors):
    """Allocate exact cents by commitment weights, preserving source order on ties."""
    denominator = sum(item["weight"] for item in investors)
    pieces = [divmod(total * item["weight"], denominator) for item in investors]
    cents = [piece[0] for piece in pieces]
    order = sorted(range(len(cents)), key=lambda i: pieces[i][1], reverse=True)
    for i in order[:total - sum(cents)]:
        cents[i] += 1
    return [dict(item, expected=value) for item, value in zip(investors, cents)]


def reconcile(allocations, bank):
    """Outer match by reference. Quarantine duplicate refs before counting cash."""
    expected = {item["ref"]: item for item in allocations}
    received = defaultdict(list)
    for item in bank:
        received[item["ref"]].append(item["cents"])
    rows = []
    for ref in dict.fromkeys([*expected, *received]):
        item = expected.get(ref, {})
        target = item.get("expected")
        amounts = received.get(ref, [])
        actual = amounts[0] if len(amounts) == 1 else None
        delta = actual - target if actual is not None and target is not None else None
        if len(amounts) > 1:
            status = "Duplicate reference"
        elif target is None:
            status = "Unmatched receipt"
        elif actual is None:
            status = "Awaiting wire"
        elif delta != 0:
            status = "Amount mismatch"
        else:
            status = "Matched"
        rows.append(dict(name=item.get("name", "Unassigned"), ref=ref, expected=target,
                         received=actual, variance=delta, status=status))
    return rows


def parse_statement(content):
    if not isinstance(content, str) or len(content) > 12000:
        raise ValueError("Use a CSV under 12 KB.")
    reader = csv.DictReader(io.StringIO(content.lstrip("\ufeff")), strict=True)
    if reader.fieldnames != ["reference", "amount_usd"]:
        raise ValueError("Use the CSV columns reference,amount_usd.")
    rows = []
    for row in reader:
        ref = (row.get("reference") or "").strip().upper()
        amount = (row.get("amount_usd") or "").strip()
        if None in row or not re.fullmatch(r"[A-Z0-9-]{1,40}", ref):
            raise ValueError(f"Invalid reference or columns on line {reader.line_num}.")
        if not re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,2})?", amount):
            raise ValueError(f"Invalid USD amount on line {reader.line_num}.")
        dollars, _, fraction = amount.partition(".")
        cents = int(dollars) * 100 + int(fraction.ljust(2, "0"))
        if cents == 0:
            raise ValueError(f"Use a positive amount on line {reader.line_num}.")
        rows.append(dict(ref=ref, cents=cents))
    if not rows:
        raise ValueError("Include at least one bank transaction.")
    return rows


def usd(cents):
    dollars, fraction = divmod(abs(cents), 100)
    return f"{'-' if cents < 0 else ''}${dollars:,}.{fraction:02d}"
