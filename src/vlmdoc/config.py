"""Typed configuration loaded from YAML. Mistakes fail at load time, not mid-run."""

from __future__ import annotations

from dataclasses import dataclass, fields
from pathlib import Path

import yaml

VARIANTS = ("clean", "scan", "photo")
LAYOUTS = ("classic", "modern", "compact", "letter")


class ConfigError(ValueError):
    """The configuration file is missing something or holds a bad value."""


@dataclass(frozen=True)
class SplitConfig:
    count: int
    seed: int
    layouts: tuple[str, ...]


@dataclass(frozen=True)
class SynthConfig:
    out_dir: str
    page_width: int
    page_height: int
    variants: tuple[str, ...]
    splits: dict[str, SplitConfig]


@dataclass(frozen=True)
class CordFile:
    path: str
    bytes: int
    sha256: str


@dataclass(frozen=True)
class CordConfig:
    out_dir: str
    repo: str
    revision: str
    files: dict[str, CordFile]


@dataclass(frozen=True)
class Config:
    synth: SynthConfig
    cord: CordConfig


def _build(cls, data: object, where: str):
    if not isinstance(data, dict):
        raise ConfigError(f"{where}: expected a mapping, got {type(data).__name__}")
    names = {f.name for f in fields(cls)}
    unknown = sorted(set(data) - names)
    missing = sorted(names - set(data))
    if unknown:
        raise ConfigError(f"{where}: unknown keys {unknown}")
    if missing:
        raise ConfigError(f"{where}: missing keys {missing}")
    return cls(**data)


def _choices(values: object, allowed: tuple[str, ...], where: str) -> tuple[str, ...]:
    if not isinstance(values, list) or not values:
        raise ConfigError(f"{where}: expected a non-empty list")
    bad = [v for v in values if v not in allowed]
    if bad:
        raise ConfigError(f"{where}: {bad} not in {list(allowed)}")
    if len(set(values)) != len(values):
        raise ConfigError(f"{where}: duplicate entries")
    return tuple(values)


def _split(data: object, where: str) -> SplitConfig:
    split = _build(SplitConfig, data, where)
    if not isinstance(split.count, int) or split.count < 1:
        raise ConfigError(f"{where}.count: expected a positive integer")
    layouts = _choices(split.layouts, LAYOUTS, f"{where}.layouts")
    return SplitConfig(split.count, split.seed, layouts)


def _seed_ranges_disjoint(splits: dict[str, SplitConfig]) -> None:
    # Record i of a split uses seed + i, so overlapping ranges would put the same
    # invoice in two splits.
    ranges = sorted((s.seed, s.seed + s.count, name) for name, s in splits.items())
    for (_, end, first), (start, _, second) in zip(ranges, ranges[1:], strict=False):
        if start < end:
            raise ConfigError(f"synth.splits: seed ranges of {first!r} and {second!r} overlap")


def parse_config(data: object) -> Config:
    top = _build(Config, data, "config")
    synth = _build(SynthConfig, top.synth, "synth")
    if not isinstance(synth.splits, dict) or not synth.splits:
        raise ConfigError("synth.splits: expected at least one split")
    if min(synth.page_width, synth.page_height) < 600:
        raise ConfigError("synth: pages smaller than 600 px are not legible")
    splits = {k: _split(v, f"synth.splits.{k}") for k, v in synth.splits.items()}
    _seed_ranges_disjoint(splits)
    synth = SynthConfig(
        synth.out_dir,
        synth.page_width,
        synth.page_height,
        _choices(synth.variants, VARIANTS, "synth.variants"),
        splits,
    )
    cord = _build(CordConfig, top.cord, "cord")
    if not isinstance(cord.files, dict) or not cord.files:
        raise ConfigError("cord.files: expected at least one file")
    files = {k: _build(CordFile, v, f"cord.files.{k}") for k, v in cord.files.items()}
    for name, entry in files.items():
        if len(str(entry.sha256)) != 64:
            raise ConfigError(f"cord.files.{name}.sha256: expected 64 hex characters")
    return Config(synth, CordConfig(cord.out_dir, cord.repo, cord.revision, files))


def load_config(path: str | Path = "configs/default.yaml") -> Config:
    path = Path(path)
    if not path.is_file():
        raise ConfigError(f"config file not found: {path}")
    return parse_config(yaml.safe_load(path.read_text(encoding="utf-8")))
