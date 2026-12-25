from datetime import date
from decimal import Decimal

import pytest

from invoice_lens.nfe import InvoiceError, key_digit, parse

from .conftest import make


def kinds(xml: bytes) -> list[str]:
    return [issue["kind"] for issue in parse(xml).issues]


def test_reads_supplier_items_taxes_and_totals():
    key, xml = make(lines=[("P-101", "2", "27.90"), ("P-104", "1", "42.50")], freight=Decimal("10"))
    invoice = parse(xml)
    assert (invoice.key, invoice.number, invoice.series) == (key, 1, 1)
    assert invoice.issued_on == date(2026, 3, 10)
    assert (invoice.supplier_tax_id, invoice.supplier_name) == ("11111111000100", "Papelaria Três Lápis Ltda")
    assert (invoice.products, invoice.freight, invoice.total) == (Decimal("98.30"), 10, Decimal("108.30"))
    assert (invoice.icms, invoice.pis, invoice.cofins) == (Decimal("17.69"), Decimal("1.62"), Decimal("7.47"))
    assert (invoice.ibs, invoice.cbs) == (Decimal("0.10"), Decimal("0.88"))
    first = invoice.items[0]
    assert (first.description, first.ncm) == ("PAPEL SULFITE A4 75G RESMA 500 FLS", "48025610")
    assert (first.quantity, first.unit_price, first.total) == (2, Decimal("27.90"), Decimal("55.80"))
    assert (first.icms, first.ibs, first.cbs) == (Decimal("10.04"), Decimal("0.06"), Decimal("0.50"))
    assert invoice.issues == []


def test_accepts_a_tax_id_with_letters():
    invoice = parse(make(supplier=7, lines=[("MB-7", "1", "459.00")])[1])
    assert invoice.supplier_tax_id == "8A8B8C8D000100"
    assert invoice.issues == []


def test_check_digit_of_the_example_in_the_official_manual():
    assert key_digit("5206043300991100250655012000000780026730161") == "5"


@pytest.mark.parametrize(
    ("before", "after", "kind"),
    [
        (b"<cStat>100<", b"<cStat>302<", "not_authorized"),
        (b"<tpAmb>1<", b"<tpAmb>2<", "test_environment"),
        (b"<finNFe>1<", b"<finNFe>4<", "return"),
        (b"<vUnCom>27.9000<", b"<vUnCom>29.9000<", "item_math"),
        (b"<vProd>55.80</vProd><vFrete>", b"<vProd>50.80</vProd><vFrete>", "products_sum"),
        (b"<vNF>55.80<", b"<vNF>65.80<", "total_mismatch"),
    ],
)
def test_flags_what_is_wrong_inside_the_document(before, after, kind):
    xml = make()[1]
    assert before in xml
    assert kind in kinds(xml.replace(before, after))


def test_flags_a_key_with_the_wrong_check_digit():
    key, xml = make()
    wrong = key[:43] + str((int(key[43]) + 1) % 10)
    assert kinds(xml.replace(key.encode(), wrong.encode())) == ["bad_key"]


def test_counts_taxes_added_on_top_and_leaves_gifts_out_of_the_sum():
    xml = make()[1]
    with_tax = xml.replace(b"<vIPI>0.00<", b"<vIPI>5.00<").replace(b"<vST>0.00<", b"<vST>2.00<")
    assert kinds(with_tax.replace(b"<vNF>55.80<", b"<vNF>62.80<")) == []
    gift = xml.replace(b"<indTot>1<", b"<indTot>0<").replace(
        b"<vProd>55.80</vProd><vFrete>", b"<vProd>0.00</vProd><vFrete>"
    )
    assert kinds(gift.replace(b"<vNF>55.80<", b"<vNF>0.00<")) == []


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (b"", "The file is not a valid XML."),
        (b"%PDF-1.7", "The file is not a valid XML."),
        (b"<html><body/></html>", "The file is not an NF-e."),
        (b'<!DOCTYPE x [<!ENTITY a "b">]><x>&a;</x>', "The file is not a valid XML."),
        ('<!DOCTYPE x [<!ENTITY a "b">]><x>&a;</x>'.encode("utf-16"), "The file is not a valid XML."),
        (make()[1].replace(b'Id="NFe', b'Id="'[:4] + b"X"), "The invoice has no access key."),
        (make()[1].replace(b"<vNF>55.80<", b"<vNF>NaN<"), "The invoice has a value that is not a number."),
        (make()[1].replace(b"<nNF>1<", b"<nNF>one<"), "The invoice is missing required fields."),
        (make()[1].replace(b"<dhEmi>2026-03-10", b"<dhEmi>2026-13-40"), "The invoice is missing required fields."),
    ],
)
def test_rejects_what_it_cannot_read(content, message):
    with pytest.raises(InvoiceError) as error:
        parse(content)
    assert str(error.value) == message
