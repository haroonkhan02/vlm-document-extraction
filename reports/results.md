# Results

Written by `vlmdoc-report`.

## synth:test

300 images of 100 documents.

| run | JSON | schema | precision | recall | F1 (95 % CI) | row F1 | exact | s |
|---|---|---|---|---|---|---|---|---|
| qwen3vl-2b | 100.0 % | 66.0 % | 0.955 | 0.947 | 0.951 (0.941–0.960) | 0.900 | 33.3 % | 5.3 |
| qwen3vl-4b | 100.0 % | 100.0 % | 0.969 | 0.988 | 0.978 (0.975–0.981) | 0.998 | 31.7 % | 11.2 |

JSON: a JSON object was found. Schema: it also has every key with the right type.
Exact: nothing wrong, missing or invented. s: median seconds per image.

F1 by image variant (images in brackets):

| run | clean (100) | photo (100) | scan (100) |
|---|---|---|---|
| qwen3vl-2b | 0.946 | 0.945 | 0.962 |
| qwen3vl-4b | 0.988 | 0.968 | 0.978 |

F1 by layout (images in brackets):

| run | classic (75) | compact (75) | letter (75) | modern (75) |
|---|---|---|---|---|
| qwen3vl-2b | 0.958 | 0.925 | 0.957 | 0.967 |
| qwen3vl-4b | 0.978 | 0.969 | 0.979 | 0.987 |

F1 by field (true values in brackets):

| field | qwen3vl-2b | qwen3vl-4b |
|---|---|---|
| vendor_name (300) | 0.987 | 0.997 |
| vendor_tax_id (228) | 0.989 | 0.958 |
| customer_name (300) | 0.940 | 0.667 |
| invoice_number (300) | 0.997 | 1.000 |
| invoice_date (300) | 0.613 | 0.990 |
| due_date (207) | 0.561 | 0.972 |
| po_number (153) | 0.794 | 0.674 |
| currency (300) | 1.000 | 1.000 |
| subtotal (300) | 0.960 | 0.993 |
| shipping (96) | 0.950 | 0.970 |
| tax_rate (300) | 1.000 | 1.000 |
| tax_amount (300) | 0.993 | 1.000 |
| total (300) | 0.977 | 0.997 |
| line_items.description (1431) | 0.952 | 1.000 |
| line_items.quantity (1431) | 0.989 | 0.999 |
| line_items.unit_price (1431) | 0.983 | 1.000 |
| line_items.amount (1431) | 0.977 | 0.999 |
| line_items.row (1431) | 0.900 | 0.998 |

- qwen3vl-4b minus qwen3vl-2b: F1 +0.027 (95 % CI +0.018 to +0.037, paired by document)

## cord:test

100 images of 100 documents.

| run | JSON | schema | precision | recall | F1 (95 % CI) | row F1 | exact | s |
|---|---|---|---|---|---|---|---|---|
| qwen3vl-2b | 100.0 % | 100.0 % | 0.766 | 0.832 | 0.798 (0.758–0.836) | 0.509 | 34.0 % | 2.3 |
| qwen3vl-4b | 100.0 % | 100.0 % | 0.882 | 0.883 | 0.883 (0.855–0.908) | 0.681 | 44.0 % | 4.2 |

JSON: a JSON object was found. Schema: it also has every key with the right type.
Exact: nothing wrong, missing or invented. s: median seconds per image.

F1 by field (true values in brackets):

| field | qwen3vl-2b | qwen3vl-4b |
|---|---|---|
| subtotal (65) | 0.954 | 0.938 |
| tax_amount (40) | 0.709 | 0.861 |
| total (95) | 0.905 | 0.905 |
| line_items.description (271) | 0.573 | 0.733 |
| line_items.quantity (237) | 0.936 | 0.975 |
| line_items.unit_price (67) | 0.792 | 0.970 |
| line_items.amount (268) | 0.842 | 0.912 |
| line_items.row (271) | 0.509 | 0.681 |

- qwen3vl-4b minus qwen3vl-2b: F1 +0.085 (95 % CI +0.051 to +0.120, paired by document)
