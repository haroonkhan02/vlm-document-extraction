<div align="center">

# VLM Document Extraction

Turning pictures of invoices and receipts into validated JSON, and measuring how often each field is right.

[![CI](https://github.com/haroonkhan02/vlm-document-extraction/actions/workflows/ci.yml/badge.svg)](https://github.com/haroonkhan02/vlm-document-extraction/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%E2%80%933.12-blue)
![MLX](https://img.shields.io/badge/local%20models-MLX-black)
![License](https://img.shields.io/badge/license-MIT-green)

</div>

![Four invoice layouts, each clean, scanned and photographed](assets/samples.jpg)

Work in progress. Two local models have been scored on all 100 CORD test receipts and on half of
the synthetic test split. Next come the remaining synthetic documents, a fix for the field
confusions described below, and a demo.

## What it does

- Reads an invoice or receipt image with a vision-language model and returns JSON in a fixed schema.
- Runs Qwen3-VL locally on Apple silicon, with Claude as an optional second backend.
- Scores every field as correct, wrong, missed or invented, and checks the schema separately.
- Compares clean, scanned and photographed copies of the same invoice, then repeats the test on
  real receipt photos.

```mermaid
flowchart LR
    A[Invoice or receipt image] --> B[Vision-language model]
    B --> C[JSON reply]
    C --> D[Parse and schema check]
    D --> E[Match line items]
    E --> F[Precision and recall per field]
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

The synthetic set here is the first 100 of 200 test documents, each in three variants. Peak model
memory was 2.8 GB for the 2B model and 4.0 GB for the 4B.

Invoice fields where the two models differ most:

| Field (F1) | Qwen3-VL-2B | Qwen3-VL-4B |
|---|---|---|
| invoice_date | 0.613 | 0.990 |
| due_date | 0.561 | 0.972 |
| customer_name | 0.940 | 0.667 |
| po_number | 0.794 | 0.674 |

The 4B model is ahead overall, by 0.027 on invoices (paired interval 0.018 to 0.037) and 0.085 on
receipts (0.051 to 0.120), but a higher F1 did not give more fully correct invoices. It often
reports the delivery company as the customer (98 of its 100 wrong names), and when no purchase
order is printed it tends to put the customer number there (129 of 147 images). The 2B model
mostly fails on dates: it copies them as printed, and fills in a due date on 71 of the 93 images
that have none.

Scans and photos differ from the clean pages by about 0.02 at most, and the layout held out from
prompt writing (0.957 and 0.979) is in line with the others. Real receipts are clearly harder,
mainly item names, so the synthetic numbers should not be read as real-world accuracy.

Full tables: [reports/results.md](reports/results.md). Prompt comparison on the development
splits: [reports/prompt_dev.md](reports/prompt_dev.md).

## Data

| Set | Documents | Images | Use |
|---|---|---|---|
| Synthetic dev | 60 | 180 | writing prompts |
| Synthetic test | 200 | 600 | reported results; includes a held-out layout |
| CORD v2 validation | 100 | 100 | writing prompts for receipts |
| CORD v2 test | 100 | 100 | reported results on real photos |

The synthetic invoices are generated from a seed, so the ground truth is exact. They vary in
layout, label wording, column order, and date and number formats (US, German, British), and they
contain look-alike distractors such as an order date and a delivery company. All companies and
addresses are invented. Counts and checks are in [reports/data_check.md](reports/data_check.md).

[CORD v2](https://huggingface.co/datasets/naver-clova-ix/cord-v2) (Park et al., CC BY 4.0) is a set
of photographed Indonesian receipts. It labels line items, subtotal, tax and total, so only those
are scored. The images are downloaded by script and not stored in this repository.

## Getting started

```bash
uv venv --python 3.12
uv pip install -e ".[dev,data,mlx]"
source .venv/bin/activate

vlmdoc-generate            # synthetic splits -> data/synth
vlmdoc-download            # CORD receipts, about 480 MB -> data/cord
vlmdoc-check               # data report and sample sheet
pytest
```

Run a model and build the tables. The first run downloads the weights (1.8 GB and 3.1 GB), and an
interrupted run continues where it stopped.

```bash
for model in qwen3vl-2b qwen3vl-4b; do
  vlmdoc-run --set synth:test cord:test --backend mlx:$model --name $model --limit 100
done
vlmdoc-report --names qwen3vl-2b qwen3vl-4b --set synth:test cord:test
```

The model replies behind the tables are committed, so they can be rescored without running a model:

```bash
vlmdoc-report --names qwen3vl-2b qwen3vl-4b --set synth:test cord:test \
  --runs-dir reports/runs --export ""
```

The Claude backend requires an Anthropic API key in `ANTHROPIC_API_KEY`. It is covered by mocked
tests only and has no results here.

```bash
uv pip install -e ".[claude]"
vlmdoc-run --set synth:test --backend anthropic --name claude --limit 20
```

## Repository structure

```text
configs/default.yaml   data splits, pinned dataset and model revisions
src/vlmdoc/
  synth/               invoice generator: records, layouts, scan and photo effects
  download.py cord.py  CORD download and label conversion
  prompts.py           instructions shared by all backends
  backends.py          MLX, Claude and fake backends
  runner.py            resumable runs, one JSON line per image
  schema.py            output schema and reply parsing
  normalize.py         comparing dates, money and text by meaning
  score.py             field and line-item matching
  evaluate.py          metrics and bootstrap intervals
  report.py            result tables
reports/               result tables and stored replies
tests/                 no dataset, model or network needed
```

## Design decisions

| Decision | Reason |
|---|---|
| Schema validity is scored apart from values | A right value in the wrong format shows up as exactly that |
| Line items are matched one to one before scoring | A skipped row does not shift every row after it |
| Values are compared by meaning | `1.234,50 €` equals `1234.5`; dates still have to be ISO |
| Only labelled CORD fields are scored | Printed values without a label are not counted against a model |
| Prompts were chosen on the development splits | The test splits play no part in the wording |
| Intervals resample documents | Three variants of one invoice tend to succeed or fail together |

## Limitations and future work

- Invoice results cover half of the synthetic test split.
- Prompts were compared with the 2B model only, so the 4B model may do better with other wording.
- The customer name and purchase order confusions need to be reproduced and fixed on the
  development split before the prompt changes. Constraining the output to the schema is another
  option for the 2B model's format errors.
- Synthetic pages cover four layouts. The real data covers one country and four fields.
- Only 4-bit local models have been measured.

## License

MIT. CORD v2 keeps its own CC BY 4.0 licence.
