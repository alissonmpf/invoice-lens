"""Writes a year of fictitious NF-e files to samples/, with known problems planted in some.

uv run python -m tools.make_samples
"""

import csv
import random
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from xml.sax.saxutils import escape

from invoice_lens.nfe import key_digit

HERE = Path(__file__).parent
OUT = HERE.parents[1] / "samples"
CENT = Decimal("0.01")
YEAR = 2026

# The check digits of these CNPJs are wrong on purpose, so none can belong to a real company.
SUPPLIERS = [
    ("11111111000100", "Papelaria Três Lápis Ltda", 2),
    ("22222222000100", "Byte Miúdo Informática Ltda", 1),
    ("33333333000100", "Azul Limpo Distribuidora Ltda", 2),
    ("44444444000100", "Nuvem de Café Comércio Ltda", 2),
    ("55555555000100", "Posto Curva do Rio Ltda", 3),
    ("66666666000100", "Ferragens Parafuso Torto Ltda", 1),
    ("77777777000100", "Caixa Alta Embalagens Ltda", 1),
    ("8A8B8C8D000100", "Quatro Pernas Móveis Ltda", 0),  # the format with letters, issued since 2026
]
ICMS, PIS, COFINS = Decimal("0.18"), Decimal("0.0165"), Decimal("0.076")
IBS, CBS = Decimal("0.001"), Decimal("0.009")  # the test rates of 2026, shown but not charged


def catalog() -> list[dict]:
    with open(HERE / "catalog.csv", encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def money(value: Decimal) -> Decimal:
    return value.quantize(CENT)


def nfe(supplier: int, number: int, day: date, lines: list[tuple[dict, Decimal, Decimal]], *,
        freight: Decimal = Decimal(0), authorized: bool = True, item_error: Decimal = Decimal(0),
        total_error: Decimal = Decimal(0)) -> tuple[str, str]:  # fmt: skip
    """An access key and its XML. `item_error` and `total_error` break the math on purpose."""
    tax_id, name, _ = SUPPLIERS[supplier]
    key = f"35{day:%y%m}{tax_id}55001{number:09}1{number * 7919 % 10**8:08}"
    key += key_digit(key)

    details, sums = [], dict.fromkeys(("prod", "icms", "pis", "cofins", "ibs", "cbs"), Decimal(0))
    for n, (product, quantity, price) in enumerate(lines, 1):
        total = money(quantity * price) + (item_error if n == 1 else 0)
        tax = {"icms": ICMS, "pis": PIS, "cofins": COFINS, "ibs": IBS, "cbs": CBS}
        tax = {name: money(total * rate) for name, rate in tax.items()}
        for part, value in ({"prod": total} | tax).items():
            sums[part] += value
        details.append(
            f'<det nItem="{n}"><prod><cProd>{product["code"]}</cProd><cEAN>SEM GTIN</cEAN>'
            f"<xProd>{escape(product['description'])}</xProd><NCM>{product['ncm']}</NCM><CFOP>5102</CFOP>"
            f"<uCom>{product['unit']}</uCom><qCom>{quantity:.4f}</qCom><vUnCom>{price:.4f}</vUnCom>"
            f"<vProd>{total}</vProd><indTot>1</indTot></prod><imposto>"
            f"<ICMS><ICMS00><orig>0</orig><CST>00</CST><vBC>{total}</vBC><pICMS>18.00</pICMS>"
            f"<vICMS>{tax['icms']}</vICMS></ICMS00></ICMS>"
            f"<PIS><PISAliq><CST>01</CST><vPIS>{tax['pis']}</vPIS></PISAliq></PIS>"
            f"<COFINS><COFINSAliq><CST>01</CST><vCOFINS>{tax['cofins']}</vCOFINS></COFINSAliq></COFINS>"
            f"<IBSCBS><CST>000</CST><gIBSCBS><vBC>{total}</vBC><vIBS>{tax['ibs']}</vIBS>"
            f"<gCBS><vCBS>{tax['cbs']}</vCBS></gCBS></gIBSCBS></IBSCBS></imposto></det>"
        )
    protocol = f"<protNFe><infProt><chNFe>{key}</chNFe><cStat>100</cStat></infProt></protNFe>"
    return key, (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe" versao="4.00"><NFe>'
        f'<infNFe versao="4.00" Id="NFe{key}"><ide><mod>55</mod><serie>1</serie><nNF>{number}</nNF>'
        f"<dhEmi>{day}T10:00:00-03:00</dhEmi><tpAmb>1</tpAmb><finNFe>1</finNFe></ide>"
        f"<emit><CNPJ>{tax_id}</CNPJ><xNome>{name}</xNome></emit>{''.join(details)}"
        f"<total><ICMSTot><vICMS>{sums['icms']}</vICMS><vST>0.00</vST><vProd>{sums['prod']}</vProd>"
        f"<vFrete>{money(freight)}</vFrete><vDesc>0.00</vDesc><vIPI>0.00</vIPI><vPIS>{sums['pis']}</vPIS>"
        f"<vCOFINS>{sums['cofins']}</vCOFINS><vOutro>0.00</vOutro>"
        f"<vNF>{money(sums['prod'] + freight + total_error)}</vNF></ICMSTot>"
        f"<IBSCBSTot><gIBS><vIBS>{sums['ibs']}</vIBS></gIBS><gCBS><vCBS>{sums['cbs']}</vCBS></gCBS>"
        f"</IBSCBSTot></total></infNFe></NFe>{protocol if authorized else ''}</nfeProc>"
    )


def quantity(rng: random.Random, product: dict) -> Decimal:
    if product["unit"] == "L":
        return Decimal(rng.randint(25_000, 60_000)) / 1000
    price = float(product["price"])
    return Decimal(rng.randint(1, 2 if price > 300 else 5 if price > 60 else 12))


def samples() -> dict[str, str]:
    rng = random.Random(7)
    products = catalog()
    files, number = {}, 1200

    def add(supplier: int, day: date, lines: list, **problem) -> None:
        nonlocal number
        number += rng.randint(3, 40)
        key, xml = nfe(supplier, number, day, lines, **problem)
        files[key] = xml

    for month in range(1, 13):
        for supplier, (_, _, per_month) in enumerate(SUPPLIERS):
            own = [p for p in products if p["supplier"] == str(supplier)]
            # The furniture supplier sells now and then instead of every month.
            for n in range(per_month or (month in (2, 8))):
                day = date(YEAR, month, min(28, 3 + n * 9 + rng.randint(0, 5)))
                chosen = rng.sample(own, rng.randint(1, 2) if supplier == 4 else rng.randint(2, len(own) // 2))
                lines = []
                for product in chosen:
                    drift = Decimal(1 + month * 0.004 + rng.uniform(-0.03, 0.03))
                    lines.append((product, quantity(rng, product), money(Decimal(product["price"]) * drift)))
                freight = Decimal(rng.randint(15, 60)) if supplier in (1, 6, 7) else Decimal(0)
                add(supplier, day, lines, freight=freight)

    by_code = {p["code"]: p for p in products}
    paper, coffee, cloth, box, screws, diesel = (
        by_code[c] for c in ("P-101", "CF10", "L030", "E50", "FR-330", "2")
    )
    invoiced_twice = [(paper, Decimal(20), Decimal("27.90")), (by_code["P-104"], Decimal(2), Decimal("42.50"))]
    add(0, date(YEAR, 5, 12), invoiced_twice)
    add(0, date(YEAR, 5, 14), invoiced_twice)
    for month in (2, 4, 6):
        add(3, date(YEAR, month, 26), [(coffee, Decimal(10), Decimal("24.90"))])
    add(3, date(YEAR, 10, 27), [(coffee, Decimal(10), Decimal("49.90"))])
    add(2, date(YEAR, 7, 27), [(cloth, Decimal(6), Decimal("29.90"))], item_error=Decimal("30.00"))
    add(6, date(YEAR, 9, 26), [(box, Decimal(200), Decimal("3.90"))], total_error=Decimal("78.00"))
    add(5, date(YEAR, 11, 25), [(screws, Decimal(4), Decimal("36.40"))], authorized=False)
    add(4, date(YEAR, 12, 28) - timedelta(days=9), [(diesel, Decimal("48.215"), Decimal("6.42"))])
    return files


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    files = samples()
    for key, xml in files.items():
        (OUT / f"{key}.xml").write_text(xml, encoding="utf-8")
    print(f"{len(files)} invoices in {OUT}")
