"""``vlmdoc-errors``: say what kind of mistake each wrong value is.

Synthetic invoices are rebuilt from their seed, so a wrong value can be traced to
the other text it was copied from. Receipts have no such record; there the
categories describe how far the value is from the label.

    vlmdoc-errors --names qwen3vl-2b qwen3vl-4b --set synth:test cord:test
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from collections.abc import Mapping, Sequence
from difflib import SequenceMatcher
from pathlib import Path

from vlmdoc.config import load_config
from vlmdoc.generate import load_labels
from vlmdoc.normalize import code_key, is_blank, parse_date, parse_number, text_key
from vlmdoc.runner import TASK_OF, read_replies, set_folder, split_set
from vlmdoc.schema import ITEM_FIELDS, RECEIPT_FIELDS, SCALAR_FIELDS, parse_reply
from vlmdoc.score import compare, match_rows
from vlmdoc.synth.records import Record, sample_record

CLOSE = 0.8  # text this similar counts as a slip, not a different value


def _close(a: object, b: object) -> bool:
    return SequenceMatcher(None, text_key(a), text_key(b), autojunk=False).ratio() >= CLOSE


def _zero_for_o(a: object, b: object) -> bool:
    return code_key(a).replace("o", "0") == code_key(b).replace("o", "0")


def _date_kind(truth: object, predicted: object, record: Record | None) -> str:
    got = parse_date(predicted)
    if got is None:
        return "not in ISO form"
    expected = parse_date(truth)
    if expected and (got.year, got.month, got.day) == (
        expected.year,
        expected.day,
        expected.month,
    ):
        return "day and month swapped"
    if record and got == record.order_date:
        return "order date"
    if record and got == record.invoice_date:
        return "invoice date repeated"
    return "other date"


def _source(predicted: object, record: Record) -> str | None:
    """The printed text, not asked for in this field, that a wrong value matches."""
    key = code_key(predicted)
    others = {
        "ship-to company": record.ship_to,
        "vendor name": record.truth["vendor_name"],
        "customer number": record.customer_number,
        "invoice number": record.truth["invoice_number"],
    }
    for label, value in others.items():
        if key == code_key(value):
            return label
    return None


def categorise(kind: str, truth: object, predicted: object, record: Record | None = None) -> str:
    """One label for a field that scored as wrong, missed or invented."""
    if is_blank(predicted):
        return "missed"
    if kind == "date":
        label = _date_kind(truth, predicted, record)
        return f"invented: {label}" if is_blank(truth) else label
    source = _source(predicted, record) if record and kind in ("text", "code") else None
    if is_blank(truth):
        return f"invented: {source or 'other'}"
    if source:
        return f"took the {source}"
    if kind == "code" and _zero_for_o(truth, predicted):
        return "letter O and zero mixed up"
    if kind in ("text", "code"):
        return "near miss" if _close(truth, predicted) else "different text"
    if kind in ("money", "number"):
        a, b = parse_number(truth), parse_number(predicted)
        if a is None or b is None:
            return "not a number"
        if a and b and (a == b * 1000 or b == a * 1000):
            return "off by a factor of 1000"
        return "wrong number"
    return "other"


def document_errors(
    truth: Mapping, data: Mapping | None, task: str, record: Record | None = None
) -> list[tuple[str, str]]:
    """(field, category) for every error in one reply."""
    if data is None:
        return [("reply", "no readable JSON")]
    scalars = SCALAR_FIELDS if task == "invoice" else {name: "money" for name in RECEIPT_FIELDS}
    labelled_only = task == "receipt"
    errors = []
    for name, kind in scalars.items():
        counts = compare(kind, truth.get(name), data.get(name), labelled_only)
        if counts.fp or counts.fn:
            errors.append((name, categorise(kind, truth.get(name), data.get(name), record)))
    expected = [r for r in truth.get("line_items") or [] if isinstance(r, Mapping)]
    listed = data.get("line_items")
    got = [r for r in listed if isinstance(r, Mapping)] if isinstance(listed, list) else []
    for t, p in match_rows(expected, got, ITEM_FIELDS):
        if t is None:
            errors.append(("line_items.row", "extra row"))
        elif p is None:
            errors.append(("line_items.row", "missing row"))
        else:
            for name, kind in ITEM_FIELDS.items():
                a, b = expected[t].get(name), got[p].get(name)
                counts = compare(kind, a, b, labelled_only)
                if counts.fp or counts.fn:
                    errors.append((f"line_items.{name}", categorise(kind, a, b)))
    return errors


def analyse(labels: Sequence[Mapping], replies: Sequence[Mapping], source: str) -> dict:
    by_id = {label["id"]: label for label in labels}
    task = TASK_OF[source]
    counts: Counter = Counter()
    wrong = 0
    for reply in replies:
        label = by_id[reply["id"]]
        record = sample_record(label["seed"]) if source == "synth" else None
        data = parse_reply(reply["text"], task).data
        found = document_errors(label["truth"], data, task, record)
        wrong += bool(found)
        counts.update(found)
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return {
        "images": len(replies),
        "wrong_images": wrong,
        "errors": sum(counts.values()),
        "categories": [{"field": f, "category": c, "count": n} for (f, c), n in ranked],
    }


def render(results: list[dict], top: int) -> str:
    lines = [
        "# What goes wrong",
        "",
        "Written by `vlmdoc-errors`. Each wrong, missed or invented value gets one label.",
        f"Near miss: text at least {CLOSE:.0%} similar to the true value. The tables list the",
        f"{top} most common labels per run; the JSON file has all of them.",
        "",
    ]
    for r in results:
        lines += [
            f"## {r['run']}, {r['set']}",
            "",
            f"{r['errors']} errors in {r['wrong_images']} of {r['images']} images.",
            "",
            "| field | what happened | count |",
            "|---|---|---|",
        ]
        lines += [
            f"| {c['field']} | {c['category']} | {c['count']} |" for c in r["categories"][:top]
        ]
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--config", default="configs/default.yaml")
    parser.add_argument("--names", nargs="+", required=True)
    parser.add_argument("--set", nargs="+", required=True, dest="sets")
    parser.add_argument("--runs-dir", default="reports/runs")
    parser.add_argument("--out", default="reports/error_analysis")
    parser.add_argument("--top", type=int, default=12)
    args = parser.parse_args(argv)
    config = load_config(args.config)
    results = []
    for set_name in args.sets:
        source, _ = split_set(set_name)
        labels = load_labels(set_folder(config, set_name))
        for name in args.names:
            path = Path(args.runs_dir) / name / f"{set_name.replace(':', '-')}.jsonl"
            replies = read_replies(path)
            if not replies:
                raise FileNotFoundError(f"no replies in {path}")
            results.append({"run": name, "set": set_name, **analyse(labels, replies, source)})
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.with_suffix(".md").write_text(render(results, args.top), encoding="utf-8")
    out.with_suffix(".json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out.with_suffix('.md')}")


if __name__ == "__main__":
    main()
