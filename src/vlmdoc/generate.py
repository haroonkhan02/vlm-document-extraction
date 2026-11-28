"""``vlmdoc-generate``: render the synthetic splits and their ground truth."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import matplotlib
import PIL

from vlmdoc.config import SplitConfig, SynthConfig, load_config
from vlmdoc.synth.degrade import JPEG_QUALITY, degrade
from vlmdoc.synth.layouts import render
from vlmdoc.synth.records import Record, sample_record


def split_plan(split: SplitConfig) -> list[tuple[int, str]]:
    """(seed, layout) per document, with the layouts taken in turn."""
    return [(split.seed + i, split.layouts[i % len(split.layouts)]) for i in range(split.count)]


def image_name(doc_id: str, variant: str) -> str:
    # clean pages stay lossless; the degraded ones carry their JPEG artefacts
    return f"{doc_id}_{variant}.{'png' if variant == 'clean' else 'jpg'}"


def label(doc_id: str, record: Record, layout: str, variants: tuple[str, ...]) -> dict:
    return {
        "id": doc_id,
        "seed": record.seed,
        "layout": layout,
        "locale": record.locale.code,
        "date_style": record.date_style,
        "images": {v: f"images/{image_name(doc_id, v)}" for v in variants},
        "truth": record.truth,
    }


def generate_split(
    name: str, config: SynthConfig, out_dir: Path, limit: int | None = None
) -> list[dict]:
    split = config.splits[name]
    folder = out_dir / name
    (folder / "images").mkdir(parents=True, exist_ok=True)
    labels = []
    for index, (seed, layout) in enumerate(split_plan(split)[:limit]):
        doc_id = f"{name}-{index:04d}"
        record = sample_record(seed)
        page = render(record, layout)
        problems = page.problems()
        if problems:
            raise RuntimeError(f"{doc_id} ({layout}, seed {seed}): {problems[0]}")
        for variant in config.variants:
            image = degrade(page.image, variant, seed)
            options = {"quality": JPEG_QUALITY[variant]} if variant in JPEG_QUALITY else {}
            image.save(folder / "images" / image_name(doc_id, variant), **options)
        labels.append(label(doc_id, record, layout, config.variants))
    lines = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in labels)
    (folder / "labels.jsonl").write_text(lines, encoding="utf-8")
    manifest = {
        "split": name,
        "documents": len(labels),
        "variants": list(config.variants),
        "seed": split.seed,
        "labels_sha256": hashlib.sha256(lines.encode()).hexdigest(),
        "pillow": PIL.__version__,
        "matplotlib": matplotlib.__version__,
    }
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return labels


def load_labels(folder: str | Path) -> list[dict]:
    path = Path(folder) / "labels.jsonl"
    if not path.is_file():
        raise FileNotFoundError(f"{path} not found: run vlmdoc-generate first")
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="configs/default.yaml")
    parser.add_argument("--split", nargs="+", help="default: every split in the config")
    parser.add_argument("--out", help="output folder (default: synth.out_dir)")
    parser.add_argument("--limit", type=int, help="only the first N documents of each split")
    args = parser.parse_args(argv)
    config = load_config(args.config).synth
    names = args.split or list(config.splits)
    unknown = sorted(set(names) - set(config.splits))
    if unknown:
        parser.error(f"unknown splits {unknown}; the config has {sorted(config.splits)}")
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")
    out_dir = Path(args.out or config.out_dir)
    for name in names:
        labels = generate_split(name, config, out_dir, args.limit)
        images = len(labels) * len(config.variants)
        print(f"{name}: {len(labels)} documents, {images} images in {out_dir / name}")


if __name__ == "__main__":
    main()
