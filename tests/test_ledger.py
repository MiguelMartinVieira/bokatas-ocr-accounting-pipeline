from pathlib import Path

import pytest
from openpyxl import load_workbook

from bokatas_ocr.cli import main
from bokatas_ocr.ledger import build, problems, totals, vendor_name
from bokatas_ocr.scan import mime_type
from bokatas_ocr.schema import Receipt

SAMPLES = Path(__file__).parent.parent / "samples"


def receipt(**change) -> Receipt:
    line = {"category": "Bebidas", "description": "Agua", "amount": 10.0}
    base = {"date": "2026-03-12", "vendor": "Dia", "number": "1", "total": 10.0, "lines": [line]}
    return Receipt.model_validate(base | change)


@pytest.mark.parametrize(
    ("raw", "name"),
    [("MERCADONA, S.A.", "Mercadona"), ("Supermercados DIA", "Dia"), ("Media Markt", "Media Markt"),
     ("Horno Pérez S.L.U.", "Horno Pérez"), ("Casa", "Casa")],
)  # fmt: skip
def test_vendor_name(raw, name):
    assert vendor_name(raw) == name


@pytest.mark.parametrize(
    ("change", "problem"),
    [({}, None), ({"total": 11.0}, "VAT?"), ({"total": 50.0}, "differ"), ({"total": 9.0}, "differ"),
     ({"date": "2020-00-00"}, "date"), ({"number": None}, "number"), ({"lines": []}, "differ")],
)  # fmt: skip
def test_well_formed_but_wrong_answers_are_caught(change, problem):
    found = problems(receipt(**change))
    assert (not found) if problem is None else problem in found[0]


def test_the_same_receipt_is_booked_once_even_from_two_sites():
    rows, review = build([("A", receipt()), ("B", receipt(vendor="DIA, S.A."))])
    assert len(rows) == 1 and "already booked" in review[0][1]


def test_file_type_comes_from_the_content():
    assert mime_type(b"\x00\x00\x00\x18ftypheic") == "image/heic"
    with pytest.raises(ValueError):
        mime_type(b"hello")


def test_build_writes_a_workbook_that_adds_up(tmp_path, capsys):
    out = tmp_path / "x.xlsx"
    assert main(["build", str(SAMPLES), "--out", str(out)]) == 0
    assert "3 booked, 3 to review" in capsys.readouterr().out
    book = load_workbook(out)
    spent = sum(r[6] for r in book["Gastos"].iter_rows(min_row=2, values_only=True))
    summary = sum(sum(r[1:]) for r in book["Resumen"].iter_rows(min_row=2, values_only=True))
    assert round(spent, 2) == round(summary, 2) == 98.20
    assert book["Revisar"].max_row == 4


def test_a_product_name_cannot_become_a_formula(tmp_path):
    from bokatas_ocr.ledger import write

    line = {"category": "Otros", "description": "=1+1", "amount": 10.0}
    rows, _ = build([("A", receipt(lines=[line]))])
    write(tmp_path / "x.xlsx", rows, [])
    assert load_workbook(tmp_path / "x.xlsx")["Gastos"]["F2"].value == "'=1+1"
    assert totals(rows)["Otros"]["A"] == 1000


def test_one_unreadable_photo_does_not_stop_the_batch(tmp_path, monkeypatch, capsys):
    from bokatas_ocr import scan

    def fake(path):
        if path.name == "bad.jpg":
            raise RuntimeError("no model could read it")
        return receipt()

    monkeypatch.setattr(scan, "scan", fake)
    for name in ("bad.jpg", "good.jpg", "copy of good.jpg"):
        (tmp_path / name).write_bytes(b"bad" if name == "bad.jpg" else b"good")
    files = [str(tmp_path / n) for n in ("bad.jpg", "good.jpg", "copy of good.jpg")]
    assert main(["scan", *files, "--site", "A", "--data", str(tmp_path / "data")]) == 1
    assert len(list((tmp_path / "data").glob("A/*.json"))) == 1
    assert "already read" in capsys.readouterr().out
