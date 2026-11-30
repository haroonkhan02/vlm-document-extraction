"""``vlmdoc-checks``: how well do the self-consistency checks find wrong documents?

For each stored reply: was the document flagged (schema or arithmetic), and was
anything in it actually wrong?

    vlmdoc-checks --names qwen3vl-2b qwen3vl-4b --set synth:test --runs-dir reports/runs
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Mapping, Sequence
from pathlib import Path

from vlmdoc.checks import failed_checks
from vlmdoc.config import load_config
from vlmdoc.evaluate import score_reply
from vlmdoc.generate import load_labels
from vlmdoc.runner import TASK_OF, read_replies, set_folder, split_set
from vlmdoc.schema import parse_reply

SIGNALS = ("schema", "arithmetic", "either")


def judge_reply(truth: Mapping, text: str, task: str) -> dict[str, bool]:
    score, _, schema_valid = score_reply(truth, text, task)
    data = parse_reply(text, task).data
    schema = not schema_valid
    arithmetic = data is None or bool(failed_checks(data, task))
    return {
        "wrong": not score.exact,
        "schema": schema,
        "arithmetic": arithmetic,
        "either": schema or arithmetic,
    }


def tally(rows: Sequence[Mapping[str, bool]]) -> dict:
    """Per signal: how many it flags, and how many of those and of the wrong ones it hits."""
    wrong = sum(r["wrong"] for r in rows)
    result: dict = {"images": len(rows), "wrong": wrong, "signals": {}}
    for signal in SIGNALS:
        flagged = sum(r[signal] for r in rows)
        caught = sum(r[signal] and r["wrong"] for r in rows)
        result["signals"][signal] = {
            "flagged": flagged,
            "caught": caught,
            "precision": caught / flagged if flagged else None,
            "recall": caught / wrong if wrong else None,
            "wrong_but_passed": wrong - caught,
        }
    return result


def _share(value: float | None) -> str:
    return "–" if value is None else f"{100 * value:.1f} %"


def render(results: list[dict]) -> str:
    lines = [
        "# Finding wrong documents without ground truth",
        "",
        "Written by `vlmdoc-checks`. A document is wrong if any value is wrong, missing or",
        "invented. `schema` flags replies that break the output schema; `arithmetic` flags",
        "rows, sums, tax or dates that contradict each other (`src/vlmdoc/checks.py`).",
        "",
    ]
    for r in results:
        lines += [
            f"## {r['run']}, {r['set']}",
            "",
            f"{r['images']} images, {r['wrong']} with at least one error.",
            "",
            "| signal | flagged | flagged and wrong | precision | wrong documents found |",
            "|---|---|---|---|---|",
        ]
        for name, s in r["signals"].items():
            lines.append(
                f"| {name} | {s['flagged']} | {s['caught']} | {_share(s['precision'])} "
                f"| {_share(s['recall'])} |"
            )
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
    parser.add_argument("--out", default="reports/consistency_checks")
    args = parser.parse_args(argv)
    config = load_config(args.config)
    results = []
    for set_name in args.sets:
        source, _ = split_set(set_name)
        task = TASK_OF[source]
        truth = {r["id"]: r["truth"] for r in load_labels(set_folder(config, set_name))}
        for name in args.names:
            path = Path(args.runs_dir) / name / f"{set_name.replace(':', '-')}.jsonl"
            replies = read_replies(path)
            if not replies:
                raise FileNotFoundError(f"no replies in {path}")
            rows = [judge_reply(truth[r["id"]], r["text"], task) for r in replies]
            results.append({"run": name, "set": set_name, **tally(rows)})
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.with_suffix(".md").write_text(render(results), encoding="utf-8")
    out.with_suffix(".json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out.with_suffix('.md')}")


if __name__ == "__main__":
    main()
