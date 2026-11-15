# orders-sync - charter

**Scope**: method
**Updated**: 2026-03-16 - front session 11, SYNC

## Charter

- **Product**: Acme order platform (fictional)
- **Repository**: orders-sync / git / origin
- **Result**: orders reach the warehouse system every night
- **Done criterion**: every step of the current tree done - every task with a recorded proof
- **External deadline**: none
- **Current tree**: v1 - 2026-03-01 - starting photograph
- **Out of scope**: the warehouse system itself
- **Fronts**: prompts/front-orders-sync.md
- **People**: owner A, developer D

## Tree v1

### SYNC / Order sync

- **Result**: the warehouse holds every paid order by the next morning
- **Depends on**: -
- **Fronts**: prompts/front-orders-sync.md section 2

#### SYNC.E1 / Nightly sync

- **Depends on**: -
- **Process**: -

##### SYNC.E1.P1 / Export orders

- **Estimate**: 2
- **Depends on**: -

| Task | What is proved | Required proof | Recorded proof |
|---|---|---|---|
| SYNC.E1.P1.T1 | the export is committed | commit | c0ffee1 (orders-sync, main) |
| SYNC.E1.P1.T2 | one paid order is exported | unit test | test_export_paid_order passes |
| SYNC.E1.P1.T3 | the whole suite passes against staging | suite | - |

##### SYNC.E1.P2 / Import confirmations

- **Estimate**: 3-5
- **Depends on**: acme-api:AUTH.E1.P1
- **Process**: docs/design/sync.md section 4

| Task | What is proved | Required proof | Recorded proof |
|---|---|---|---|
| SYNC.E1.P2.T1 | the import is committed | commit | d00d123 (orders-sync, branch import) |
| SYNC.E1.P2.T2 | a confirmation marks the order shipped | unit test | - |

## Progress

| Date | Item | Type | What | Resolves |
|---|---|---|---|---|
| 2026-03-01 | SYNC.E1.P1 | photo | 5 code tested - suite log of 2026-02-27 | - |
| 2026-03-03 | SYNC.E1.P1 | impediment | the staging database refused the export user | owner A grants the user |
| 2026-03-04 | SYNC.E1.P1 | resolved | the user was granted | - |
| 2026-03-12 | SYNC.E1.P1.T3 | impediment | the staging queue is down | the hosting vendor |
| 2026-03-16 | SYNC.E1.P2 | started | front session 11 opened the step | - |

## Open questions

| Id | Question | Where | Holds | Deadline | Gate |
|---|---|---|---|---|---|

## Future

| Id | Improvement | Origin | Reference to what was delivered |
|---|---|---|---|

## Change requests

| CR | Finding | Evidence | Decision | Tree version |
|---|---|---|---|---|
