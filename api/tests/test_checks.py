from datetime import date

from invoice_lens.checks import compare


def invoice(number, day, total=100, price=10, supplier="A", series=1):
    item = {"line": 1, "code": "X", "unit": "UN", "unit_price": price}
    return {"key": f"{supplier}{series}-{number}-{day}", "number": number, "series": series, "issued_on": day,
            "supplier_tax_id": supplier, "total": total, "items": [item]}  # fmt: skip


def test_flags_the_later_of_two_invoices_with_the_same_total_in_a_week():
    first, second = invoice(1, date(2026, 5, 1)), invoice(2, date(2026, 5, 8))
    found = compare([second, first])
    assert found == {second["key"]: [{"kind": "duplicate", "other_key": first["key"], "other_number": 1}]}


def test_leaves_monthly_bills_and_other_suppliers_alone():
    bills = [invoice(1, date(2026, 5, 1)), invoice(2, date(2026, 6, 1))]
    bills.append(invoice(3, date(2026, 5, 2), supplier="B"))
    assert compare(bills) == {}


def test_flags_a_reused_number_unless_the_series_changed():
    first = invoice(1, date(2026, 1, 1))
    assert compare([first, invoice(1, date(2026, 9, 1), total=5)])
    assert not compare([first, invoice(1, date(2026, 9, 1), total=5, series=2)])


def test_flags_a_price_far_from_the_usual_once_there_is_history():
    prices = [10, 11, 10, 16, 4, 14]
    invoices = [invoice(n, date(2026, n, 1), total=n, price=p) for n, p in enumerate(prices, 1)]
    flagged = {i["number"] for i in invoices if i["key"] in compare(invoices)}
    assert flagged == {4, 5}
    assert not compare(invoices[:2] + [invoice(3, date(2026, 3, 1), total=3, price=99)])
