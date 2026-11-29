"""Score stored replies against the labels.

Uncertainty comes from resampling documents, not images: the variants of one
invoice share their content and tend to succeed or fail together.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from statistics import median

import numpy as np

from vlmdoc.schema import RECEIPT_FIELDS, parse_reply
from vlmdoc.score import ROW, Counts, DocScore, score_document, sum_counts, summarise

RECEIPT_KINDS = dict.fromkeys(RECEIPT_FIELDS, "money")
BOOTSTRAP = 2000


@dataclass(frozen=True)
class Scored:
    doc_id: str
    variant: str
    layout: str | None
    score: DocScore
    parsed: bool  # a JSON object was found
    schema_valid: bool
    latency_s: float
    output_tokens: int
    stop_reason: str

    @property
    def key(self) -> tuple[str, str]:
        return self.doc_id, self.variant


def score_reply(truth: Mapping, text: str, task: str) -> tuple[DocScore, bool, bool]:
    reply = parse_reply(text, task)
    if task == "receipt":
        # CORD does not label every printed value, so extra values are not counted
        score = score_document(
            truth, reply.data, scalar_fields=RECEIPT_KINDS, ignore_unannotated=True
        )
    else:
        score = score_document(truth, reply.data)
    return score, reply.data is not None, reply.schema_valid


def score_replies(rows: Sequence[Mapping], labels: Sequence[Mapping], task: str) -> list[Scored]:
    by_id = {label["id"]: label for label in labels}
    scored = []
    for row in rows:
        if row["id"] not in by_id:
            raise ValueError(f"reply for unknown document {row['id']}")
        label = by_id[row["id"]]
        score, parsed, valid = score_reply(label["truth"], row["text"], task)
        scored.append(
            Scored(
                row["id"],
                row["variant"],
                label.get("layout"),
                score,
                parsed,
                valid,
                float(row.get("latency_s", 0.0)),
                int(row.get("output_tokens", 0)),
                row.get("stop_reason", "end_turn"),
            )
        )
    return scored


def _by_document(scored: Sequence[Scored]) -> tuple[list[str], np.ndarray]:
    """Per document: tp, fp, fn summed over its variants."""
    totals: dict[str, Counts] = {}
    for item in scored:
        totals[item.doc_id] = totals.get(item.doc_id, Counts()) + item.score.total()
    names = sorted(totals)
    return names, np.array([[totals[n].tp, totals[n].fp, totals[n].fn] for n in names], float)


def _f1(sums: np.ndarray) -> np.ndarray:
    tp, fp, fn = sums[..., 0], sums[..., 1], sums[..., 2]
    denominator = 2 * tp + fp + fn
    return np.divide(2 * tp, denominator, out=np.zeros_like(tp), where=denominator > 0)


def _draws(documents: int, samples: int, seed: int) -> np.ndarray:
    return np.random.default_rng(seed).integers(0, documents, size=(samples, documents))


def f1_interval(
    scored: Sequence[Scored], samples: int = BOOTSTRAP, seed: int = 0
) -> tuple[float, float]:
    """95 % bootstrap interval of the micro F1."""
    _, counts = _by_document(scored)
    values = _f1(counts[_draws(len(counts), samples, seed)].sum(axis=1))
    low, high = np.percentile(values, [2.5, 97.5])
    return float(low), float(high)


def paired_difference(
    first: Sequence[Scored], second: Sequence[Scored], samples: int = BOOTSTRAP, seed: int = 0
) -> tuple[float, float, float]:
    """F1(second) - F1(first) with a 95 % interval, resampling the same documents for both."""
    if sorted(s.key for s in first) != sorted(s.key for s in second):
        raise ValueError("the two runs must cover the same images")
    _, a = _by_document(first)
    _, b = _by_document(second)
    draws = _draws(len(a), samples, seed)
    values = _f1(b[draws].sum(axis=1)) - _f1(a[draws].sum(axis=1))
    low, high = np.percentile(values, [2.5, 97.5])
    point = float(_f1(b.sum(axis=0)) - _f1(a.sum(axis=0)))
    return point, float(low), float(high)


def metrics(scored: Sequence[Scored]) -> dict:
    summary = summarise(s.score for s in scored)
    rows = sum_counts(s.score.fields[ROW] for s in scored)
    low, high = f1_interval(scored)
    return {
        "images": len(scored),
        "documents": len({s.doc_id for s in scored}),
        "parsed": sum(s.parsed for s in scored),
        "schema_valid": sum(s.schema_valid for s in scored),
        "cut_off": sum(s.stop_reason == "max_tokens" for s in scored),
        "precision": summary.overall.precision or 0.0,
        "recall": summary.overall.recall or 0.0,
        "f1": summary.overall.f1 or 0.0,
        "f1_low": low,
        "f1_high": high,
        "row_f1": rows.f1 or 0.0,
        "exact": summary.exact,
        "median_latency_s": median(s.latency_s for s in scored),
        "median_output_tokens": median(s.output_tokens for s in scored),
        "fields": {
            name: {"f1": c.f1, "tp": c.tp, "fp": c.fp, "fn": c.fn}
            for name, c in summary.fields.items()
        },
    }


def grouped_f1(scored: Sequence[Scored], key: str) -> dict[str, tuple[float, int]]:
    """F1 and image count for each value of ``variant`` or ``layout``."""
    groups: dict[str, list[Scored]] = {}
    for item in scored:
        value = getattr(item, key)
        if value is not None:
            groups.setdefault(value, []).append(item)
    return {
        name: (summarise(s.score for s in items).overall.f1 or 0.0, len(items))
        for name, items in sorted(groups.items())
    }
