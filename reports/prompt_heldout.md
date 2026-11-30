# Invoice prompts for the 4B model, unseen test documents 100-199

Written by `vlmdoc-report`.

## synth:test

200 images of 100 documents.

| run | JSON | schema | precision | recall | F1 (95 % CI) | row F1 | exact | s |
|---|---|---|---|---|---|---|---|---|
| 4b-rules-held | 100.0 % | 100.0 % | 0.970 | 0.989 | 0.979 (0.976–0.982) | 0.998 | 32.0 % | 10.6 |
| 4b-slots-held | 100.0 % | 100.0 % | 0.989 | 0.996 | 0.992 (0.990–0.994) | 0.999 | 69.5 % | 11.1 |

JSON: a JSON object was found. Schema: it also has every key with the right type.
Exact: nothing wrong, missing or invented. s: median seconds per image.

F1 by image variant (images in brackets):

| run | clean (100) | photo (100) |
|---|---|---|
| 4b-rules-held | 0.987 | 0.972 |
| 4b-slots-held | 0.996 | 0.989 |

F1 by layout (images in brackets):

| run | classic (50) | compact (50) | letter (50) | modern (50) |
|---|---|---|---|---|
| 4b-rules-held | 0.987 | 0.968 | 0.977 | 0.985 |
| 4b-slots-held | 0.997 | 0.985 | 0.993 | 0.994 |

F1 by field (true values in brackets):

| field | 4b-rules-held | 4b-slots-held |
|---|---|---|
| vendor_name (200) | 1.000 | 1.000 |
| vendor_tax_id (152) | 0.959 | 0.984 |
| customer_name (200) | 0.705 | 0.925 |
| invoice_number (200) | 1.000 | 1.000 |
| invoice_date (200) | 0.985 | 0.985 |
| due_date (140) | 0.979 | 0.976 |
| po_number (96) | 0.644 | 0.836 |
| currency (200) | 1.000 | 1.000 |
| subtotal (200) | 1.000 | 0.995 |
| shipping (68) | 0.993 | 1.000 |
| tax_rate (200) | 1.000 | 1.000 |
| tax_amount (200) | 0.995 | 0.995 |
| total (200) | 1.000 | 0.995 |
| line_items.description (978) | 1.000 | 1.000 |
| line_items.quantity (978) | 0.999 | 0.999 |
| line_items.unit_price (978) | 0.999 | 1.000 |
| line_items.amount (978) | 0.998 | 0.999 |
| line_items.row (978) | 0.998 | 0.999 |

- 4b-slots-held minus 4b-rules-held: F1 +0.013 (95 % CI +0.010 to +0.016, paired by document)
