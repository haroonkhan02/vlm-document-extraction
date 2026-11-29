# Prompt choice on the dev splits

Written by `vlmdoc-report`.

## synth:dev

40 images of 20 documents.

| run | JSON | schema | precision | recall | F1 (95 % CI) | row F1 | exact | s |
|---|---|---|---|---|---|---|---|---|
| 2b-basic | 92.5 % | 2.5 % | 0.897 | 0.739 | 0.810 (0.728–0.865) | 0.531 | 0.0 % | 5.0 |
| 2b-rules | 100.0 % | 52.5 % | 0.946 | 0.950 | 0.948 (0.934–0.961) | 0.953 | 17.5 % | 5.4 |
| 2b-examples | 100.0 % | 67.5 % | 0.960 | 0.936 | 0.948 (0.929–0.964) | 0.766 | 22.5 % | 5.5 |

JSON: a JSON object was found. Schema: it also has every key with the right type.
Exact: nothing wrong, missing or invented. s: median seconds per image.

F1 by image variant (images in brackets):

| run | clean (20) | photo (20) |
|---|---|---|
| 2b-basic | 0.715 | 0.892 |
| 2b-rules | 0.950 | 0.946 |
| 2b-examples | 0.930 | 0.965 |

F1 by layout (images in brackets):

| run | classic (14) | compact (12) | modern (14) |
|---|---|---|---|
| 2b-basic | 0.749 | 0.855 | 0.832 |
| 2b-rules | 0.950 | 0.923 | 0.964 |
| 2b-examples | 0.975 | 0.902 | 0.954 |

F1 by field (true values in brackets):

| field | 2b-basic | 2b-rules | 2b-examples |
|---|---|---|---|
| vendor_name (40) | 0.919 | 1.000 | 1.000 |
| vendor_tax_id (32) | 0.885 | 1.000 | 1.000 |
| customer_name (40) | 0.919 | 1.000 | 1.000 |
| invoice_number (40) | 0.919 | 1.000 | 1.000 |
| invoice_date (40) | 0.054 | 0.375 | 0.550 |
| due_date (30) | 0.094 | 0.457 | 0.800 |
| po_number (20) | 0.408 | 0.488 | 0.488 |
| currency (40) | 0.919 | 1.000 | 1.000 |
| subtotal (40) | 0.892 | 0.975 | 0.950 |
| shipping (16) | 0.542 | 0.970 | 0.970 |
| tax_rate (40) | 0.919 | 1.000 | 1.000 |
| tax_amount (40) | 0.919 | 1.000 | 1.000 |
| total (40) | 0.919 | 0.950 | 0.975 |
| line_items.description (192) | 0.657 | 0.968 | 0.860 |
| line_items.quantity (192) | 0.915 | 1.000 | 1.000 |
| line_items.unit_price (192) | 0.915 | 1.000 | 1.000 |
| line_items.amount (192) | 0.915 | 1.000 | 1.000 |
| line_items.row (192) | 0.531 | 0.953 | 0.766 |

- 2b-rules minus 2b-basic: F1 +0.138 (95 % CI +0.085 to +0.216, paired by document)
- 2b-examples minus 2b-basic: F1 +0.138 (95 % CI +0.080 to +0.225, paired by document)

## cord:validation

24 images of 24 documents.

| run | JSON | schema | precision | recall | F1 (95 % CI) | row F1 | exact | s |
|---|---|---|---|---|---|---|---|---|
| 2b-basic | 100.0 % | 95.8 % | 0.609 | 0.672 | 0.639 (0.555–0.729) | 0.215 | 12.5 % | 2.3 |
| 2b-rules | 100.0 % | 100.0 % | 0.796 | 0.841 | 0.818 (0.741–0.890) | 0.478 | 37.5 % | 2.3 |
| 2b-examples | 100.0 % | 100.0 % | 0.838 | 0.903 | 0.869 (0.795–0.932) | 0.696 | 50.0 % | 2.2 |

JSON: a JSON object was found. Schema: it also has every key with the right type.
Exact: nothing wrong, missing or invented. s: median seconds per image.

F1 by field (true values in brackets):

| field | 2b-basic | 2b-rules | 2b-examples |
|---|---|---|---|
| subtotal (15) | 0.667 | 0.933 | 0.933 |
| tax_amount (12) | 0.417 | 0.609 | 0.696 |
| total (24) | 0.542 | 0.958 | 0.917 |
| line_items.description (44) | 0.516 | 0.522 | 0.761 |
| line_items.quantity (44) | 0.946 | 0.957 | 0.957 |
| line_items.unit_price (12) | 0.552 | 0.923 | 0.857 |
| line_items.amount (44) | 0.581 | 0.889 | 0.891 |
| line_items.row (44) | 0.215 | 0.478 | 0.696 |

- 2b-rules minus 2b-basic: F1 +0.179 (95 % CI +0.088 to +0.285, paired by document)
- 2b-examples minus 2b-basic: F1 +0.230 (95 % CI +0.143 to +0.322, paired by document)
