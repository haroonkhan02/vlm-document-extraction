"""``vlmdoc-check``: facts about the datasets, and sanity checks of the scorer."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from decimal import Decimal
from pathlib import Path
from statistics import median

from vlmdoc.config import load_config
from vlmdoc.cord import SCALAR_FIELDS as CORD_FIELDS
from vlmdoc.cord import convert
from vlmdoc.generate import load_labels
from vlmdoc.schema import OPTIONAL_FIELDS, SCALAR_FIELDS, parse_reply
from vlmdoc.score import score_document, summarise
from vlmdoc.sheet import save_sheet
from vlmdoc.synth.records import sample_record

NUMERIC_SLASH = ("us_numeric", "uk_numeric")


def adds_up(truth: dict) -> bool:
    """Rows sum to the subtotal, and subtotal + shipping + tax is the total."""
    d = lambda value: Decimal(str(value or 0))  # noqa: E731
    rows = sum((d(row["amount"]) for row in truth["line_items"]), Decimal(0))
    return rows == d(truth["subtotal"]) and d(truth["total"]) == d(truth["subtotal"]) + d(
        truth["shipping"]
    ) + d(truth["tax_amount"])


def ambiguous_date(row: dict) -> bool:
    """A slash date that reads as two different days depending on the country."""
    if row["date_style"] not in NUMERIC_SLASH:
        return False
    _, month, day = row["truth"]["invoice_date"].split("-")
    return int(day) <= 12 and day != month


def blind_guess(labels: list[dict]) -> dict:
    """The best guess without looking: the most common value of each repetitive field."""
    guess: dict = {"line_items": []}
    for name in ("currency", "tax_rate"):
        guess[name] = Counter(row["truth"][name] for row in labels).most_common(1)[0][0]
    return guess


def scorer_checks(truths: list[dict], guess: dict) -> dict:
    """The true JSON must score 1.0 and an unreadable reply 0.0."""
    replies = [parse_reply(json.dumps(t)) for t in truths]
    oracle = summarise(score_document(t, r.data) for t, r in zip(truths, replies, strict=True))
    nothing = summarise(score_document(t, None) for t in truths)
    blind = summarise(score_document(t, guess) for t in truths)
    return {
        "schema_valid_truths": sum(r.schema_valid for r in replies),
        "oracle_f1": oracle.overall.f1,
        "oracle_exact": oracle.exact,
        "empty_recall": nothing.overall.recall,
        "blind_guess_f1": blind.overall.f1 or 0.0,
        "values": oracle.overall.tp,
    }


def synth_stats(labels: list[dict], guess: dict) -> dict:
    truths = [row["truth"] for row in labels]
    rows = [len(t["line_items"]) for t in truths]
    return {
        "documents": len(labels),
        "images": sum(len(row["images"]) for row in labels),
        "layouts": dict(sorted(Counter(row["layout"] for row in labels).items())),
        "locales": dict(sorted(Counter(row["locale"] for row in labels).items())),
        "line_items": sum(rows),
        "rows_per_document": {"min": min(rows), "median": median(rows), "max": max(rows)},
        "optional_present": {
            name: sum(t[name] is not None for t in truths)
            for name in SCALAR_FIELDS
            if name in OPTIONAL_FIELDS
        },
        "ambiguous_invoice_dates": sum(ambiguous_date(row) for row in labels),
        "totals_add_up": sum(adds_up(t) for t in truths),
        "scorer": scorer_checks(truths, guess),
    }


def cord_stats(labels: list[dict]) -> dict:
    truths = [row["truth"] for row in labels]
    rows = [len(t["line_items"]) for t in truths]
    items = [item for t in truths for item in t["line_items"]]
    sums = [
        abs(sum(r["amount"] for r in t["line_items"]) - t["subtotal"]) < 0.5
        for t in truths
        if t["subtotal"] is not None and all(r["amount"] is not None for r in t["line_items"])
    ]
    replies = summarise(score_document(t, t, CORD_FIELDS, ignore_unannotated=True) for t in truths)
    widths = [row["size"][0] for row in labels]
    heights = [row["size"][1] for row in labels]
    return {
        "receipts": len(labels),
        "line_items": len(items),
        "rows_per_receipt": {"min": min(rows), "median": median(rows), "max": max(rows)},
        "labelled": {n: sum(t[n] is not None for t in truths) for n in CORD_FIELDS},
        "item_fields_labelled": {
            n: sum(item[n] is not None for item in items)
            for n in ("description", "quantity", "unit_price", "amount")
        },
        "receipts_with_unpriced_sub_items": sum(r["unpriced_sub_items"] > 0 for r in labels),
        "rows_sum_to_subtotal": {"matching": sum(sums), "checked": len(sums)},
        "image_width": {"min": min(widths), "median": median(widths), "max": max(widths)},
        "image_height": {"min": min(heights), "median": median(heights), "max": max(heights)},
        "scorer": {"oracle_f1": replies.overall.f1, "values": replies.overall.tp},
    }


def cord_markdown(stats: dict[str, dict]) -> list[str]:
    names = list(stats)

    def row(title, value):
        return [title, *(value(stats[name]) for name in names)]

    spread = lambda values: " / ".join(f"{v:g}" for v in values.values())  # noqa: E731
    body = [
        row("receipts", lambda s: s["receipts"]),
        row("line items", lambda s: s["line_items"]),
        row("rows per receipt (min / median / max)", lambda s: spread(s["rows_per_receipt"])),
        *(row(f"receipts with `{f}`", lambda s, f=f: s["labelled"][f]) for f in CORD_FIELDS),
        *(
            row(f"rows with `{f}`", lambda s, f=f: s["item_fields_labelled"][f])
            for f in ("description", "quantity", "unit_price", "amount")
        ),
        row("receipts with unpriced sub-items", lambda s: s["receipts_with_unpriced_sub_items"]),
        row(
            "rows sum to the subtotal",
            lambda s: "{matching}/{checked}".format(**s["rows_sum_to_subtotal"]),
        ),
        row("image width in px (min / median / max)", lambda s: spread(s["image_width"])),
        row("image height in px (min / median / max)", lambda s: spread(s["image_height"])),
        row("labelled values", lambda s: s["scorer"]["values"]),
        row("scorer: F1 of the labels", lambda s: f"{s['scorer']['oracle_f1']:.3f}"),
    ]
    return ["## CORD v2 receipts", "", *_table(["", *names], body)]


def _table(header: list[str], rows: list[list]) -> list[str]:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    return lines + ["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows]


def _counts(values: dict) -> str:
    return ", ".join(f"{name} {count}" for name, count in values.items())


def synth_markdown(stats: dict[str, dict]) -> list[str]:
    names = list(stats)

    def row(title, value):
        return [title, *(value(stats[name]) for name in names)]

    body = [
        row("documents", lambda s: s["documents"]),
        row("images", lambda s: s["images"]),
        row("layouts", lambda s: _counts(s["layouts"])),
        row("locales", lambda s: _counts(s["locales"])),
        row("line items", lambda s: s["line_items"]),
        row(
            "rows per document (min / median / max)",
            lambda s: " / ".join(str(v) for v in s["rows_per_document"].values()),
        ),
        *(
            row(f"documents with `{field}`", lambda s, f=field: s["optional_present"][f])
            for field in sorted(OPTIONAL_FIELDS)
        ),
        row("ambiguous slash invoice dates", lambda s: s["ambiguous_invoice_dates"]),
        row("totals add up", lambda s: f"{s['totals_add_up']}/{s['documents']}"),
        row("labelled values", lambda s: s["scorer"]["values"]),
        row(
            "truth passes the schema",
            lambda s: f"{s['scorer']['schema_valid_truths']}/{s['documents']}",
        ),
        row("scorer: F1 of the true JSON", lambda s: f"{s['scorer']['oracle_f1']:.3f}"),
        row("scorer: recall of an empty reply", lambda s: f"{s['scorer']['empty_recall']:.3f}"),
        row("scorer: F1 of a blind guess", lambda s: f"{s['scorer']['blind_guess_f1']:.3f}"),
    ]
    return ["## Synthetic invoices", "", *_table(["", *names], body)]


def example_documents(labels: list[dict]) -> list[tuple[int, str]]:
    """The first document of each layout."""
    first: dict[str, int] = {}
    for row in labels:
        first.setdefault(row["layout"], row["seed"])
    return [(seed, layout) for layout, seed in first.items()]


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="configs/default.yaml")
    parser.add_argument("--reports", default="reports")
    parser.add_argument("--sheet", default="assets/samples.jpg")
    args = parser.parse_args(argv)
    config = load_config(args.config)

    splits = {n: load_labels(Path(config.synth.out_dir) / n) for n in config.synth.splits}
    for name, labels in splits.items():
        stale = [r for r in labels if sample_record(r["seed"]).truth != r["truth"]]
        if stale:
            raise SystemExit(f"{name}: labels do not match the generator; run vlmdoc-generate")
    # the blind guess learns from the first split (dev) only
    guess = blind_guess(next(iter(splits.values())))
    stats = {name: synth_stats(labels, guess) for name, labels in splits.items()}

    receipts = {}
    for name in sorted(config.cord.files):
        labels = load_labels(Path(config.cord.out_dir) / name)
        if any(convert(row["gt_parse"]) != row["truth"] for row in labels):
            raise SystemExit(f"cord {name}: labels are out of date; run vlmdoc-download")
        receipts[name] = cord_stats(labels)

    report = {"synthetic": stats, "cord": receipts}
    lines = ["# Data check", "", "Written by `vlmdoc-check`.", ""]
    lines += [*synth_markdown(stats), "", *cord_markdown(receipts)]
    out = Path(args.reports)
    out.mkdir(parents=True, exist_ok=True)
    (out / "data_check.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (out / "data_check.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    save_sheet(args.sheet, example_documents(list(splits.values())[-1]), config.synth.variants)
    print("\n".join(lines))


if __name__ == "__main__":
    main()
