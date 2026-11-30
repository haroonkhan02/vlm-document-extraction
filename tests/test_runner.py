import json
from pathlib import Path

import pytest
import yaml
from PIL import Image

from vlmdoc.backends import FakeBackend
from vlmdoc.runner import load_items, main, read_replies, run, split_set

DEFAULT = Path(__file__).parents[1] / "configs" / "default.yaml"


@pytest.fixture
def folder(tmp_path):
    split = tmp_path / "synth" / "dev"
    (split / "images").mkdir(parents=True)
    rows = []
    for number in range(3):
        images = {}
        for variant in ("clean", "photo"):
            name = f"images/d{number}_{variant}.png"
            Image.new("RGB", (30, 40), "white").save(split / name)
            images[variant] = name
        rows.append({"id": f"d{number}", "images": images, "truth": {}})
    (split / "labels.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    return split


def test_split_set():
    assert split_set("cord:test") == ("cord", "test")
    for bad in ("synth", "web:test"):
        with pytest.raises(ValueError):
            split_set(bad)


def test_items_are_ordered_by_document(folder):
    items = load_items(folder)
    assert [i.key for i in items[:3]] == [("d0", "clean"), ("d0", "photo"), ("d1", "clean")]
    assert len(load_items(folder, variants=["photo"], limit=2)) == 2
    later = load_items(folder, variants=["clean"], skip=1)
    assert later == load_items(folder, variants=["clean"])[1:]


def go(folder, out, backend, **kwargs):
    settings = kwargs.pop("settings", {"backend": "fake"})
    items = load_items(folder, **kwargs)
    return run(backend, items, "read", 600, out, settings, log_every=0, warmup=False)


def test_resume_skips_finished_items(folder, tmp_path):
    out = tmp_path / "run" / "synth-dev.jsonl"
    backend = FakeBackend(["{}"])
    assert go(folder, out, backend, limit=1) == 2
    assert go(folder, out, backend) == 4
    assert go(folder, out, backend) == 0
    rows = read_replies(out)
    assert len(rows) == len({(r["id"], r["variant"]) for r in rows}) == 6
    assert rows[0]["image_size"][0] * rows[0]["image_size"][1] <= 600
    assert len(backend.calls) == 6


def test_a_half_written_line_is_redone(folder, tmp_path):
    out = tmp_path / "synth-dev.jsonl"
    go(folder, out, FakeBackend(["{}"]), limit=1)
    with out.open("a") as handle:
        handle.write('{"id": "d1", "vari')
    assert go(folder, out, FakeBackend(["{}"])) == 4
    assert len(read_replies(out)) == 6


def test_damage_in_the_middle_is_an_error(tmp_path):
    path = tmp_path / "x.jsonl"
    path.write_text('{"id": 1}\nbroken\n{"id": 2}\n')
    with pytest.raises(ValueError, match="line 2"):
        read_replies(path)


def test_changed_settings_refuse_to_resume(folder, tmp_path):
    out = tmp_path / "synth-dev.jsonl"
    go(folder, out, FakeBackend(["{}"]), limit=1)
    with pytest.raises(ValueError, match="different backend"):
        go(folder, out, FakeBackend(["{}"]), settings={"backend": "other"})


def test_warmup_is_not_stored(folder, tmp_path):
    out = tmp_path / "synth-dev.jsonl"
    backend = FakeBackend(["{}"])
    run(backend, load_items(folder, limit=1), "read", 600, out, {}, log_every=1)
    assert len(backend.calls) == 3 and len(read_replies(out)) == 2


def test_command_line(folder, tmp_path, capsys):
    config = yaml.safe_load(DEFAULT.read_text(encoding="utf-8"))
    config["synth"]["out_dir"] = str(folder.parent)
    config["run"]["out_dir"] = str(tmp_path / "runs")
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(config))
    main(["--config", str(path), "--set", "synth:dev", "--backend", "fake", "--name", "f"])
    assert "6 new, 6 stored" in capsys.readouterr().out
    meta = json.loads((tmp_path / "runs" / "f" / "synth-dev.meta.json").read_text())
    assert meta["prompt"] == "rules" and len(meta["prompt_sha"]) == 12
