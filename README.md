<div align="center">

# VLM Document Extraction

Turning pictures of invoices and receipts into validated JSON, and measuring how often each field is right.

[![CI](https://github.com/haroonkhan02/vlm-document-extraction/actions/workflows/ci.yml/badge.svg)](https://github.com/haroonkhan02/vlm-document-extraction/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%E2%80%933.12-blue)
![License](https://img.shields.io/badge/license-MIT-green)

</div>

Work in progress. The data pipeline, output schema and field-level scorer are in place. No model
has been run yet, so there are no accuracy numbers. Next: run local vision-language models on both
datasets, then analyse the errors.

![Four invoice layouts, each clean, scanned and photographed](assets/samples.jpg)

## Planned approach

```mermaid
flowchart LR
    A[Invoice or receipt image] --> B[Vision-language model]
    B --> C[JSON reply]
    C --> D[Parse and schema check]
    D --> E[Match line items]
    E --> F[Precision and recall per field]
```

- Run open models locally on Apple silicon (MLX), with Claude as an optional second backend.
- Report schema validity separately from value accuracy, so a right value in the wrong format
  is visible as exactly that.
- Compare clean, scanned and photographed copies of the same invoice, and a layout that is never
  seen while writing prompts.
- Check on real receipt photos how much of the synthetic result carries over.

## Data

| Set | Documents | Images | Use |
|---|---|---|---|
| Synthetic dev | 60 | 180 | writing prompts |
| Synthetic test | 200 | 600 | reported results; includes a held-out layout |
| CORD v2 validation | 100 | 100 | writing prompts for receipts |
| CORD v2 test | 100 | 100 | reported results on real photos |

The synthetic invoices are generated from a seed, so the ground truth is exact. They vary in
layout, label wording, column order, date and number formats (US, German, British), and contain
look-alike distractors such as an order date and a ship-to company. Generation fails if any text
overlaps or leaves the page. All companies and addresses are invented.

[CORD v2](https://huggingface.co/datasets/naver-clova-ix/cord-v2) (Park et al., CC BY 4.0) is a set
of photographed Indonesian receipts. It labels line items, subtotal, tax and total, so only those
are scored. The images are downloaded by script and not stored in this repository.

Counts and sanity checks are in [reports/data_check.md](reports/data_check.md).

## Scoring

Each field counts as correct, wrong, missed or invented. Values are compared by meaning
(`1.234,50 €` equals `1234.5`; dates must be converted to ISO). Line items are matched one to one
before comparison, so a skipped row does not shift the rows after it.

## Getting started

```bash
uv venv --python 3.12
uv pip install -e ".[dev,data]"
vlmdoc-generate            # synthetic splits -> data/synth
vlmdoc-download            # CORD receipts, about 480 MB -> data/cord
vlmdoc-check               # reports/data_check.md and the sample sheet
pytest
```

## License

MIT. CORD v2 keeps its own CC BY 4.0 licence.
