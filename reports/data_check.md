# Data check

Written by `vlmdoc-check`.

## Synthetic invoices

|  | dev | test |
|---|---|---|
| documents | 60 | 200 |
| images | 180 | 600 |
| layouts | classic 20, compact 20, modern 20 | classic 50, compact 50, letter 50, modern 50 |
| locales | DE 24, GB 22, US 14 | DE 71, GB 63, US 66 |
| line items | 314 | 966 |
| rows per document (min / median / max) | 1 / 5.0 / 9 | 1 / 5.0 / 9 |
| documents with `due_date` | 46 | 139 |
| documents with `po_number` | 28 | 99 |
| documents with `shipping` | 23 | 66 |
| documents with `vendor_tax_id` | 41 | 152 |
| ambiguous slash invoice dates | 7 | 11 |
| totals add up | 60/60 | 200/200 |
| labelled values | 1934 | 6120 |
| truth passes the schema | 60/60 | 200/200 |
| scorer: F1 of the true JSON | 1.000 | 1.000 |
| scorer: recall of an empty reply | 0.000 | 0.000 |
| scorer: F1 of a blind guess | 0.039 | 0.035 |

## CORD v2 receipts

|  | test | validation |
|---|---|---|
| receipts | 100 | 100 |
| line items | 271 | 235 |
| rows per receipt (min / median / max) | 1 / 2 / 11 | 1 / 2 / 11 |
| receipts with `subtotal` | 65 | 67 |
| receipts with `tax_amount` | 40 | 47 |
| receipts with `total` | 95 | 98 |
| rows with `description` | 271 | 234 |
| rows with `quantity` | 237 | 215 |
| rows with `unit_price` | 67 | 50 |
| rows with `amount` | 268 | 234 |
| receipts with unpriced sub-items | 7 | 9 |
| rows sum to the subtotal | 59/63 | 60/66 |
| image width in px (min / median / max) | 228 / 864 / 3024 | 418 / 864 / 2376 |
| image height in px (min / median / max) | 336 / 1296 / 4096 | 648 / 1296 / 4224 |
| labelled values | 1043 | 945 |
| scorer: F1 of the labels | 1.000 | 1.000 |
