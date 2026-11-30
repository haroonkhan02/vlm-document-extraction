# Finding wrong documents without ground truth

Written by `vlmdoc-checks`. A document is wrong if any value is wrong, missing or
invented. `schema` flags replies that break the output schema; `arithmetic` flags
rows, sums, tax or dates that contradict each other (`src/vlmdoc/checks.py`).

## qwen3vl-2b, synth:test

300 images, 200 with at least one error.

| signal | flagged | flagged and wrong | precision | wrong documents found |
|---|---|---|---|---|
| schema | 102 | 102 | 100.0 % | 51.0 % |
| arithmetic | 44 | 44 | 100.0 % | 22.0 % |
| either | 135 | 135 | 100.0 % | 67.5 % |

## qwen3vl-4b, synth:test

300 images, 205 with at least one error.

| signal | flagged | flagged and wrong | precision | wrong documents found |
|---|---|---|---|---|
| schema | 0 | 0 | – | 0.0 % |
| arithmetic | 19 | 19 | 100.0 % | 9.3 % |
| either | 19 | 19 | 100.0 % | 9.3 % |

## qwen3vl-2b, cord:test

100 images, 66 with at least one error.

| signal | flagged | flagged and wrong | precision | wrong documents found |
|---|---|---|---|---|
| schema | 0 | 0 | – | 0.0 % |
| arithmetic | 32 | 30 | 93.8 % | 45.5 % |
| either | 32 | 30 | 93.8 % | 45.5 % |

## qwen3vl-4b, cord:test

100 images, 56 with at least one error.

| signal | flagged | flagged and wrong | precision | wrong documents found |
|---|---|---|---|---|
| schema | 0 | 0 | – | 0.0 % |
| arithmetic | 11 | 10 | 90.9 % | 17.9 % |
| either | 11 | 10 | 90.9 % | 17.9 % |
