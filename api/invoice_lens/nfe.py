"""Reads an NF-e (model 55) or NFC-e (model 65) XML file, layout 4.00."""

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

NS = "{http://www.portalfiscal.inf.br/nfe}"
CENT = Decimal("0.01")
NUMBER = re.compile(r"\d{1,13}(\.\d{1,10})?")


class InvoiceError(ValueError):
    """The file can't be imported. The message is shown to the user, translated by the client."""


@dataclass
class Item:
    line: int
    code: str
    description: str
    ncm: str
    cfop: str
    unit: str
    quantity: Decimal
    unit_price: Decimal
    total: Decimal
    discount: Decimal
    in_total: bool
    icms: Decimal
    ipi: Decimal
    pis: Decimal
    cofins: Decimal
    ibs: Decimal
    cbs: Decimal


@dataclass
class Invoice:
    key: str
    number: int
    series: int
    issued_on: date
    supplier_tax_id: str
    supplier_name: str
    products: Decimal
    discount: Decimal
    freight: Decimal
    other: Decimal
    icms: Decimal
    icms_st: Decimal
    ipi: Decimal
    pis: Decimal
    cofins: Decimal
    ibs: Decimal
    cbs: Decimal
    total: Decimal
    items: list[Item]
    issues: list[dict] = field(default_factory=list)


class _NoDoctype(ET.TreeBuilder):
    # NF-e never declares a DTD, and entity expansion attacks need one.
    def doctype(self, name, pubid, system):
        raise InvoiceError("The file is not a valid XML.")


def _path(path: str) -> str:
    return "/".join(p if p in (".", "", "*") else NS + p for p in path.split("/"))


def _text(node: ET.Element, path: str, default: str | None = None) -> str:
    value = (node.findtext(_path(path)) or "").strip()
    if value:
        return value
    if default is None:
        raise InvoiceError("The invoice is missing required fields.")
    return default


def _number(node: ET.Element, path: str, default: str | None = "0") -> Decimal:
    value = _text(node, path, default)
    # Decimal() alone would take "NaN" and "1e999".
    if not NUMBER.fullmatch(value):
        raise InvoiceError("The invoice has a value that is not a number.")
    return Decimal(value)


def key_digit(key: str) -> str:
    """Check digit of an access key, from its first 43 characters.

    Each character counts as its ASCII code minus 48, the rule that covers the CNPJs with letters
    issued since July 2026 and equals the plain digit for the older ones.
    """
    total = sum((ord(c) - 48) * (2 + i % 8) for i, c in enumerate(reversed(key[:43])))
    return str(0 if total % 11 < 2 else 11 - total % 11)


def parse(content: bytes) -> Invoice:
    try:
        root = ET.fromstring(content, parser=ET.XMLParser(target=_NoDoctype()))
    except (ET.ParseError, LookupError, ValueError) as error:
        if isinstance(error, InvoiceError):
            raise
        raise InvoiceError("The file is not a valid XML.") from error

    info = root if root.tag == NS + "infNFe" else root.find(f".//{NS}infNFe")
    if info is None:
        raise InvoiceError("The file is not an NF-e.")
    key = info.get("Id", "").removeprefix("NFe")
    if not re.fullmatch(r"[0-9A-Z]{44}", key):
        raise InvoiceError("The invoice has no access key.")

    details = info.findall(NS + "det")
    totals = info.find(_path("total/ICMSTot"))
    if not details or totals is None:
        raise InvoiceError("The invoice is missing required fields.")
    try:
        issued_on = date.fromisoformat(_text(info, "ide/dhEmi")[:10])
        number, series = int(_text(info, "ide/nNF")), int(_text(info, "ide/serie"))
    except InvoiceError:
        raise
    except ValueError as error:
        raise InvoiceError("The invoice is missing required fields.") from error

    invoice = Invoice(
        key=key,
        number=number,
        series=series,
        issued_on=issued_on,
        supplier_tax_id=_text(info, "emit/CNPJ", "") or _text(info, "emit/CPF"),
        supplier_name=_text(info, "emit/xNome"),
        products=_number(totals, "vProd"),
        discount=_number(totals, "vDesc"),
        freight=_number(totals, "vFrete"),
        other=_number(totals, "vSeg") + _number(totals, "vOutro"),
        icms=_number(totals, "vICMS"),
        icms_st=_number(totals, "vST"),
        ipi=_number(totals, "vIPI"),
        pis=_number(totals, "vPIS"),
        cofins=_number(totals, "vCOFINS"),
        ibs=_number(info, "total/IBSCBSTot/gIBS/vIBS"),
        cbs=_number(info, "total/IBSCBSTot/gCBS/vCBS"),
        total=_number(totals, "vNF", None),
        items=[_item(i, det) for i, det in enumerate(details, 1)],
    )
    invoice.issues = _issues(invoice, root, info, totals)
    return invoice


def _item(line: int, det: ET.Element) -> Item:
    return Item(
        line=line,
        code=_text(det, "prod/cProd"),
        description=_text(det, "prod/xProd"),
        ncm=_text(det, "prod/NCM", ""),
        cfop=_text(det, "prod/CFOP", ""),
        unit=_text(det, "prod/uCom", ""),
        quantity=_number(det, "prod/qCom", None),
        unit_price=_number(det, "prod/vUnCom", None),
        total=_number(det, "prod/vProd", None),
        discount=_number(det, "prod/vDesc"),
        in_total=_text(det, "prod/indTot", "1") == "1",
        # The group in the middle depends on the tax regime: ICMS00, ICMS60, ICMSSN102...
        icms=_number(det, "imposto/ICMS/*/vICMS"),
        ipi=_number(det, "imposto/IPI/IPITrib/vIPI"),
        pis=_number(det, "imposto/PIS/*/vPIS"),
        cofins=_number(det, "imposto/COFINS/*/vCOFINS"),
        ibs=_number(det, "imposto/IBSCBS/gIBSCBS/vIBS"),
        cbs=_number(det, "imposto/IBSCBS/gIBSCBS/gCBS/vCBS"),
    )


def _issues(invoice: Invoice, root: ET.Element, info: ET.Element, totals: ET.Element) -> list[dict]:
    """Problems visible in the document alone. checks.py finds the ones that need other invoices."""
    found = []
    if key_digit(invoice.key) != invoice.key[43]:
        found.append({"kind": "bad_key"})
    # 100 is authorized and 150 is authorized late. A file without the protocol proves neither.
    if _text(root, "protNFe/infProt/cStat", "") not in ("100", "150"):
        found.append({"kind": "not_authorized"})
    if _text(info, "ide/tpAmb", "1") == "2":
        found.append({"kind": "test_environment"})
    if _text(info, "ide/finNFe", "1") == "4":
        found.append({"kind": "return"})

    for item in invoice.items:
        expected = (item.quantity * item.unit_price).quantize(CENT)
        if abs(expected - item.total) > CENT:
            found.append(_mismatch("item_math", expected, item.total, line=item.line))

    products = sum((i.total for i in invoice.items if i.in_total), Decimal(0))
    if products != invoice.products:
        found.append(_mismatch("products_sum", products, invoice.products))

    added = ("vST", "vFCPST", "vICMSMonoReten", "vII", "vIPIDevol")
    expected = (
        invoice.products
        - invoice.discount
        + invoice.freight
        + invoice.other
        + invoice.ipi
        + sum(_number(totals, tag) for tag in added)
        + _number(info, "total/ISSQNtot/vServ")
    )
    # Exempted ICMS is taken off the total only when the issuer says so, item by item.
    if invoice.total not in (expected, expected - _number(totals, "vICMSDeson")):
        found.append(_mismatch("total_mismatch", expected, invoice.total))
    return found


def _mismatch(kind: str, expected: Decimal, stated: Decimal, **extra) -> dict:
    return {"kind": kind, "expected": float(expected), "stated": float(stated), **extra}
