# acme-api - charter

**Scope**: method
**Updated**: 2026-03-18 - front session 12, ORD

## Charter

- **Product**: Acme order platform (fictional)
- **Repository**: acme-api / git / origin
- **Result**: orders are taken, paid and tracked through one API
- **Done criterion**: every step of the current tree done - every task with a recorded proof
- **External deadline**: none
- **Current tree**: v1 - 2026-03-01 - starting photograph
- **Out of scope**: the storefront screens (acme-web)
- **Fronts**: prompts/front-acme-api.md
- **People**: owner A, developer B

## Tree v1

### ORD / Orders

- **Result**: an order goes from cart to paid
- **Depends on**: -
- **Fronts**: prompts/front-acme-api.md section 2

#### ORD.E1 / Order endpoints

- **Depends on**: -
- **Process**: docs/design/orders.md section 2

##### ORD.E1.P1 / Create an order

- **Estimate**: 2-4
- **Depends on**: -

| Task | What is proved | Required proof | Recorded proof |
|---|---|---|---|
| ORD.E1.P1.T1 | the create endpoint is committed | commit | a1b2c3d (acme-api, main) |
| ORD.E1.P1.T2 | the whole suite passes with it | suite | acme-api 120/120 |
| ORD.E1.P1.T3 | the owner created an order on the screen, logged in | owner walk-through | - |
| ORD.E1.P1.T4 | the endpoint is deployed | published | - |

##### ORD.E1.P2 / Cancel an order

- **Estimate**: 2
- **Depends on**: ORD.E1.P1

| Task | What is proved | Required proof | Recorded proof |
|---|---|---|---|
| ORD.E1.P2.T1 | the cancel endpoint is committed | commit | e4f5a6b (acme-api, branch cancel) |
| ORD.E1.P2.T2 | a cancelled order cannot be paid | unit test | - |

##### ORD.E1.P3 / Order history

- **Estimate**: 1-2
- **Depends on**: ORD.E1.P1

| Task | What is proved | Required proof | Recorded proof |
|---|---|---|---|
| ORD.E1.P3.T1 | the history endpoint is committed | commit | - |
| ORD.E1.P3.T2 | the whole suite passes with it | suite | - |

#### ORD.E2 / Refunds

- **Depends on**: -
- **Process**: -

##### ORD.E2.P1 / Refund rule

- **Estimate**: 1
- **Depends on**: -

| Task | What is proved | Required proof | Recorded proof |
|---|---|---|---|
| ORD.E2.P1.T1 | the refund rule is written and checkable | document | - |
| ORD.E2.P1.T2 | the refund is committed | commit | - |

### AUTH / Authentication

- **Result**: every call carries a valid token
- **Depends on**: -
- **Fronts**: prompts/front-acme-api.md section 3

#### AUTH.E1 / Tokens

- **Depends on**: -
- **Process**: -

##### AUTH.E1.P1 / Token lifetime

- **Estimate**: 1
- **Depends on**: -

| Task | What is proved | Required proof | Recorded proof |
|---|---|---|---|
| AUTH.E1.P1.T1 | the owner chose how long a token lives | decision recorded | - |
| AUTH.E1.P1.T2 | the lifetime is committed | commit | - |

##### AUTH.E1.P2 / Token refresh

- **Estimate**: 2-3
- **Depends on**: AUTH.E1.P1

| Task | What is proved | Required proof | Recorded proof |
|---|---|---|---|
| AUTH.E1.P2.T1 | the refresh is committed | commit | - |
| AUTH.E1.P2.T2 | an expired token is refreshed once | unit test | - |

## Progress

| Date | Item | Type | What | Resolves |
|---|---|---|---|---|
| 2026-03-02 | ORD.E1.P1 | started | front session 3 opened the step | - |
| 2026-03-06 | ORD.E1.P1 | done | test and commit confirmed | - |
| 2026-03-09 | ORD.E1.P2 | started | front session 9 opened the step | - |
| 2026-03-10 | ORD.E1.P2.T1 | partial | cancel endpoint committed; its test is next | - |

## Open questions

| Id | Question | Where | Holds | Deadline | Gate |
|---|---|---|---|---|---|
| AUTH-Q1 | How long does a token live before it must be refreshed? | prompts/front-acme-api.md section 3 | AUTH.E1.P1 | - | decision |
| ORD-Q2 | Should cancelling also release the reserved stock? | prompts/front-acme-api.md section 2 | ORD.E1.P2 | - | local |

## Future

| Id | Improvement | Origin | Reference to what was delivered |
|---|---|---|---|
| ORD-F1 | Bulk order import | ORD-Q2 review | ORD.E1.P1 |

## Change requests

| CR | Finding | Evidence | Decision | Tree version |
|---|---|---|---|---|
