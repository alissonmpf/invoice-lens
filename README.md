# Invoice Lens

[![tests](https://github.com/alissonmpf/invoice-lens/actions/workflows/tests.yml/badge.svg)](https://github.com/alissonmpf/invoice-lens/actions/workflows/tests.yml)

Reads the XML files of Brazilian electronic invoices (NF-e) and shows what a company spent, with whom
and on what.

Each file is parsed and checked, and its supplier, items, taxes and totals go to PostgreSQL. The
spending page adds them up by month, supplier and category. Invoices that look repeated, or whose
numbers don't fit, are flagged with the reason. Claude sorts each product into an expense category,
and a category changed by hand is never overwritten. The current selection exports to Excel. The
screens are in Portuguese and English, with a light and a dark theme.

![Spending page](docs/spending.png)

| An invoice with a warning, dark theme | Phone |
|---|---|
| ![Invoice page in the dark theme](docs/invoice-dark.png) | ![Invoice list on a phone](docs/mobile.png) |

Every supplier, product and invoice in the repository is fictitious.

## Run it

Python 3.14 with [uv](https://docs.astral.sh/uv/), Node 26 with pnpm, and a PostgreSQL database. Copy
`api/.env.example` to `api/.env` and fill in the connection strings.

```sh
cd api
uv run python -m tools.make_samples                               # writes 156 invoices to samples/
uv run --env-file .env uvicorn invoice_lens.main:app --port 8000  # creates the tables on the first run

cd web
pnpm install
pnpm dev                                                          # http://localhost:3000
```

Drop the files from `samples/` on the page. To sort products with Claude, sign in or set a key before
starting the API:

```sh
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
```

Without credentials everything else works, and categories come from the product code alone.

There is no login, so keep it on a machine or network you trust. The web app reaches the API at
`http://127.0.0.1:8000`; set `API_URL` to change that.

## What gets flagged

| Warning | Rule |
|---|---|
| Possible duplicate | Same supplier with the same series and number, or with the same total within 7 days. |
| Unusual price | Below half or above one and a half times the median of at least 3 earlier purchases of the product from that supplier. |
| Item math | Quantity times unit price differs from the item's total. |
| Items or total do not add up | The items don't sum to the products total, or the invoice total differs from the formula in the NF-e layout. |
| Invalid access key | The check digit is wrong. Keys with letters, valid since the alphanumeric CNPJ, are accepted. |
| Not authorized | The file lacks the tax authority's authorization protocol. |
| Test environment, return | The invoice has no fiscal value, or gives goods back. |

The sample files carry five planted problems among 156 invoices. The checks find those five and
nothing else.

## Categories

Every product has an NCM, the eight-digit tax code for goods. A small table maps NCM prefixes to ten
expense categories, which gives each product a first guess and costs nothing. It gets 45 of the 63
products in the sample catalog right: a tax code says what a thing is made of, not what it is for.

With credentials, products the rule guessed go to the Claude API in batches of 50. Only the
description and the NCM are sent, never the supplier or the prices. The answer is constrained to the
category list by a JSON schema, and each product is asked about once.

Claude Opus 5.6 gets all 63 right. The catalog and the category definitions in the prompt were
written together, so expect less on real invoices. `uv run --env-file .env python -m tools.evaluate`
prints the rule's score, and `--claude` adds the model's, in two billed calls. `CLASSIFIER_MODEL`
changes the model.

## How it fits together

```
web/   Next.js. Pages render on the server from the API; only the upload, the filters,
       the category field and the delete dialog run in the browser.
api/   FastAPI. nfe.py parses and checks one file, checks.py compares invoices,
       classify.py asks Claude, store.py has all the SQL, export.py writes the spreadsheet.
```

- XML is parsed with the standard library, and a file with a DOCTYPE is refused, which closes the door
  on entity expansion.
- Money is `Decimal` in Python and `numeric` in PostgreSQL, and reaches the browser as text, so no
  cent is lost to floating point.
- An invoice's total is split among its items by value, so the categories add up to the same total as
  the suppliers.
- Filters live in the address, so a filtered page can be bookmarked and the back button works.

## Tests

```sh
cd api && uv run --env-file .env pytest   # needs TEST_DATABASE_URL, a database it can wipe
cd web && pnpm test
```

The API tests upload invoices to a real PostgreSQL and run the Anthropic SDK against a fake transport,
so they never call the paid API. The web tests use Testing Library, and one of them fails if a text on
a screen or a message from the API has no Portuguese translation.

## Limits

- Layout 4.00 of NF-e, plus NFC-e receipts, which share it. Freight (CT-e) and service invoices
  (NFS-e) are refused.
- The XML signature is not verified, and nothing is looked up at the tax authority. A warning means
  "check this", and its absence proves nothing.
- Checks run again over all invoices on each request, which is fine for a few thousand.

## License

[MIT](LICENSE)
