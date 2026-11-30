# Finding wrong documents without ground truth

Written by `vlmdoc-checks`. A document is wrong if any value is wrong, missing or
invented. `schema` flags replies that break the output schema; `arithmetic` flags
rows, sums, tax or dates that contradict each other (`src/vlmdoc/checks.py`).

## 4b-rules-held, synth:test

200 images, 136 with at least one error.

| signal | flagged | flagged and wrong | precision | wrong documents found |
|---|---|---|---|---|
| schema | 0 | 0 | – | 0.0 % |
| arithmetic | 6 | 6 | 100.0 % | 4.4 % |
| either | 6 | 6 | 100.0 % | 4.4 % |

## 4b-slots-held, synth:test

200 images, 61 with at least one error.

| signal | flagged | flagged and wrong | precision | wrong documents found |
|---|---|---|---|---|
| schema | 0 | 0 | – | 0.0 % |
| arithmetic | 6 | 6 | 100.0 % | 9.8 % |
| either | 6 | 6 | 100.0 % | 9.8 % |
