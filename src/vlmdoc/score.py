"""Field-level precision and recall for extracted documents.

Counting rules, per field:

* true value, same predicted value: true positive
* true value, different predicted value: false positive and false negative
* true value, nothing predicted: false negative
* no true value, something predicted: false positive (an invented value)
* no true value, nothing predicted: true negative (ignored by precision and recall)

Line items are matched one to one before their fields are compared, so order does
not matter and one missed row does not shift all the rows after it.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from difflib import SequenceMatcher

import numpy as np
from scipy.optimize import linear_sum_assignment

from vlmdoc.normalize import is_blank, text_key, values_equal
from vlmdoc.schema import ITEM_FIELDS, SCALAR_FIELDS

ITEM_PREFIX = "line_items."
ROW = "line_items.row"


@dataclass(frozen=True)
class Counts:
    tp: int = 0
    fp: int = 0
    fn: int = 0
    tn: int = 0

    def __add__(self, other: Counts) -> Counts:
        return Counts(
            self.tp + other.tp, self.fp + other.fp, self.fn + other.fn, self.tn + other.tn
        )

    @property
    def precision(self) -> float | None:
        return self.tp / (self.tp + self.fp) if self.tp + self.fp else None

    @property
    def recall(self) -> float | None:
        return self.tp / (self.tp + self.fn) if self.tp + self.fn else None

    @property
    def f1(self) -> float | None:
        denominator = 2 * self.tp + self.fp + self.fn
        return 2 * self.tp / denominator if denominator else None


@dataclass(frozen=True)
class DocScore:
    fields: dict[str, Counts]  # scalar fields, "line_items.<field>" and "line_items.row"
    exact: bool  # nothing wrong, missing or invented anywhere in the document

    def total(self) -> Counts:
        """Micro-average over values; whole-row counts are not added twice."""
        return sum_counts(c for name, c in self.fields.items() if name != ROW)


def sum_counts(counts: Iterable[Counts]) -> Counts:
    total = Counts()
    for item in counts:
        total = total + item
    return total


def compare(kind: str, truth: object, predicted: object, ignore_unannotated: bool) -> Counts:
    if is_blank(truth):
        if is_blank(predicted):
            return Counts(tn=1)
        return Counts() if ignore_unannotated else Counts(fp=1)
    if is_blank(predicted):
        return Counts(fn=1)
    if values_equal(kind, truth, predicted):
        return Counts(tp=1)
    return Counts(fp=1, fn=1)


def _rows(document: Mapping | None) -> list[Mapping]:
    rows = (document or {}).get("line_items")
    if not isinstance(rows, list):
        return []
    return [row for row in rows if isinstance(row, Mapping)]


def _similarity(truth: Mapping, predicted: Mapping, item_fields: Mapping[str, str]) -> float:
    """Matching fields count most; description likeness only breaks ties."""
    equal = sum(
        not is_blank(truth.get(name))
        and not is_blank(predicted.get(name))
        and values_equal(kind, truth[name], predicted[name])
        for name, kind in item_fields.items()
    )
    a, b = truth.get("description"), predicted.get("description")
    likeness = 0.0
    if not is_blank(a) and not is_blank(b):
        likeness = SequenceMatcher(None, text_key(a), text_key(b), autojunk=False).ratio()
    return equal + 0.5 * likeness


def match_rows(
    truth: list[Mapping], predicted: list[Mapping], item_fields: Mapping[str, str]
) -> list[tuple[int | None, int | None]]:
    """One-to-one (truth index, predicted index) pairs maximising total similarity."""
    pairs: list[tuple[int | None, int | None]] = []
    if truth and predicted:
        gain = np.array([[_similarity(t, p, item_fields) for p in predicted] for t in truth])
        rows, cols = linear_sum_assignment(gain, maximize=True)
        pairs = [(int(r), int(c)) for r, c in zip(rows, cols, strict=True)]
    used_truth = {t for t, _ in pairs}
    used_predicted = {p for _, p in pairs}
    pairs += [(t, None) for t in range(len(truth)) if t not in used_truth]
    pairs += [(None, p) for p in range(len(predicted)) if p not in used_predicted]
    return pairs


def score_document(
    truth: Mapping,
    predicted: Mapping | None,
    scalar_fields: Mapping[str, str] = SCALAR_FIELDS,
    item_fields: Mapping[str, str] = ITEM_FIELDS,
    ignore_unannotated: bool = False,
) -> DocScore:
    """Score one prediction. ``predicted=None`` (unreadable reply) misses everything.

    ``ignore_unannotated`` is for real datasets that do not label every printed
    value: predictions for fields without a label are then not counted at all.
    Rows are always counted, since an extra row is an extra row.
    """
    prediction = predicted if isinstance(predicted, Mapping) else {}
    counts = {
        name: compare(kind, truth.get(name), prediction.get(name), ignore_unannotated)
        for name, kind in scalar_fields.items()
    }
    items = {name: Counts() for name in item_fields}
    row_counts = Counts()
    truth_rows, predicted_rows = _rows(truth), _rows(prediction)
    for t, p in match_rows(truth_rows, predicted_rows, item_fields):
        expected = truth_rows[t] if t is not None else {}
        got = predicted_rows[p] if p is not None else {}
        row = Counts()
        for name, kind in item_fields.items():
            ignore = ignore_unannotated and t is not None
            result = compare(kind, expected.get(name), got.get(name), ignore)
            items[name] = items[name] + result
            row = row + result
        if t is not None and p is not None and not (row.fp or row.fn):
            row_counts = row_counts + Counts(tp=1)
        else:
            row_counts = row_counts + Counts(fp=int(p is not None), fn=int(t is not None))
    counts.update({ITEM_PREFIX + name: c for name, c in items.items()})
    counts[ROW] = row_counts
    exact = predicted is not None and not any(c.fp or c.fn for c in counts.values())
    return DocScore(counts, exact)


@dataclass(frozen=True)
class Summary:
    documents: int
    exact: int
    fields: dict[str, Counts]
    overall: Counts


def summarise(scores: Iterable[DocScore]) -> Summary:
    scores = list(scores)
    if not scores:
        raise ValueError("no documents to summarise")
    names = list(dict.fromkeys(name for s in scores for name in s.fields))
    fields = {n: sum_counts(s.fields[n] for s in scores if n in s.fields) for n in names}
    return Summary(
        documents=len(scores),
        exact=sum(s.exact for s in scores),
        fields=fields,
        overall=sum_counts(s.total() for s in scores),
    )
