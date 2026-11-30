# Invoice prompts for the 4B model, dev split

Written by `vlmdoc-report`.

## synth:dev

40 images of 20 documents.

| run | JSON | schema | precision | recall | F1 (95 % CI) | row F1 | exact | s |
|---|---|---|---|---|---|---|---|---|
| 4b-rules | 100.0 % | 100.0 % | 0.971 | 0.989 | 0.980 (0.972–0.986) | 1.000 | 30.0 % | 10.7 |
| 4b-roles | 100.0 % | 100.0 % | 0.984 | 0.996 | 0.990 (0.985–0.994) | 1.000 | 55.0 % | 11.4 |
| 4b-slots | 100.0 % | 100.0 % | 0.988 | 0.996 | 0.992 (0.988–0.996) | 1.000 | 67.5 % | 10.9 |

JSON: a JSON object was found. Schema: it also has every key with the right type.
Exact: nothing wrong, missing or invented. s: median seconds per image.

F1 by image variant (images in brackets):

| run | clean (20) | photo (20) |
|---|---|---|
| 4b-rules | 0.989 | 0.971 |
| 4b-roles | 0.995 | 0.985 |
| 4b-slots | 0.998 | 0.986 |

F1 by layout (images in brackets):

| run | classic (14) | compact (12) | modern (14) |
|---|---|---|---|
| 4b-rules | 0.984 | 0.966 | 0.987 |
| 4b-roles | 0.994 | 0.982 | 0.991 |
| 4b-slots | 0.997 | 0.982 | 0.994 |

F1 by field (true values in brackets):

| field | 4b-rules | 4b-roles | 4b-slots |
|---|---|---|---|
| vendor_name (40) | 0.975 | 0.975 | 0.975 |
| vendor_tax_id (32) | 0.985 | 1.000 | 1.000 |
| customer_name (40) | 0.700 | 0.925 | 0.925 |
| invoice_number (40) | 1.000 | 1.000 | 1.000 |
| invoice_date (40) | 0.975 | 0.975 | 0.975 |
| due_date (30) | 0.984 | 0.984 | 0.984 |
| po_number (20) | 0.667 | 0.741 | 0.816 |
| currency (40) | 1.000 | 1.000 | 1.000 |
| subtotal (40) | 1.000 | 1.000 | 1.000 |
| shipping (16) | 1.000 | 1.000 | 1.000 |
| tax_rate (40) | 1.000 | 1.000 | 1.000 |
| tax_amount (40) | 1.000 | 1.000 | 1.000 |
| total (40) | 1.000 | 1.000 | 1.000 |
| line_items.description (192) | 1.000 | 1.000 | 1.000 |
| line_items.quantity (192) | 1.000 | 1.000 | 1.000 |
| line_items.unit_price (192) | 1.000 | 1.000 | 1.000 |
| line_items.amount (192) | 1.000 | 1.000 | 1.000 |
| line_items.row (192) | 1.000 | 1.000 | 1.000 |

- 4b-roles minus 4b-rules: F1 +0.010 (95 % CI +0.005 to +0.016, paired by document)
- 4b-slots minus 4b-rules: F1 +0.012 (95 % CI +0.007 to +0.018, paired by document)
