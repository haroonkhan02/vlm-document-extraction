import copy
from pathlib import Path

import pytest
import yaml

from vlmdoc.config import ConfigError, load_config, parse_config

DEFAULT = Path(__file__).parents[1] / "configs" / "default.yaml"


@pytest.fixture
def raw():
    return yaml.safe_load(DEFAULT.read_text(encoding="utf-8"))


def test_default_config_loads():
    config = load_config(DEFAULT)
    assert config.synth.splits["test"].count == 200
    assert "letter" not in config.synth.splits["dev"].layouts
    assert set(config.cord.files) == {"test", "validation"}


def test_missing_file(tmp_path):
    with pytest.raises(ConfigError, match="not found"):
        load_config(tmp_path / "nope.yaml")


@pytest.mark.parametrize(
    ("path", "value", "message"),
    [
        (("synth", "variants"), ["clean", "blurry"], "not in"),
        (("synth", "variants"), ["clean", "clean"], "duplicate"),
        (("synth", "variants"), [], "non-empty"),
        (("synth", "splits", "dev", "count"), 0, "positive"),
        (("synth", "splits", "dev", "layouts"), ["poster"], "not in"),
        (("synth", "splits", "dev", "seed"), 2100, "overlap"),
        (("cord", "files", "test", "sha256"), "abc", "64 hex"),
        (("run", "max_pixels"), 0, "positive"),
        (("run", "models"), {}, "at least one"),
        (("run", "models", "qwen3vl-2b", "revision"), "main", "commit hash"),
    ],
)
def test_bad_values_are_rejected(raw, path, value, message):
    data = copy.deepcopy(raw)
    node = data
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = value
    with pytest.raises(ConfigError, match=message):
        parse_config(data)


def test_unknown_and_missing_keys(raw):
    extra = copy.deepcopy(raw)
    extra["synth"]["dpi"] = 150
    with pytest.raises(ConfigError, match="unknown keys"):
        parse_config(extra)
    short = copy.deepcopy(raw)
    del short["cord"]["revision"]
    with pytest.raises(ConfigError, match="missing keys"):
        parse_config(short)
