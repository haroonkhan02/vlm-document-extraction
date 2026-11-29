import json
from pathlib import Path

import pytest
import yaml

from vlmdoc.report import common_images, main

DEFAULT = Path(__file__).parents[1] / "configs" / "default.yaml"
TRUTH = {"line_items": [], "subtotal": None, "tax_amount": None, "total": 500}


@pytest.fixture
def project(tmp_path):
    split = tmp_path / "cord" / "test"
    split.mkdir(parents=True)
    labels = [{"id": f"r{i}", "truth": TRUTH} for i in range(3)]
    (split / "labels.jsonl").write_text("".join(json.dumps(x) + "\n" for x in labels))
    for name, answers in (("small", [500, 5]), ("large", [500, 500, 500])):
        folder = tmp_path / "runs" / name
        folder.mkdir(parents=True)
        rows = [
            {
                "id": f"r{i}",
                "variant": "photo",
                "text": json.dumps(dict(TRUTH, total=value)),
                "latency_s": 1.5,
                "peak_memory_gb": 3.0,
            }
            for i, value in enumerate(answers)
        ]
        (folder / "cord-test.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
        (folder / "cord-test.meta.json").write_text('{"backend": "fake"}\n')
    config = yaml.safe_load(DEFAULT.read_text(encoding="utf-8"))
    config["cord"]["out_dir"] = str(tmp_path / "cord")
    config["run"]["out_dir"] = str(tmp_path / "runs")
    (tmp_path / "config.yaml").write_text(yaml.safe_dump(config))
    return tmp_path


def report(project, *extra):
    main(
        ["--config", str(project / "config.yaml"), "--names", "small", "large"]
        + ["--set", "cord:test", "--out", str(project / "out" / "results"), *extra]
    )
    return json.loads((project / "out" / "results.json").read_text())


def test_runs_are_compared_on_shared_images(project):
    result = report(project, "--export", "")[0]
    assert result["stored"] == {"small": 2, "large": 3}
    assert result["runs"]["large"]["images"] == 2
    assert result["comparisons"][0]["difference"] == pytest.approx(0.5)
    text = (project / "out" / "results.md").read_text()
    assert "2 images of 2 documents." in text and "large minus small: F1 +0.500" in text


def test_exported_replies_give_the_same_numbers(project):
    kept = project / "kept"
    first = report(project, "--export", str(kept))
    row = json.loads((kept / "large" / "cord-test.jsonl").read_text().splitlines()[0])
    assert "peak_memory_gb" not in row and row["latency_s"] == 1.5
    assert (kept / "large" / "cord-test.meta.json").is_file()
    again = report(project, "--runs-dir", str(kept), "--export", str(kept))
    assert again[0]["runs"] == first[0]["runs"]


def test_missing_run(project):
    with pytest.raises(FileNotFoundError, match="no replies"):
        report(project, "--runs-dir", str(project / "elsewhere"))


def test_nothing_in_common():
    with pytest.raises(ValueError, match="no images in common"):
        common_images({"a": [], "b": []})
