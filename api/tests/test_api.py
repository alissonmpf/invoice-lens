from datetime import date
from decimal import Decimal
from io import BytesIO

from openpyxl import load_workbook

from invoice_lens import classify
from invoice_lens.categories import Category

from .conftest import make


def test_imports_each_file_on_its_own(api, send):
    key, xml = make()
    results = send(xml, b"not xml", xml, b" " * (2 * 1024 * 1024 + 1))
    assert [r["status"] for r in results] == ["imported", "rejected", "repeated", "rejected"]
    assert results[1]["reason"] == "The file is not a valid XML."
    assert results[3]["reason"] == "The file is larger than 2 MB."
    invoices = api.get("/api/invoices").json()
    assert [i["key"] for i in invoices] == [key]
    assert (invoices[0]["total"], invoices[0]["item_count"]) == ("55.80", 1)


def test_shows_an_invoice_with_the_issues_that_depend_on_others(api, send):
    (first, a), (second, b) = make(1), make(2, day=date(2026, 3, 12))
    send(a, b)
    assert api.get(f"/api/invoices/{first}").json()["issues"] == []
    shown = api.get(f"/api/invoices/{second}").json()
    assert shown["issues"] == [{"kind": "duplicate", "other_key": first, "other_number": 1}]
    assert shown["items"][0]["category"] == "Office supplies"

    # The filter leaves the first invoice out, and the second is still compared with it.
    listed = api.get("/api/invoices", params={"start": "2026-03-11"}).json()
    assert [(i["key"], len(i["issues"])) for i in listed] == [(second, 1)]

    assert api.delete(f"/api/invoices/{first}").status_code == 204
    assert api.get(f"/api/invoices/{first}").status_code == 404
    assert api.get(f"/api/invoices/{second}").json()["issues"] == []


def test_summary_adds_up_to_the_same_total_by_supplier_month_and_category(api, send):
    send(
        make(1, supplier=6, lines=[("E50", "10", "3.90"), ("E63", "3", "24.90")], freight=Decimal(17))[1],
        make(2, day=date(2026, 5, 2), lines=[("P-101", "3", "27.90"), ("P-118", "1", "89.00")])[1],
        make(3, day=date(2026, 5, 3), supplier=3, lines=[("CF10", "1", "24.90")], authorized=False)[1],
    )
    found = api.get("/api/summary").json()
    total = Decimal(found["totals"]["total"])
    assert total == Decimal("328.30")
    for part in ("suppliers", "months", "categories"):
        assert round(sum(Decimal(row["total"]) for row in found[part]), 6) == total
    assert [(m["month"], Decimal(m["total"])) for m in found["months"]] == [
        ("2026-03-01", Decimal("130.70")), ("2026-04-01", 0), ("2026-05-01", Decimal("197.60"))]  # fmt: skip
    assert found["flagged"] == {"invoices": 1, "total": "24.90"}

    may = api.get("/api/summary", params={"start": "2026-05-01", "supplier": "44444444000100"}).json()
    assert may["totals"]["total"] == "24.90"


def test_summary_of_nothing(api):
    found = api.get("/api/summary").json()
    assert found["totals"]["total"] == "0"
    assert found["months"] == found["suppliers"] == found["categories"] == []


def test_claude_replaces_the_rule_but_never_the_user(api, send, monkeypatch):
    key, xml = make(lines=[("P-101", "1", "27.90"), ("P-118", "1", "89.00"), ("P-140", "1", "74.90")])
    send(xml)

    def labels():
        return [(i["category"], i["source"]) for i in api.get(f"/api/invoices/{key}").json()["items"]]

    assert labels() == [("Office supplies", "rule"), *[("IT and electronics", "rule")] * 2]
    assert api.post("/api/classify").json() == {"classified": 0, "pending": 3, "problem": None}

    toner = {"description": "TONER COMPAT IMPR LASER PRETO 2.6K", "ncm": "84439933"}
    assert api.put("/api/labels", json=toner | {"category": "Furniture"}).status_code == 204
    assert api.put("/api/labels", json=toner | {"category": "Yachts"}).status_code == 422

    asked = []

    def answer(_, products):
        asked.extend(products)
        return dict.fromkeys(products, Category.OFFICE)

    monkeypatch.setattr(classify, "client", lambda: "claude")
    monkeypatch.setattr(classify, "classify", answer)
    assert api.post("/api/classify").json() == {"classified": 2, "pending": 0, "problem": None}
    assert labels() == [("Office supplies", "ai"), ("Furniture", "user"), ("Office supplies", "ai")]
    assert len(asked) == 2

    # The same products on another invoice are already known.
    send(make(9, day=date(2026, 8, 1))[1])
    assert api.post("/api/classify").json()["classified"] == 0
    assert len(asked) == 2


def test_a_failed_classification_keeps_the_rule(api, send, monkeypatch):
    send(make()[1])

    def fail(*_):
        raise classify.ClassifierError("The Claude API could not be reached.")

    monkeypatch.setattr(classify, "client", lambda: "claude")
    monkeypatch.setattr(classify, "classify", fail)
    problem = "The Claude API could not be reached."
    assert api.post("/api/classify").json() == {"classified": 0, "pending": 1, "problem": problem}


def test_exports_to_excel_without_running_what_a_supplier_wrote(api, send):
    xml = make()[1].replace(b"PAPEL SULFITE A4 75G RESMA 500 FLS", b"=HYPERLINK(1)")
    send(xml.replace(b"<vNF>55.80<", b"<vNF>65.80<"))
    book = load_workbook(BytesIO(api.get("/api/export", params={"lang": "en"}).content))
    assert book.sheetnames == ["Invoices", "Items"]
    invoice = dict(zip(*book["Invoices"].iter_rows(values_only=True), strict=True))
    assert invoice["Issued on"].date() == date(2026, 3, 10)
    assert (invoice["Total"], invoice["Warnings"]) == (65.8, "Total does not match its parts")
    cell = book["Items"]["E2"]
    assert (cell.value, cell.data_type) == ("=HYPERLINK(1)", "s")
