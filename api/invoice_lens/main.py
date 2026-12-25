"""HTTP routes. The Next.js server is the only client and proxies /api to here."""

# One user and no sign-in, so it listens on localhost only. Hosting it needs
# authentication and an owner column on invoices and labels.

import os
from contextlib import asynccontextmanager
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Request, Response, UploadFile
from psycopg import Connection
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from pydantic import BaseModel

from . import classify, store
from .categories import Category
from .export import workbook
from .nfe import InvoiceError, parse

MAX_BYTES = 2 * 1024 * 1024
# With autocommit a write is visible as soon as the route returns. FastAPI closes the connection after
# sending the response, too late for the refresh the client asks for right away.
OPTIONS = {"row_factory": dict_row, "autocommit": True}


@asynccontextmanager
async def lifespan(app: FastAPI):
    with ConnectionPool(os.environ["DATABASE_URL"], kwargs=OPTIONS, open=True) as pool:
        with pool.connection() as db:
            store.migrate(db)
        app.state.pool = pool
        yield


app = FastAPI(title="Invoice Lens", lifespan=lifespan)


def connection(request: Request):
    with request.app.state.pool.connection() as db:
        yield db


def filters(start: date | None = None, end: date | None = None, supplier: str | None = None) -> store.Filters:
    return store.Filters(start, end, supplier)


Db = Annotated[Connection, Depends(connection)]
Filters = Annotated[store.Filters, Depends(filters)]


@app.post("/api/invoices")
def upload(db: Db, files: list[UploadFile]) -> list[dict]:
    """Imports each file on its own, so one bad file does not hold back the others."""
    results = []
    for file in files:
        content = file.file.read(MAX_BYTES + 1)
        try:
            if len(content) > MAX_BYTES:
                raise InvoiceError("The file is larger than 2 MB.")
            invoice = parse(content)
        except InvoiceError as error:
            results.append({"file": file.filename, "status": "rejected", "reason": str(error)})
            continue
        status = "imported" if store.save(db, invoice) else "repeated"
        results.append({"file": file.filename, "status": status, "key": invoice.key})
    store.label_by_rule(db)
    return results


@app.get("/api/invoices")
def list_invoices(db: Db, filters: Filters) -> list[dict]:
    return store.invoices(db, filters)


@app.get("/api/invoices/{key}")
def show_invoice(db: Db, key: str) -> dict:
    # The list computes the issues that depend on other invoices, so the page reads from it too.
    invoice = next((i for i in store.invoices(db) if i["key"] == key), None)
    if not invoice:
        raise HTTPException(404, "Invoice not found.")
    return invoice | {"items": store.items(db, key=key)}


@app.delete("/api/invoices/{key}", status_code=204)
def delete_invoice(db: Db, key: str) -> None:
    if not store.delete(db, key):
        raise HTTPException(404, "Invoice not found.")


@app.get("/api/summary")
def summary(db: Db, filters: Filters) -> dict:
    flagged = [i for i in store.invoices(db, filters) if i["issues"]]
    return store.summary(db, filters) | {
        "flagged": {"invoices": len(flagged), "total": sum((i["total"] for i in flagged), Decimal(0))}
    }


@app.get("/api/suppliers")
def suppliers(db: Db) -> list[dict]:
    return store.suppliers(db)


@app.post("/api/classify")
def classify_products(request: Request) -> dict:
    """Replaces the categories guessed by rule with Claude's, for products it has not seen yet."""
    # Claude can take a minute, so a connection is borrowed per step and not held meanwhile.
    pool = request.app.state.pool
    with pool.connection() as db:
        pending = store.labeled_by_rule(db)
    claude = classify.client() if pending else None
    done, problem = 0, None
    if claude:
        for start in range(0, len(pending), classify.BATCH):
            try:
                labels = classify.classify(claude, pending[start : start + classify.BATCH])
            except classify.ClassifierError as error:
                problem = str(error)
                break
            with pool.connection() as db:
                store.set_labels(db, labels, "ai")
            done += len(labels)
    return {"classified": done, "pending": len(pending) - done, "problem": problem}


class Label(BaseModel):
    description: str
    ncm: str
    category: Category


@app.put("/api/labels", status_code=204)
def set_label(db: Db, label: Label) -> None:
    store.set_labels(db, {(label.description, label.ncm): label.category}, "user")


@app.get("/api/export")
def export(db: Db, filters: Filters, lang: Literal["pt-BR", "en"] = "pt-BR") -> Response:
    return Response(
        workbook(store.invoices(db, filters), store.items(db, filters), lang),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"content-disposition": 'attachment; filename="invoices.xlsx"'},
    )
