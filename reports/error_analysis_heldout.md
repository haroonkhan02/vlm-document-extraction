# What goes wrong

Written by `vlmdoc-errors`. Each wrong, missed or invented value gets one label.
Near miss: text at least 80% similar to the true value. The tables list the
12 most common labels per run; the JSON file has all of them.

## 4b-rules-held, synth:test

190 errors in 136 of 200 images.

| field | what happened | count |
|---|---|---|
| po_number | invented: customer number | 95 |
| customer_name | took the ship-to company | 57 |
| vendor_tax_id | invented: customer number | 11 |
| po_number | invented: other | 8 |
| due_date | invented: invoice date repeated | 3 |
| due_date | invented: order date | 3 |
| customer_name | near miss | 2 |
| invoice_date | order date | 2 |
| line_items.amount | wrong number | 2 |
| invoice_date | day and month swapped | 1 |
| line_items.quantity | wrong number | 1 |
| line_items.unit_price | wrong number | 1 |

## 4b-slots-held, synth:test

70 errors in 61 of 200 images.

| field | what happened | count |
|---|---|---|
| po_number | invented: customer number | 31 |
| customer_name | took the ship-to company | 13 |
| vendor_tax_id | invented: customer number | 5 |
| due_date | invented: invoice date repeated | 4 |
| due_date | invented: order date | 3 |
| customer_name | near miss | 2 |
| invoice_date | day and month swapped | 2 |
| po_number | invented: other | 2 |
| invoice_date | order date | 1 |
| line_items.amount | wrong number | 1 |
| line_items.quantity | wrong number | 1 |
| po_number | different text | 1 |
