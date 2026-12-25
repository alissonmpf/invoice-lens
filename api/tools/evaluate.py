"""How often a product gets the right category, on the catalog behind the sample invoices.

uv run --env-file .env python -m tools.evaluate            # the NCM rule alone, free
uv run --env-file .env python -m tools.evaluate --claude   # both; calls the API, which is billed
"""

import sys

from invoice_lens import classify
from invoice_lens.categories import by_ncm

from .make_samples import catalog


def report(name: str, answers: dict[tuple[str, str], str], truth: dict[tuple[str, str], str]) -> None:
    wrong = {product: answers.get(product) for product in truth if answers.get(product) != truth[product]}
    print(f"{name}: {len(truth) - len(wrong)} of {len(truth)} right")
    for (description, ncm), answer in wrong.items():
        print(f"  {description} ({ncm}): {answer}, expected {truth[description, ncm]}")


if __name__ == "__main__":
    truth = {(p["description"], p["ncm"]): p["category"] for p in catalog()}
    report("NCM rule", {product: by_ncm(product[1]) for product in truth}, truth)
    if "--claude" in sys.argv:
        claude = classify.client() or sys.exit("No credentials for the Claude API.")
        products, answers = list(truth), {}
        for start in range(0, len(products), classify.BATCH):
            answers |= classify.classify(claude, products[start : start + classify.BATCH])
        report(classify.MODEL, answers, truth)
