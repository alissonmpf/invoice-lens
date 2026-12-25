"""Data access. Nothing outside this module writes SQL."""

from dataclasses import asdict, dataclass, fields
from datetime import date
from pathlib import Path

from psycopg import Connection
from psycopg.types.json import Jsonb

from .categories import by_ncm
from .checks import compare
from .nfe import Invoice, Item

SCHEMA = (Path(__file__).parent / "schema.sql").read_text(encoding="utf-8")

INVOICE_COLUMNS = [f.name for f in fields(Invoice) if f.name != "items"]
ITEM_COLUMNS = [f.name for f in fields(Item)]


@dataclass
class Filters:
    start: date | None = None
    end: date | None = None
    supplier: str | None = None


# The casts tell PostgreSQL the type of a parameter that arrives null.
IN_FILTER = """(%(start)s::date is null or v.issued_on >= %(start)s)
  and (%(end)s::date is null or v.issued_on <= %(end)s)
  and (%(supplier)s::text is null or v.supplier_tax_id = %(supplier)s)"""


def migrate(db: Connection) -> None:
    db.execute(SCHEMA)


def save(db: Connection, invoice: Invoice) -> bool:
    """False when the access key is already stored."""
    row = {c: getattr(invoice, c) for c in INVOICE_COLUMNS} | {"issues": Jsonb(invoice.issues)}
    with db.transaction():
        saved = db.execute(_insert("invoices", INVOICE_COLUMNS) + " on conflict do nothing", row)
        if not saved.rowcount:
            return False
        with db.cursor() as cursor:
            cursor.executemany(
                _insert("items", ["key", *ITEM_COLUMNS]),
                [asdict(item) | {"key": invoice.key} for item in invoice.items],
            )
    return True


def _insert(table: str, columns: list[str]) -> str:
    return f"insert into {table} ({', '.join(columns)}) values ({', '.join(f'%({c})s' for c in columns)})"


def delete(db: Connection, key: str) -> bool:
    return db.execute("delete from invoices where key = %s", [key]).rowcount > 0


def invoices(db: Connection, filters: Filters | None = None) -> list[dict]:
    """Invoices in the filter, newest first, with every issue found in them."""
    everything = db.execute("""
        select v.key, v.number, v.series, v.issued_on, v.supplier_tax_id, v.total, json_agg(json_build_object(
          'line', i.line, 'code', i.code, 'unit', i.unit, 'unit_price', i.unit_price)) as items
        from invoices v join items i using (key) group by v.key""").fetchall()
    compared = compare(everything)
    rows = db.execute(
        f"""select v.*, (select count(*) from items i where i.key = v.key) as item_count
        from invoices v where {IN_FILTER} order by v.issued_on desc, v.number desc, v.key""",
        asdict(filters or Filters()),
    ).fetchall()
    for row in rows:
        row["issues"] += compared.get(row["key"], [])
    return rows


def items(db: Connection, filters: Filters | None = None, key: str | None = None) -> list[dict]:
    return db.execute(
        f"""select i.*, v.number, v.issued_on, v.supplier_name, l.category, l.source
        from items i join invoices v using (key) left join labels l using (description, ncm)
        where {IN_FILTER} and (%(key)s::text is null or v.key = %(key)s)
        order by v.issued_on desc, v.number desc, v.key, i.line""",
        asdict(filters or Filters()) | {"key": key},
    ).fetchall()


def summary(db: Connection, filters: Filters) -> dict:
    params = asdict(filters)
    totals = db.execute(
        f"""select count(*) as invoices, count(distinct supplier_tax_id) as suppliers,
          coalesce(sum(total), 0) as total, coalesce(sum(icms), 0) as icms,
          coalesce(sum(icms_st), 0) as icms_st, coalesce(sum(ipi), 0) as ipi, coalesce(sum(pis), 0) as pis,
          coalesce(sum(cofins), 0) as cofins, coalesce(sum(ibs), 0) as ibs, coalesce(sum(cbs), 0) as cbs
        from invoices v where {IN_FILTER}""",
        params,
    ).fetchone()
    by_supplier = db.execute(
        f"""select supplier_tax_id, max(supplier_name) as supplier_name, count(*) as invoices,
          sum(total) as total
        from invoices v where {IN_FILTER} group by supplier_tax_id order by sum(total) desc""",
        params,
    ).fetchall()
    # generate_series keeps a month without purchases on the chart.
    by_month = db.execute(
        f"""with v as (select issued_on, total from invoices v where {IN_FILTER})
        select m::date as month, coalesce(sum(v.total), 0) as total
        from generate_series((select date_trunc('month', min(issued_on)) from v),
          (select max(issued_on) from v), interval '1 month') m
        left join v on date_trunc('month', v.issued_on) = m
        group by m order by m""",
        params,
    ).fetchall()
    # Freight, IPI and discounts belong to the invoice, so its total is split among its items by
    # value. The categories then add up to the same total as the suppliers and the months.
    by_category = db.execute(
        f"""with shares as (
          select i.description, i.ncm,
            v.total * i.total / nullif(sum(i.total) over (partition by i.key), 0) as spent
          from items i join invoices v using (key) where i.in_total and {IN_FILTER})
        select l.category, sum(spent) as total, count(*) as items
        from shares left join labels l using (description, ncm)
        group by l.category order by sum(spent) desc nulls last""",
        params,
    ).fetchall()
    return {"totals": totals, "suppliers": by_supplier, "months": by_month, "categories": by_category}


def suppliers(db: Connection) -> list[dict]:
    return db.execute("""select supplier_tax_id, max(supplier_name) as supplier_name
        from invoices group by supplier_tax_id order by 2""").fetchall()


def label_by_rule(db: Connection) -> None:
    """Gives every new product the category its NCM suggests, so none is left without one."""
    new = db.execute("""select distinct description, ncm from items
        left join labels using (description, ncm) where category is null""").fetchall()
    set_labels(db, {(p["description"], p["ncm"]): by_ncm(p["ncm"]) for p in new}, "rule")


def labeled_by_rule(db: Connection) -> list[tuple[str, str]]:
    """Products still waiting for a better answer than the rule's."""
    rows = db.execute("""select description, ncm from labels where source = 'rule'
        and exists (select from items i where i.description = labels.description and i.ncm = labels.ncm)
        order by description, ncm""").fetchall()
    return [(r["description"], r["ncm"]) for r in rows]


def set_labels(db: Connection, labels: dict[tuple[str, str], str], source: str) -> None:
    with db.cursor() as cursor:
        # What the user chose stays, even if they chose it while Claude was answering.
        cursor.executemany(
            """insert into labels (description, ncm, category, source) values (%s, %s, %s, %s)
            on conflict (description, ncm) do update set category = excluded.category, source = excluded.source
            where labels.source <> 'user' or excluded.source = 'user'""",
            [(description, ncm, category, source) for (description, ncm), category in labels.items()],
        )
