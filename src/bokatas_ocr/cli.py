"""bokatas-ocr scan <photo> --site <name> | build [folder]"""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

from .ledger import build, totals, write
from .schema import Receipt


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="bokatas-ocr", description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    s = sub.add_parser("scan", help="read receipts with Gemini (needs GEMINI_API_KEY)")
    s.add_argument("files", type=Path, nargs="+")
    s.add_argument("--site", required=True, help="chapter that made the purchase")
    s.add_argument("--data", type=Path, default=Path("data"))
    b = sub.add_parser("build", help="check the readings and write the workbook")
    b.add_argument("data", type=Path, nargs="?", default=Path("samples"))
    b.add_argument("--out", type=Path, default=Path("gastos.xlsx"))
    args = parser.parse_args(argv)

    if args.action == "scan":
        from .scan import scan

        failed = 0
        for file in args.files:
            # Named by content: rerunning a batch, or a renamed copy, costs no model call.
            key = hashlib.sha256(file.read_bytes()).hexdigest()[:16]
            target = args.data / args.site / f"{key}.json"
            if next(args.data.glob(f"*/{key}.json"), None):
                print(f"{file.name}: already read")
                continue
            try:
                receipt = scan(file)
            except (RuntimeError, ValueError) as exc:  # the rest of the batch still matters
                print(f"{file.name}: FAILED, {exc}")
                failed += 1
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(receipt.model_dump_json(indent=1) + "\n")
            print(f"{file.name}: {receipt.vendor} {receipt.total:.2f} €")
        return 1 if failed else 0

    files = sorted(args.data.glob("*/*.json"))
    rows, review = build([(f.parent.name, Receipt.model_validate_json(f.read_text()))
                          for f in files])  # fmt: skip
    write(args.out, rows, review)
    for category, by_site in totals(rows).items():
        print(f"{category:<24}{sum(by_site.values()) / 100:>9.2f} €")
    print(f"\n{len(files) - len(review)} booked, {len(review)} to review, saved in {args.out}")
    for label, why in review:
        print(f"  {label}: {why}")
    return 0
