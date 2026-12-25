import os
from datetime import date
from decimal import Decimal

import psycopg
import pytest
from fastapi.testclient import TestClient

from tools.make_samples import catalog, nfe

PRODUCTS = {p["code"]: p for p in catalog()}


def make(number=1, day=date(2026, 3, 10), supplier=0, lines=(("P-101", "2", "27.90"),), **problem):
    """(access key, XML bytes) of an invoice."""
    lines = [(PRODUCTS[code], Decimal(quantity), Decimal(price)) for code, quantity, price in lines]
    key, xml = nfe(supplier, number, day, lines, **problem)
    return key, xml.encode()


@pytest.fixture
def api(monkeypatch):
    """The API on an empty test database, without Claude credentials."""
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set")
    with psycopg.connect(url, autocommit=True) as db:
        db.execute("drop table if exists items, invoices, labels")
    monkeypatch.setenv("DATABASE_URL", url)
    from invoice_lens import classify
    from invoice_lens.main import app

    monkeypatch.setattr(classify, "client", lambda: None)
    with TestClient(app) as client:
        yield client


@pytest.fixture
def send(api):
    def send(*files: bytes):
        return api.post("/api/invoices", files=[("files", (f"{n}.xml", f)) for n, f in enumerate(files)]).json()

    return send
