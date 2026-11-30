# Tabs of the dependency queue

**Scope**: method

The rule that says in which tab of the dependency queue each open impediment appears. Read by
`runtime/portfolio/dependency_queue.py`; the checker skips this file (its name starts with `_`).
A fictional portfolio: the day-to-day tab comes first, and what waits for a vendor or for the
go-live decision stays in its own tab.

## How the tab is chosen

1. The item is under "Pinned items": it goes to the tab written there.
2. Else the first tab of the table, top to bottom, one of whose words is in the impediment's
   "What" or "Resolves" (a whole word, case ignored).
3. Else, when the dependency waits for another one that sits in a tab apart, it goes with it.
4. Else the tab without words.

The tabs appear in the order of the table. Words are separated by semicolons.

## Tabs

| Tab | Name | Words | When to look |
|---|---|---|---|
| daily | Day to day | - | What can be resolved and released while the work goes on. |
| vendor | Vendors | vendor; hosting | Waits for a supplier. Only check whether it has delivered. |
| go-live | Go-live | DNS; production domain | Opens when the owner decides to go live. |

## Pinned items

An item the words put in the wrong tab goes here, at the owner's request. "Item" is
`<project>:<item>`, as in the queue.

| Item | Tab | Why |
|---|---|---|
| `acme-web:INV.E2.P1` | go-live | owner A, 2026-03-18: the invoice layout is only checked with the production domain |
