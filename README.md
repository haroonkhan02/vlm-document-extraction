<div align="center">

# VLM Document Extraction

Turning pictures of invoices and receipts into validated JSON, and measuring how often each field is right.

[![CI](https://github.com/haroonkhan02/vlm-document-extraction/actions/workflows/ci.yml/badge.svg)](https://github.com/haroonkhan02/vlm-document-extraction/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%E2%80%933.12-blue)
![MLX](https://img.shields.io/badge/local%20models-MLX-black)
![License](https://img.shields.io/badge/license-MIT-green)

</div>

![An invoice next to the values read with the old and new prompt](assets/demo.png)

Qwen3-VL-4B on the first unseen test invoice where the original prompt got one of two fields wrong.

## What it does

- Reads an invoice or receipt image with a vision-language model and returns JSON in a fixed schema.
- Runs Qwen3-VL locally on Apple silicon, with Claude as an optional second backend.
- Scores every field as correct, wrong, missed or invented, and labels each kind of mistake.
- Flags replies that need a human look, using only the reply itself (schema and arithmetic).
- Tests clean, scanned and photographed invoices with exact ground truth, plus real receipt photos.

```mermaid
flowchart LR
    A[Invoice or receipt image] --> B[Vision-language model]
    B --> C[JSON reply]
    C --> D[Parse and schema check]
    D --> E[Arithmetic checks]
    D --> F[Match line items]
    F --> G[Precision and recall per field]
```

## Results

Both models are 4-bit conversions running on a MacBook with an M5 chip and 16 GB of memory.
Intervals are 95 % bootstrap intervals over documents.

| Test data | Model | Valid schema | Field F1 | Line-item row F1 | Fully correct | s / image |
|---|---|---|---|---|---|---|
| Synthetic invoices | Qwen3-VL-2B | 66.0 % | 0.951 (0.941–0.960) | 0.900 | 33.3 % | 5.3 |
| (300 images) | Qwen3-VL-4B | 100 % | 0.978 (0.975–0.981) | 0.998 | 31.7 % | 11.2 |
| CORD receipts | Qwen3-VL-2B | 100 % | 0.798 (0.758–0.836) | 0.509 | 34.0 % | 2.3 |
| (100 photos) | Qwen3-VL-4B | 100 % | 0.883 (0.855–0.908) | 0.681 | 44.0 % | 4.2 |

The 4B model is ahead by 0.027 F1 on invoices (paired interval 0.018 to 0.037) and 0.085 on
receipts (0.051 to 0.120), using 4.0 GB of peak model memory against 2.8 GB. It did not produce more
fully correct invoices, because it repeated two mistakes: reporting the delivery company as the
customer, and putting the customer number in an empty purchase order field. The 2B model mostly
fails on dates, which it often copies as printed. Receipts are clearly harder, mainly item names,
so the synthetic numbers should not be read as real-world accuracy.

### Fixing the two confusions

Both mistakes were reproduced on the development split. The prompt picked there adds a rule for
each and asks for the customer number as a separate key, which is then dropped from the output. The
old and new prompt were then compared on 100 test documents that no earlier run had read.

| Qwen3-VL-4B, 200 unseen images | Field F1 | Fully correct | customer_name F1 | po_number F1 |
|---|---|---|---|---|
| Original prompt | 0.979 (0.976–0.982) | 32.0 % | 0.705 | 0.644 |
| New prompt | 0.992 (0.990–0.994) | 69.5 % | 0.925 | 0.836 |

The gain is 0.013 F1 (paired interval 0.010 to 0.016) at about the same speed. The largest remaining
error is still the customer number in the purchase order field, in 31 of 200 images. In 30 of those
the model left the customer number key out.

### Finding wrong documents without labels

| Run, original prompt | Images with an error | Flagged | Flagged ones that were wrong | Wrong ones found |
|---|---|---|---|---|
| Invoices, 2B | 200 | 135 | 100 % | 67.5 % |
| Invoices, 4B | 205 | 19 | 100 % | 9.3 % |
| Receipts, 2B | 66 | 32 | 93.8 % | 45.5 % |
| Receipts, 4B | 56 | 11 | 90.9 % | 17.9 % |

A flag is almost always worth checking, but a passing reply is no guarantee. Broken formats and
wrong sums are caught. A value copied from the wrong place contradicts nothing, and that is most of
what the 4B model gets wrong.

Details: [all test fields](reports/results.md), [error types](reports/error_analysis.md),
[checks](reports/consistency_checks.md), [prompt on unseen documents](reports/prompt_heldout.md),
and prompt choice on the development split for the [2B](reports/prompt_dev.md) and
[4B](reports/prompt_dev_4b.md) models.

## Data

![Four invoice layouts, each clean, scanned and photographed](assets/samples.jpg)

The synthetic invoices are generated from a seed, so the ground truth is exact. There are 60
development and 200 test documents, each in three variants; test documents 0–99 give the model table
and 100–199 were kept for the prompt fix. They vary in layout, wording, column order and US, German
or British formats, include one layout held out from prompt writing, and contain look-alike
distractors. All companies are invented. Counts are in [reports/data_check.md](reports/data_check.md).

[CORD v2](https://huggingface.co/datasets/naver-clova-ix/cord-v2) (Park et al., CC BY 4.0) is a set
of photographed Indonesian receipts: 24 validation receipts were used to compare prompts and 100 test
receipts give the results. Only labelled fields are scored: line items, subtotal, tax and total. The
images are downloaded by script and not stored here.

## Getting started

```bash
uv venv --python 3.12
uv pip install -e ".[dev,data,mlx]"
source .venv/bin/activate

vlmdoc-generate            # synthetic splits -> data/synth
vlmdoc-download            # CORD receipts, about 480 MB -> data/cord
pytest
```

Local models need Apple silicon; the rest does not. The command below prints the data from one
image and a `check_by_hand` list. A first run downloads 1.8 GB (2B) or 3.1 GB (4B) of weights.

```bash
vlmdoc-extract data/synth/test/images/test-0150_photo.jpg --backend mlx:qwen3vl-4b --prompt slots
```

Reproduce the two experiments. Interrupted runs continue where they stopped. `rules` stays the
default invoice prompt so that the model table can be rerun, and `slots` is the new one.

```bash
for model in qwen3vl-2b qwen3vl-4b; do
  vlmdoc-run --set synth:test cord:test --backend mlx:$model --name $model --limit 100
done
for style in rules slots; do
  vlmdoc-run --set synth:test --backend mlx:qwen3vl-4b --prompt $style --name 4b-$style-held \
    --variants clean photo --skip 100
done
# rebuild the tables from the committed replies, no model needed
vlmdoc-report --names qwen3vl-2b qwen3vl-4b --set synth:test cord:test \
  --runs-dir reports/runs --export ""
vlmdoc-errors --names qwen3vl-2b qwen3vl-4b --set synth:test cord:test
vlmdoc-checks --names qwen3vl-2b qwen3vl-4b --set synth:test cord:test
```

The Claude backend (`--backend anthropic`) requires an Anthropic API key and has no results here.

## Repository structure

```text
configs/default.yaml   data splits, pinned dataset and model revisions
src/vlmdoc/
  synth/               invoice generator: records, layouts, scan and photo effects
  download.py cord.py  CORD download and label conversion
  prompts.py           instructions shared by all backends
  backends.py          MLX, Claude and fake backends
  runner.py            resumable runs, one JSON line per image
  schema.py normalize.py score.py     parsing, comparing by meaning, row matching
  evaluate.py report.py errors.py     metrics, intervals, tables, error labels
  checks.py extract.py demo.py        consistency checks, single image, figure
reports/               result tables and stored replies
tests/                 no dataset, model or network needed
```

## Design decisions

| Decision | Reason |
|---|---|
| Schema validity is scored apart from values | A right value in the wrong format shows up as exactly that |
| Line items are matched one to one before scoring | A skipped row does not shift every row after it |
| Values are compared by meaning | `1.234,50 €` equals `1234.5`; dates still have to be ISO |
| A separate key for the customer number | A look-alike value gets a place of its own |
| Half of the test split was kept back | The prompt fix is measured on documents that did not motivate it |

## Limitations and future work

- The new prompt was measured only with the 4B model on clean and photographed synthetic invoices.
- Purchase order confusion is reduced, not solved. Fine-tuning or a second targeted question are
  the next things to try.
- The checks cannot see a value taken from the wrong place on the page.
- Synthetic pages cover four layouts. The real data covers one country and four fields.
- Only 4-bit local models have been measured, without constraining the output to the schema.

## License

MIT. CORD v2 keeps its own CC BY 4.0 licence.
