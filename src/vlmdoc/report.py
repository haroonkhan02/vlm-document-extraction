"""``vlmdoc-report``: turn stored replies into tables.

Runs are compared on the images they all finished. The replies are copied next to
the report, so the numbers can be recomputed without running a model:

    vlmdoc-report --names qwen3vl-2b qwen3vl-4b --set synth:test cord:test
    vlmdoc-report --names qwen3vl-2b qwen3vl-4b --set synth:test --runs-dir reports/runs
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from vlmdoc.config import Config, load_config
from vlmdoc.evaluate import Scored, grouped_f1, metrics, paired_difference, score_replies
from vlmdoc.generate import load_labels
from vlmdoc.runner import TASK_OF, read_replies, set_folder, split_set

KEPT = (
    "id",
    "variant",
    "image_size",
    "text",
    "model",
    "input_tokens",
    "output_tokens",
    "latency_s",
    "ttft_s",
    "stop_reason",
    "cost_usd",
)


def reply_file(runs_dir: Path, name: str, set_name: str) -> Path:
    return runs_dir / name / f"{set_name.replace(':', '-')}.jsonl"


def export(source: Path, target: Path) -> None:
    """Copy the replies and their settings, keeping only the fields scoring needs."""
    rows = [{k: row[k] for k in KEPT if k in row} for row in read_replies(source)]
    target.parent.mkdir(parents=True, exist_ok=True)
    text = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    meta = source.with_suffix(".meta.json")
    settings = meta.read_text(encoding="utf-8") if meta.is_file() else None
    target.write_text(text, encoding="utf-8")
    if settings is not None:
        target.with_suffix(".meta.json").write_text(settings, encoding="utf-8")


def common_images(runs: dict[str, list[Scored]]) -> dict[str, list[Scored]]:
    shared = set.intersection(*({s.key for s in items} for items in runs.values()))
    if not shared:
        raise ValueError("the runs have no images in common")
    return {name: [s for s in items if s.key in shared] for name, items in runs.items()}


def evaluate_set(config: Config, runs_dir: Path, names: list[str], set_name: str) -> dict:
    source, _ = split_set(set_name)
    labels = load_labels(set_folder(config, set_name))
    runs, stored = {}, {}
    for name in names:
        path = reply_file(runs_dir, name, set_name)
        rows = read_replies(path)
        if not rows:
            raise FileNotFoundError(f"no replies in {path}")
        stored[name] = len(rows)
        runs[name] = score_replies(rows, labels, TASK_OF[source])
    runs = common_images(runs)
    result: dict = {"set": set_name, "stored": stored, "runs": {}, "comparisons": []}
    for name, items in runs.items():
        result["runs"][name] = metrics(items) | {
            "by_variant": grouped_f1(items, "variant"),
            "by_layout": grouped_f1(items, "layout"),
        }
    base = names[0]
    for name in names[1:]:
        difference, low, high = paired_difference(runs[base], runs[name])
        result["comparisons"].append(
            {"base": base, "other": name, "difference": difference, "low": low, "high": high}
        )
    return result


def _table(header: list[str], rows: list[list[str]]) -> list[str]:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    return lines + ["| " + " | ".join(row) + " |" for row in rows] + [""]


def _share(count: int, total: int) -> str:
    return f"{100 * count / total:.1f} %"


def _number(value: float | None) -> str:
    return "–" if value is None else f"{value:.3f}"


def section(result: dict) -> list[str]:
    runs = result["runs"]
    first = next(iter(runs.values()))
    lines = [
        f"## {result['set']}",
        "",
        f"{first['images']} images of {first['documents']} documents.",
        "",
    ]
    lines += _table(
        ["run", "JSON", "schema", "precision", "recall", "F1 (95 % CI)", "row F1", "exact", "s"],
        [
            [
                name,
                _share(m["parsed"], m["images"]),
                _share(m["schema_valid"], m["images"]),
                _number(m["precision"]),
                _number(m["recall"]),
                f"{m['f1']:.3f} ({m['f1_low']:.3f}–{m['f1_high']:.3f})",
                _number(m["row_f1"]),
                _share(m["exact"], m["images"]),
                f"{m['median_latency_s']:.1f}",
            ]
            for name, m in runs.items()
        ],
    )
    lines += [
        "JSON: a JSON object was found. Schema: it also has every key with the right type.",
        "Exact: nothing wrong, missing or invented. s: median seconds per image.",
        "",
    ]
    for key, title in (("by_variant", "image variant"), ("by_layout", "layout")):
        groups = list(first[key])
        if len(groups) > 1:
            lines += [f"F1 by {title} (images in brackets):", ""]
            lines += _table(
                ["run", *(f"{g} ({first[key][g][1]})" for g in groups)],
                [[name, *(_number(m[key][g][0]) for g in groups)] for name, m in runs.items()],
            )
    lines += ["F1 by field (true values in brackets):", ""]
    lines += _table(
        ["field", *runs],
        [
            [
                f"{field} ({counts['tp'] + counts['fn']})",
                *(_number(m["fields"][field]["f1"]) for m in runs.values()),
            ]
            for field, counts in first["fields"].items()
        ],
    )
    for c in result["comparisons"]:
        lines.append(
            f"- {c['other']} minus {c['base']}: F1 {c['difference']:+.3f} "
            f"(95 % CI {c['low']:+.3f} to {c['high']:+.3f}, paired by document)"
        )
    cut = {name: m["cut_off"] for name, m in runs.items() if m["cut_off"]}
    if cut:
        lines.append(f"- Replies cut off at the token limit: {cut}")
    return [*lines, ""]


def render(results: list[dict], title: str) -> str:
    lines = [f"# {title}", "", "Written by `vlmdoc-report`.", ""]
    for result in results:
        lines += section(result)
    return "\n".join(lines).rstrip() + "\n"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--config", default="configs/default.yaml")
    parser.add_argument("--names", nargs="+", required=True, help="the first is the baseline")
    parser.add_argument("--set", nargs="+", required=True, dest="sets")
    parser.add_argument("--runs-dir", help="default: run.out_dir")
    parser.add_argument("--out", default="reports/results", help="path without extension")
    parser.add_argument("--title", default="Results")
    parser.add_argument("--export", default="reports/runs", help="'' to skip copying replies")
    args = parser.parse_args(argv)
    config = load_config(args.config)
    runs_dir = Path(args.runs_dir or config.run.out_dir)
    results = [evaluate_set(config, runs_dir, args.names, name) for name in args.sets]
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.with_suffix(".md").write_text(render(results, args.title), encoding="utf-8")
    out.with_suffix(".json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    if args.export and Path(args.export).resolve() != runs_dir.resolve():
        for name in args.names:
            for set_name in args.sets:
                export(
                    reply_file(runs_dir, name, set_name),
                    reply_file(Path(args.export), name, set_name),
                )
    print(f"wrote {out.with_suffix('.md')}")


if __name__ == "__main__":
    main()
