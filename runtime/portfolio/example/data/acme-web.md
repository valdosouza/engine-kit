# acme-web - charter

**Scope**: method
**Updated**: 2026-02-10 - front session 7, INV

## Charter

- **Product**: Acme order platform (fictional)
- **Repository**: acme-web / git / origin
- **Result**: a customer sees and downloads every invoice of an order
- **Done criterion**: every step of the current tree done - every task with a recorded proof
- **External deadline**: none
- **Current tree**: v1 - 2026-03-01 - starting photograph
- **Out of scope**: the order endpoints (acme-api)
- **Fronts**: prompts/front-acme-web.md
- **People**: owner A, developer C

## Tree v1

### INV / Invoices

- **Result**: invoices are visible on the order screen
- **Depends on**: -
- **Fronts**: prompts/front-acme-web.md section 2

#### INV.E1 / Invoice screen

- **Depends on**: -
- **Process**: docs/design/invoices.md section 1

##### INV.E1.P1 / Invoice list

- **Estimate**: 2-3
- **Depends on**: acme-api:ORD.E1.P2

| Task | What is proved | Required proof | Recorded proof |
|---|---|---|---|
| INV.E1.P1.T1 | the list is committed | commit | - |
| INV.E1.P1.T2 | a cancelled order shows no invoice | unit test | - |
| INV.E1.P1.T3 | the owner walked the list, logged in | owner walk-through | - |

##### INV.E1.P2 / Invoice download

- **Estimate**: 1
- **Depends on**: -

| Task | What is proved | Required proof | Recorded proof |
|---|---|---|---|
| INV.E1.P2.T1 | the download is committed | commit | - |
| INV.E1.P2.T2 | the downloaded file opens | unit test | - |

#### INV.E2 / Invoice layout

- **Depends on**: -
- **Process**: -

##### INV.E2.P1 / Layout per country

- **Estimate**: 3
- **Depends on**: -

| Task | What is proved | Required proof | Recorded proof |
|---|---|---|---|
| INV.E2.P1.T1 | the owner chose the countries with their own layout | decision recorded | - |
| INV.E2.P1.T2 | the layouts are drawn | document | - |

## Progress

| Date | Item | Type | What | Resolves |
|---|---|---|---|---|

## Open questions

| Id | Question | Where | Holds | Deadline | Gate |
|---|---|---|---|---|---|
| INV-Q1 | Does every country get its own invoice layout, or one layout with country fields? | prompts/front-acme-web.md section 3 | INV.E2 | - | structural |

## Future

| Id | Improvement | Origin | Reference to what was delivered |
|---|---|---|---|

## Change requests

| CR | Finding | Evidence | Decision | Tree version |
|---|---|---|---|---|
