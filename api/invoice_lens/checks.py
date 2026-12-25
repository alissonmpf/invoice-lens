"""Problems that only show when an invoice is compared with the others."""

from collections import defaultdict
from statistics import median

# Two deliveries a month can cost the same; two in the same week are worth a look.
DUPLICATE_DAYS = 7
MIN_HISTORY = 3
HIGH, LOW = 1.5, 0.5


def compare(invoices: list[dict]) -> dict[str, list[dict]]:
    """Issues by access key. The later invoice of a pair carries the warning."""
    # Compares everything on every read, fine for a few thousand invoices. Past that,
    # store the result at import and refresh only the supplier that changed.
    found = defaultdict(list)
    by_supplier = defaultdict(list)
    for invoice in sorted(invoices, key=lambda i: (i["issued_on"], i["number"], i["key"])):
        by_supplier[invoice["supplier_tax_id"]].append(invoice)

    for history in by_supplier.values():
        prices = defaultdict(list)
        for n, invoice in enumerate(history):
            twin = next((other for other in history[:n] if _same_purchase(other, invoice)), None)
            if twin:
                found[invoice["key"]].append(
                    {"kind": "duplicate", "other_key": twin["key"], "other_number": twin["number"]}
                )
            for item in invoice["items"]:
                past = prices[item["code"], item["unit"]]
                usual = median(past) if len(past) >= MIN_HISTORY else 0
                price = float(item["unit_price"])
                if usual and not LOW <= price / usual <= HIGH:
                    found[invoice["key"]].append(
                        {"kind": "price_jump", "line": item["line"], "stated": price, "expected": usual}
                    )
            for item in invoice["items"]:
                prices[item["code"], item["unit"]].append(float(item["unit_price"]))
    return found


def _same_purchase(a: dict, b: dict) -> bool:
    if (a["series"], a["number"]) == (b["series"], b["number"]):
        return True
    return a["total"] == b["total"] and abs((b["issued_on"] - a["issued_on"]).days) <= DUPLICATE_DAYS
