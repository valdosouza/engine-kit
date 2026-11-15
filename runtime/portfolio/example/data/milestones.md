# Portfolio milestones

**Scope**: method
**Updated**: 2026-03-15 - governance session, sprint turn

## M1 / Orders go live

- **Deadline**: 2026-04-10
- **Deadline source**: owner decision, sprint turn of 2026-03-15
- **Result**: customers place, cancel and see their orders, and the warehouse receives them
- **Minimum**: create and cancel proved by test and commit; the nightly export proved against staging
- **Cut**: order history may wait for D1; nothing else enters
- **Slice**: 30% until 2026-03-31 / 50%

| Item | Why this item counts |
|---|---|
| acme-api:ORD.E1 | the order endpoints the screens and the sync call |
| acme-web:INV.E1 | the invoice screen customers asked for |
| orders-sync:SYNC.E1 | the warehouse needs the orders |

## D1 / Hardening after go-live

- **Deadline**: to decide
- **After**: M1
- **Deadline source**: owner decision
- **Result**: tokens expire and refresh
- **Slice**: -

| Item | Why this item counts |
|---|---|
| acme-api:AUTH.E1 | tokens without a lifetime are the first risk after go-live |
