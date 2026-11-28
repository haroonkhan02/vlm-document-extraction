import json
from pathlib import Path

import pytest
from PIL import Image

from vlmdoc.config import load_config
from vlmdoc.generate import generate_split, load_labels, main, split_plan
from vlmdoc.synth.records import sample_record

DEFAULT = str(Path(__file__).parents[1] / "configs" / "default.yaml")


def test_plan_takes_layouts_in_turn():
    config = load_config(DEFAULT).synth
    plan = split_plan(config.splits["test"])
    assert [layout for _, layout in plan[:5]] == [
        "classic",
        "modern",
        "compact",
        "letter",
        "classic",
    ]
    assert len({seed for seed, _ in plan}) == config.splits["test"].count


def test_splits_share_no_invoice():
    config = load_config(DEFAULT).synth
    numbers = [
        {json.dumps(sample_record(seed).truth) for seed, _ in split_plan(split)}
        for split in config.splits.values()
    ]
    assert not numbers[0] & numbers[1]


def test_generate_writes_images_labels_and_manifest(tmp_path):
    config = load_config(DEFAULT).synth
    labels = generate_split("test", config, tmp_path, limit=2)
    folder = tmp_path / "test"
    assert load_labels(folder) == labels
    assert [row["id"] for row in labels] == ["test-0000", "test-0001"]
    for row in labels:
        assert set(row["images"]) == {"clean", "scan", "photo"}
        for name in row["images"].values():
            with Image.open(folder / name) as image:
                assert image.size == (1240, 1754)
    manifest = json.loads((folder / "manifest.json").read_text())
    assert manifest["documents"] == 2
    again = generate_split("test", config, tmp_path / "again", limit=2)
    assert again == labels


def test_missing_labels_say_what_to_run(tmp_path):
    with pytest.raises(FileNotFoundError, match="vlmdoc-generate"):
        load_labels(tmp_path)


def test_cli(tmp_path, capsys):
    main(["--config", DEFAULT, "--split", "dev", "--limit", "1", "--out", str(tmp_path)])
    assert "dev: 1 documents, 3 images" in capsys.readouterr().out


@pytest.mark.parametrize("extra", [["--split", "train"], ["--limit", "0"]])
def test_cli_rejects_bad_arguments(tmp_path, extra):
    with pytest.raises(SystemExit):
        main(["--config", DEFAULT, "--out", str(tmp_path), *extra])
