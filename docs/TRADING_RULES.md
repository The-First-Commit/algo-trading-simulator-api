# Trading Rules (Proposed)

Status: waiting for agreement from the portfolio owner.

## Market order request

- symbol: uppercase, trimmed, 1 to 30 characters
- quantity: greater than 0, at most 8 decimal places
- client_order_id: UUID, unique per user
- The client never sends a price. The server fetches it.

## Precision and rounding

- Use Decimal, never float. Store 8 decimal places.
- total_amount = quantity * unit_price, rounded with ROUND_HALF_UP.
- Reject quantities with more than 8 decimal places.
- Reject orders whose total_amount rounds to 0.

## Cost basis

- Average cost = cost_basis / quantity.
- Buy: add quantity, and add total_amount to cost_basis.
- Partial sell: subtract cost_basis * sell_quantity / quantity
  (rounded to 8 places, ROUND_HALF_UP) from cost_basis.
- Full sell: set quantity and cost_basis to 0.

## Open questions

1. /trades/buy and /trades/sell, or /orders with a side field?
2. A symbol can exist on several exchanges. How is the asset picked?
