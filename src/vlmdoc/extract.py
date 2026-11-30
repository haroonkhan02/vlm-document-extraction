"""``vlmdoc-extract``: read one invoice or receipt image into JSON.

Prints the extracted data and every reason to check it by hand (schema errors and
sums that do not add up).

    vlmdoc-extract invoice.png --task invoice --backend mlx:qwen3vl-4b
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from vlmdoc.backends import Backend, make_backend
from vlmdoc.checks import review
from vlmdoc.config import load_config
from vlmdoc.images import load_image
from vlmdoc.prompts import CHOSEN, TASKS, prompt_text, styles_for


def extract(backend: Backend, path: Path, task: str, style: str, max_pixels: int) -> dict:
    completion = backend.extract(load_image(path, max_pixels), prompt_text(task, style))
    data, reasons = review(completion.text, task)
    return {
        "image": path.name,
        "model": completion.model,
        "seconds": round(completion.latency_s, 2),
        "data": data,
        "check_by_hand": reasons,
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("image", type=Path)
    parser.add_argument("--config", default="configs/default.yaml")
    parser.add_argument("--task", choices=TASKS, default="invoice")
    parser.add_argument("--backend", default="mlx:qwen3vl-4b")
    parser.add_argument("--prompt", help="default: the one chosen on the dev split")
    args = parser.parse_args(argv)
    if not args.image.is_file():
        parser.error(f"no such image: {args.image}")
    style = args.prompt or CHOSEN[args.task]
    if style not in styles_for(args.task):
        parser.error(f"there is no {style!r} prompt for the {args.task} task")
    config = load_config(args.config)
    backend = make_backend(args.backend, config.run)
    result = extract(backend, args.image, args.task, style, config.run.max_pixels)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
