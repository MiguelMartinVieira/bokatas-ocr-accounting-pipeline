"""From validated receipts to a workbook, keeping doubtful ones visible.

A schema only proves that the answer has the right shape. These checks look for answers that are
well formed and wrong.
"""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font

from .schema import Receipt

VENDORS = {
    "mercadona": "Mercadona", "carrefour": "Carrefour", "alcampo": "Alcampo", "dia": "Dia",
    "lidl": "Lidl", "aldi": "Aldi", "consum": "Consum", "ahorramas": "Ahorramas",
    "el corte inglés": "El Corte Inglés", "makro": "Makro",
}  # fmt: skip


def vendor_name(raw: str) -> str:
    """'MERCADONA, S.A.' and 'Mercadona' are one vendor. 'Media Markt' is not 'Dia'."""
    for word, name in VENDORS.items():
        if re.search(rf"\b{word}\b", raw, re.I):
            return name
    plain = re.sub(r",?\s*\bS\.?\s?[AL]\.?(\s?U\.?)?\s*$", "", raw.strip(), flags=re.I)
    return plain.title() or "Sin proveedor"


def cents(euros: float) -> int:
    return round(euros * 100)


def problems(r: Receipt) -> list[str]:
    found = []
    try:
        date.fromisoformat(r.date)
    except ValueError:
        found.append(f"impossible date {r.date}")
    if not r.number:
        found.append("no receipt number")
    gap = cents(r.total) - sum(cents(line.amount) for line in r.lines)
    if gap:
        # 4 %, 10 % and 21 % are the Spanish VAT rates. A gap inside that range is usually an
        # invoice that lists net prices, which would understate every category.
        looks_like_vat = r.total > 0 and 0.038 <= gap / cents(r.total) <= 0.174
        found.append(f"lines differ from total by {gap / 100:.2f} €" + " (VAT?)" * looks_like_vat)
    return found


def build(receipts: list[tuple[str, Receipt]]) -> tuple[list[dict], list[tuple[str, str]]]:
    """Return (rows to book, receipts for a person to look at)."""
    rows, review, seen = [], [], set()
    for site, r in receipts:
        vendor = vendor_name(r.vendor)
        label = f"{site} · {vendor} · {r.number or 'no number'}"
        identity = (vendor, r.number, r.date, cents(r.total))
        found = problems(r)
        if r.number and identity in seen:
            found.append("already booked")
        if found:
            review.append((label, "; ".join(found)))
            continue
        seen.add(identity)
        rows += [
            {"date": r.date, "site": site, "vendor": vendor, "number": r.number,
             "category": line.category.value, "description": line.description,
             "cents": cents(line.amount)}
            for line in r.lines
        ]  # fmt: skip
    return rows, review


def totals(rows: list[dict]) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for row in rows:
        out[row["category"]][row["site"]] += row["cents"]
    return out


def write(path: Path, rows: list[dict], review: list[tuple[str, str]]) -> None:
    book = Workbook()

    def sheet(title: str, header: list[str], body: list[list]) -> None:
        ws = book.create_sheet(title)
        for row in [header, *body]:
            # A leading "=" in a product name must stay text, not become a formula.
            ws.append([f"'{v}" if isinstance(v, str) and v[:1] in "=+-@" else v for v in row])
        for cell in ws[1]:
            cell.font = Font(bold=True)
        ws.freeze_panes = "A2"

    sheet("Gastos", ["Fecha", "Sede", "Proveedor", "Número", "Categoría", "Concepto", "Importe €"],
          [[*list(r.values())[:-1], r["cents"] / 100] for r in rows])  # fmt: skip
    sites = sorted({r["site"] for r in rows})
    summary = [[c, *(by.get(s, 0) / 100 for s in sites)] for c, by in totals(rows).items()]
    sheet("Resumen", ["Categoría", *sites], summary)
    sheet("Revisar", ["Ticket", "Motivo"], [list(x) for x in review])
    del book["Sheet"]
    book.save(path)
