# What goes wrong

Written by `vlmdoc-errors`. Each wrong, missed or invented value gets one label.
Near miss: text at least 80% similar to the true value. The tables list the
12 most common labels per run; the JSON file has all of them.

## qwen3vl-2b, synth:test

560 errors in 200 of 300 images.

| field | what happened | count |
|---|---|---|
| line_items.description | missed | 105 |
| invoice_date | not in ISO form | 84 |
| due_date | not in ISO form | 67 |
| due_date | invented: invoice date repeated | 43 |
| po_number | letter O and zero mixed up | 30 |
| line_items.amount | wrong number | 25 |
| invoice_date | order date | 20 |
| due_date | invented: not in ISO form | 17 |
| customer_name | took the ship-to company | 16 |
| line_items.unit_price | wrong number | 16 |
| line_items.amount | missed | 14 |
| line_items.quantity | missed | 14 |

## qwen3vl-4b, synth:test

292 errors in 205 of 300 images.

| field | what happened | count |
|---|---|---|
| po_number | invented: customer number | 129 |
| customer_name | took the ship-to company | 98 |
| vendor_tax_id | invented: customer number | 18 |
| po_number | invented: other | 16 |
| due_date | invented: order date | 6 |
| shipping | invented: other | 6 |
| due_date | invented: invoice date repeated | 4 |
| invoice_date | day and month swapped | 2 |
| line_items.amount | wrong number | 2 |
| subtotal | wrong number | 2 |
| customer_name | different text | 1 |
| customer_name | near miss | 1 |

## qwen3vl-2b, cord:test

195 errors in 66 of 100 images.

| field | what happened | count |
|---|---|---|
| line_items.description | near miss | 91 |
| line_items.amount | wrong number | 29 |
| line_items.row | extra row | 26 |
| line_items.description | different text | 13 |
| tax_amount | wrong number | 11 |
| total | wrong number | 9 |
| line_items.row | missing row | 6 |
| line_items.unit_price | wrong number | 4 |
| subtotal | wrong number | 3 |
| line_items.quantity | wrong number | 2 |
| tax_amount | missed | 1 |

## qwen3vl-4b, cord:test

123 errors in 56 of 100 images.

| field | what happened | count |
|---|---|---|
| line_items.description | near miss | 58 |
| line_items.amount | wrong number | 21 |
| line_items.description | different text | 10 |
| total | wrong number | 9 |
| line_items.row | extra row | 5 |
| tax_amount | wrong number | 5 |
| line_items.row | missing row | 4 |
| subtotal | wrong number | 4 |
| line_items.quantity | missed | 3 |
| line_items.quantity | wrong number | 1 |
| line_items.unit_price | missed | 1 |
| line_items.unit_price | wrong number | 1 |
