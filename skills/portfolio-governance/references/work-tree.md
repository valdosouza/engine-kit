# The work-tree format

**Scope**: method

Companion of the [`portfolio-governance`](../SKILL.md) skill, sections 1 and 2. The format
is rigid on purpose: the checker and the panel are generated from it, so the sections, the
labels and the columns below are fixed, and the checker refuses a file that departs from
them.

## 1. Files

- One file per project: `<governance>/data/<project>.md`, from the
  [`PORTFOLIO_PROJECT`](../templates/PORTFOLIO_PROJECT.template.md) template.
- One milestones file: `<governance>/data/milestones.md`, from the
  [`MILESTONES`](../templates/MILESTONES.template.md) template. A milestone only points at
  items of several projects; it has no scope of its own.
- Projects only registered (no charter, no tree yet) live in one file whose name starts with
  `_`; the checker skips it and they stay out of the counts.

Who writes: the session that worked the subject, when it closes; the starting photograph,
once. Nobody writes a derived number or a state. When parallel reading agents take the
photograph, each writes one fragment per project and subject in a rigid mould with section
markers; a script joins the fragments deterministically into the project file (the case's
own - the kit ships none), and only the conductor commits.

## 2. Ids

A subject gets a short upper-case code (`ORD`, `AUTH`, 1 to 8 letters or digits). Below it,
the position: `ORD.E3` (stage), `ORD.E3.P2` (step), `ORD.E3.P2.T1` (task). An item of
another project is `<project>:<id>`. Ids are never reused: an item that leaves the tree is
recorded in a change request.

## 3. Fields

- **Depends on**: ids separated by ` / `, or `-`. A step inherits its stage's and subject's
  dependencies, so a subject's own field is almost always `-`.
- **Process** (on the stage, required; on the step, optional): `-` until the design of the
  stage is written; then a reference a person can open (document and section). It is the
  proof of the rung "process known".
- **Estimate** (step only): calendar days, a number (`2`) or a range (`1-3`). Required on
  every open step; a finished step keeps the estimate it had while open (velocity is
  measured against it); a step that the starting photograph found finished has none; a step
  it found in progress estimates what is left.
- **Task**: one row of the step's table - what is proved (a sentence someone checks without
  reading code), the required proof type, and the recorded proof (a reference someone can
  open, or `-`). **A task is done if and only if its recorded proof is not `-`.**

### Proof types and the rung each one reaches

| Proof type | What it is | Rung |
|---|---|---|
| `decision recorded` | the owner's decision, with its id and where it is | 2 decision taken |
| `document` | a written, checkable document (a reading of the legacy, a guardian's opinion, an inventory) | 2 decision taken |
| the stage's or step's **Process** field filled | the design is written | 3 process known |
| `commit` / `build` | code committed on some branch / the executable builds (work without a suite) | 4 code written |
| `unit test` / `suite` / `gate` / `external acceptance (staging)` | an automated test, the whole suite, the method's gates, an external system accepting it in staging | 5 code tested |
| `owner walk-through` / `external acceptance (production)` / `customer check` | the owner walked the screen logged in; the external system accepted it in production; the result checked at a customer | 5 while a task is missing; count as the confirmed test (section 4) |
| `published` | on the main branch, the remote or deployed - the owner's act | **outside the ladder**: listed as a pending release word |

### Progress types

`started` (the step's clock) / `partial` / `gate` / `finding` / `impediment` (with
"Resolves": who or what resolves it; open until a `resolved` line on the same item) /
`resolved` / `done` (the step's end) / `photo` (starting photograph only: the rung read and
its source).

**An impediment that another session resolves cites the item that resolves it** (T137):
its "Resolves" names the step or the task of that project's tree, as `<project>:<ITEM>`.
When the item does not exist there, it is created first, by a change request in the tree of
the project that will do the work. Without the item nothing can chain the impediment to the
work that resolves it: the dependency queue shows it as free, and that work may not even
have a step. The checker raises an **impediment without an address** when a "Resolves"
carries a session word (`--session-words`) and cites no item that exists in a tree. In the
source case such a line stood first in the queue while the two decisions it waited on had
no step in the other project's tree.

**The `suite` proof** is the whole suite passing, run **once per step, at the end, on the
step's last commit** (T139, [batch execution](../../change-gate/references/batch-execution.md)
section 1.9); the partial test of each change is not this proof. It is recorded with the
commit, the count and the time: `acme-api 120/120 at a1b2c3d, 95 s`.

### Open questions

Id, the question in plain words, where it lives, what it holds (ids, or `-`), external
deadline, and the gate: `decision` (the owner's choice within scope) / `structural` (goes
to a change request) / `local` (becomes a task) / `suspicion` (becomes a proof task) /
`optimisation` (goes to Future). **Only `decision` and `structural` hold what they point
at**; the other three are records.

## 4. The ladder: how the state of a step is derived

The checker tests, in this order, and takes the first that holds:

1. Every counted task has a proof (all but `published`) -> **done**. A code step is also
   done when **the test and the commit are confirmed**: no `commit`, `build`,
   `decision recorded`, `document`, `unit test`, `suite` or `gate` task left at `-`, and at
   least one test proof recorded. A walk-through, external acceptance or customer check
   still at `-` becomes a **pending proof**: listed, never holding the step.
2. Some rung-5 proof is recorded -> **code tested**.
3. Some rung-4 proof is recorded -> **code written**.
4. A decision is pending on the step or around it -> **decision to take**.
5. The Process field is filled -> **process known**.
6. Otherwise -> **decision taken**.

A step may skip rungs; skipping is what happened, not an error.

**Pending decision.** On the step: a `decision recorded` task at `-`, or an open question
with gate `decision` or `structural` that holds the step, one of its tasks, its stage or its
subject. Around the step: a step it depends on (directly or by inheritance) is pending.
Without code yet the step falls to "decision to take", and this propagates along the
dependencies; with code already written it keeps its rung and counts as **to decide**.
A pending decision propagates only through a dependency not yet met.

**A dependency is met** when the item it points at is delivered: a task with its proof, a
step done, a stage or subject with all its steps done. An unmet dependency leaves the step
on its rung but **waiting**.

**Impeded** = an open impediment on the step or one of its tasks, or a dependency on an
impeded step. **Stopped** = to decide + impeded, counted once. **Ready to start** = not
done, dependencies met, no pending decision, no impediment.
A `resolved` line closes the most recent impediment of the same item, and an impediment
written on a stage or subject goes down to every step below it.
A stage, subject or project is **done** when every step below it is done, **in progress**
when an open step has a clock or code or when done and open steps mix, else **to start**.

## 5. Dates

- **Start** = the `photo` line if any, else the first `started` of the step or one of its
  tasks. **End** = the step's `done` (or its last task's). Neither is typed on the step.
- **Days open** = today - start. **Late** = days open above the estimate's maximum.
- **Velocity** = real days / estimated days over finished steps with start and end (range
  midpoint; real days at least 1; summed per project, not averaged).
- **Days left** = sum of open steps' estimates, with how many of them are stopped. Per
  milestone, the **critical path**: the longest chain of open steps linked by dependency;
  "fits" when its maximum is within the deadline, "may not fit" when only its minimum is,
  "does not fit" otherwise. The chain includes open dependencies outside the milestone,
  marked as such.
- **Forecast** = today + days left x the project's velocity (1 until measured), labelled
  sequential.

## 6. What the checker reports

The checker is [`runtime/portfolio/check_tree.py`](../../../runtime/portfolio/README.md).

- **Error** (the file does not pass): duplicate or orphan id; unknown or circular dependency;
  a step without tasks; an open step without estimate; a stage without Process; an unknown
  proof, progress or gate type; a progress line on an unknown item; a step whose only task
  is `published`. Any other departure from the fixed sections, labels, columns and
  milestone fields is an error too.
- **Alert**: a late step; code before the process (rung 4 or 5 with no Process, started
  after the starting photograph); a milestone that does not fit; a red traffic light; a
  silent project; an impediment without an address (section 3 - an alert and not an error,
  so that trees written before the rule still count). Code before the process counts from the earliest `photo` line of the
  portfolio (always, when there is none). The 50% ceiling on local findings (skill section 5)
  is not computed by any tool yet - the tree keeps no original estimate - so the front
  that adds a local task states the growth in its progress line, and governance reads it.
- **Warning**: a `photo` rung that disagrees with the derived one; a step with code and no
  clock; a done step without `done` when it had a clock; a question holding a finished step;
  a pending proof; a pending publication. Also: a `photo` with no readable rung, `done` on
  a step the count sees open, a `commit` task at `-` in a step with a test proof, a progress
  line on a stage or subject, a missing Charter field, and a reference to a project that
  has no file yet (a warning, not an error).

## 7. What is never written

The state of any item, percentages, counts per rung, to decide, stopped, days left, start,
end, days open, delay, velocity, forecast dates and the critical path. Decisions and
technical detail live in the subject's prompt; the tree only points at them. A vertical bar
inside a cell breaks the table: write `/`.
