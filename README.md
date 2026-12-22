# Bokatas receipts

[Asociación Bokatas](https://bokatas.org) hands out sandwiches and company to people living on the street. Volunteers in each chapter buy the food, and every receipt has to end up in a spreadsheet, line by line, under one of nine budget categories.

I volunteer there and built this to do the typing. Gemini reads the photo, a schema checks the shape of the answer, plain code checks whether it makes sense, and the result is an Excel workbook. The first version read the 1,241 receipts the chapters had stored in Drive: 7,550 lines.

This repo is a cleaned-up version of that code. The original also downloads from Drive and writes to the NGO's Google Sheet. No real receipt is included.

## Run it

```bash
git clone https://github.com/MiguelMartinVieira/bokatas-ocr-accounting-pipeline.git
cd bokatas-ocr-accounting-pipeline
uv run bokatas-ocr build     # six invented readings → gastos.xlsx, no key needed
uv run pytest
```

With a [Gemini key](https://aistudio.google.com/apikey) it reads your own photos, including iPhone HEIC and PDF:

```bash
export GEMINI_API_KEY=...
uv run --extra scan bokatas-ocr scan photos/* --site Centro
uv run bokatas-ocr build data
```

## A valid answer can still be wrong

The first version trusted anything that matched the schema. A receipt dated `2020-00-00` matches. So does one whose lines do not add up to what was paid.

Now a doubtful receipt is not booked. It goes to a `Revisar` sheet with the reason, for a person to look at:

| Check | Why |
|---|---|
| Lines add up to the total | A gap of 4 to 17 % is marked `(VAT?)`: wholesale invoices list net prices, which would understate every category |
| The date exists | Faded thermal paper produces dates like `2020-00-00` |
| There is a receipt number | Without it, a duplicate cannot be recognised |
| Not already booked | Same vendor, number, date and total, even if two chapters uploaded it |

## Other decisions

- **Results are stored by the hash of the photo.** Running a batch again, or uploading a renamed copy, costs no model call.
- **Free-tier quotas are per model**, so [`scan.py`](src/bokatas_ocr/scan.py) moves on to the next model when one fails. One unreadable photo does not stop the batch.
- **File types come from the bytes**, because extensions are often wrong.
- **Amounts are added in integer cents**, and a product name that starts with `=` cannot become a formula.

MIT. Built by [Miguel Martín Vieira](https://github.com/MiguelMartinVieira).
