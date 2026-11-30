"""``vlmdoc-run``: send a split to a backend and keep every reply.

Each reply is appended as soon as it arrives, keyed by document and image variant,
so an interrupted run continues where it stopped. The settings are stored beside
the replies and a run refuses to resume under different ones.

    vlmdoc-run --set synth:dev --backend mlx:qwen3vl-4b --name qwen3vl-4b
"""

from __future__ import annotations

import argparse
import json
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from vlmdoc.backends import Backend, make_backend
from vlmdoc.config import Config, load_config
from vlmdoc.generate import load_labels
from vlmdoc.images import load_image
from vlmdoc.prompts import CHOSEN, STYLES, prompt_sha, prompt_text, styles_for

TASK_OF = {"synth": "invoice", "cord": "receipt"}


@dataclass(frozen=True)
class Item:
    doc_id: str
    variant: str
    path: Path

    @property
    def key(self) -> tuple[str, str]:
        return self.doc_id, self.variant


def split_set(name: str) -> tuple[str, str]:
    """ "synth:test" -> ("synth", "test")."""
    source, _, split = name.partition(":")
    if source not in TASK_OF or not split:
        raise ValueError(f"expected synth:<split> or cord:<split>, got {name!r}")
    return source, split


def set_folder(config: Config, name: str) -> Path:
    source, split = split_set(name)
    root = config.synth.out_dir if source == "synth" else config.cord.out_dir
    return Path(root) / split


def load_items(
    folder: Path,
    variants: Sequence[str] | None = None,
    limit: int | None = None,
    skip: int = 0,
) -> list[Item]:
    """Document by document, so any finished prefix covers all variants of its documents.

    ``skip`` leaves out the first documents; ``limit`` then counts from there.
    """
    items = []
    for row in load_labels(folder)[skip:][:limit]:
        for variant, image in row["images"].items():
            if variants is None or variant in variants:
                items.append(Item(row["id"], variant, folder / image))
    return items


def read_replies(path: Path) -> list[dict]:
    """Stored replies. A last line cut off by a killed process is ignored."""
    if not path.is_file():
        return []
    lines = [line for line in path.read_text(encoding="utf-8").split("\n") if line.strip()]
    rows = []
    for number, line in enumerate(lines, 1):
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            if number != len(lines):
                raise ValueError(f"{path}: line {number} is not JSON") from None
    return rows


def _check_settings(path: Path, settings: dict) -> None:
    if path.is_file():
        stored = json.loads(path.read_text(encoding="utf-8"))
        changed = sorted(k for k in settings if stored.get(k) != settings[k])
        if changed:
            raise ValueError(
                f"{path} was written with different {', '.join(changed)}; use another --name"
            )
    else:
        path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")


def run(
    backend: Backend,
    items: Sequence[Item],
    prompt: str,
    max_pixels: int,
    out: Path,
    settings: dict,
    log_every: int = 20,
    warmup: bool = True,
) -> int:
    """Run the items not yet in ``out``; return how many were newly done."""
    out.parent.mkdir(parents=True, exist_ok=True)
    _check_settings(out.with_suffix(".meta.json"), settings)
    stored = read_replies(out)
    done = {(row["id"], row["variant"]) for row in stored}
    todo = [item for item in items if item.key not in done]
    if not todo:
        return 0
    # rewrite so a half-written last line cannot glue itself to the next reply
    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in stored), "utf-8")
    if warmup:  # the first local request compiles kernels; keep it out of the timings
        backend.extract(load_image(todo[0].path, max_pixels), prompt)
    start = time.perf_counter()
    with out.open("a", encoding="utf-8") as handle:
        for number, item in enumerate(todo, 1):
            image = load_image(item.path, max_pixels)
            completion = backend.extract(image, prompt)
            row = {
                "id": item.doc_id,
                "variant": item.variant,
                "image_size": list(image.size),
                **completion.as_dict(),
            }
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
            handle.flush()
            if log_every and (number % log_every == 0 or number == len(todo)):
                each = (time.perf_counter() - start) / number
                left = each * (len(todo) - number) / 60
                print(
                    f"{out.parent.name}/{out.stem}: {number}/{len(todo)}, "
                    f"{each:.1f} s each, about {left:.0f} min left",
                    flush=True,
                )
    return len(todo)


def run_path(config: Config, name: str, set_name: str) -> Path:
    return Path(config.run.out_dir) / name / f"{set_name.replace(':', '-')}.jsonl"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--config", default="configs/default.yaml")
    parser.add_argument("--set", nargs="+", required=True, dest="sets", help="synth:test, ...")
    parser.add_argument("--backend", required=True, help="mlx:<model>, anthropic[:model] or fake")
    parser.add_argument("--name", required=True, help="folder under run.out_dir")
    parser.add_argument("--prompt", choices=STYLES, help="default: the one chosen on dev")
    parser.add_argument("--variants", nargs="+", help="default: every variant")
    parser.add_argument("--limit", type=int, help="at most N documents of each set")
    parser.add_argument("--skip", type=int, default=0, help="leave out the first N documents")
    args = parser.parse_args(argv)
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")
    if args.skip < 0:
        parser.error("--skip cannot be negative")
    config = load_config(args.config)
    plan = []
    for name in args.sets:  # fail on a missing split before loading any model
        source, _ = split_set(name)
        folder = set_folder(config, name)
        variants = args.variants if source == "synth" else None
        task = TASK_OF[source]
        if args.prompt and args.prompt not in styles_for(task):
            parser.error(f"there is no {args.prompt!r} prompt for the {task} task")
        plan.append((name, task, load_items(folder, variants, args.limit, args.skip)))
    backend = make_backend(args.backend, config.run)
    for name, task, items in plan:
        out = run_path(config, args.name, name)
        style = args.prompt or CHOSEN[task]
        settings = {
            "backend": backend.name,
            "set": name,
            "prompt": style,
            "prompt_sha": prompt_sha(task, style),
            "max_pixels": config.run.max_pixels,
            "max_tokens": config.run.max_tokens,
        }
        new = run(
            backend,
            items,
            prompt_text(task, style),
            config.run.max_pixels,
            out,
            settings,
        )
        print(f"{out}: {new} new, {len(read_replies(out))} stored", flush=True)


if __name__ == "__main__":
    main()
