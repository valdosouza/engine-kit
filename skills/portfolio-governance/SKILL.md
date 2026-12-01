---
name: portfolio-governance
description: Use when one owner runs several projects at once and asks "where is each project", "what is blocked", "what do I decide today", "does milestone X fit", "open the sprint" - an evidence-driven work tree per project, a decision stock per milestone, one yes per batch, a day queue. It measures, orders and asks; it never decides.
---

# Skill: Portfolio governance (know what is happening; the owner decides, the machine codes)

**Scope**: method
**Maturity**: candidate

Ran in one case for its whole portfolio (two product lines, about ten projects, one owner
with three hours a day for decisions and unattended coding the rest of the time). Optional:
a single-project case does not need it.

**When to use**: more than one project is in flight under one owner, and the owner can no
longer say from memory what is done, what waits and what to decide next; "open the sprint",
"what do I answer today", "is the milestone green", "this front stopped - why", "a new
project starts tomorrow". Also when unattended coding sessions need a supply of decided
work and a single way back to the owner.
**Not for**: the work inside one change ([`change-gate`](../change-gate/SKILL.md)); the
decisions themselves ([`decision-rounds`](../decision-rounds/SKILL.md) - governance only
orders the questions); one front's own epic ([`front-protocol`](../front-protocol/SKILL.md));
tests ([`test-gate`](../test-gate/SKILL.md)).
**Real origin**: case zero - the modernization of a legacy business application, run as a
portfolio of a legacy desktop line and a new web line. The first version passed a baton
between long "orchestrator" sessions and asked the owner for a yes per step; it dissolved
within days, because measuring had no rhythm and the owner's hours went on approvals. The
second version tied the rhythm to the weekly token plan, made the state of every step a
derivation of its evidence, and replaced per-step approvals with one yes per batch and a
blocker as the only way back to the owner.
**Parts**: T116 work tree, T117 tree checker ([`runtime/portfolio/check_tree.py`](../../runtime/portfolio/README.md)), T118 token sprint, T119 decision stock, T120 batch yes, T121 governance never
decides, T122 day queue and T123 generated panel
([`runtime/portfolio/panel.py`](../../runtime/portfolio/README.md)), T124 silent-project alert, T125 three-step
intake, T126 finding containment, T127 versioned baseline, T128 trust per front, T129 one
session per subject, T133 project board, T134 execution queue, T135 decision queue, T136
dependency queue ([`runtime/portfolio`](../../runtime/portfolio/README.md#the-board-and-the-three-queues)),
T137 impediment with an address, T140 one owner session per file - all `candidate`: one
case, optional.
**Works with**: [`decision-rounds`](../decision-rounds/SKILL.md) (the questions the queue
orders), [`front-protocol`](../front-protocol/SKILL.md) (the fronts that code the batch),
[`change-gate`](../change-gate/SKILL.md) (each step of the batch),
[`close-and-retain`](../close-and-retain/SKILL.md) (the front's closing feeds the tree).
**Detail**: [the work-tree format](references/work-tree.md), [the rhythm: sprint, stock,
queue and panel](references/rhythm.md), [closing a governed front](references/front-close.md).
**Templates**: [`PORTFOLIO_PROJECT`](templates/PORTFOLIO_PROJECT.template.md),
[`MILESTONES`](templates/MILESTONES.template.md).
**Changelog**: 2026-11-15 - first version, distilled from case zero's portfolio governance.
2026-11-30 - from the same case's next two weeks: the project board and the three queues
with their session locks (section 6), the impediment with an address (section 5), one owner
session per file and the closing checklist (section 7), the panel in three levels with the
map as the single entrance.

---

## The principle

Governance is **knowing what is happening**, not controlling the work. Knowing makes it
possible to plan a change; applying the change is the job of each project's front; after
every change the cycle comes back to knowing (plan, do, check, act).

Three roles, never mixed:

| Role | Does | Never does |
|---|---|---|
| **Owner** | decides, in a fixed daily budget of hours: blockers, round questions, the yes to the batch, the release words, the proofs that need a human eye | - |
| **Governance session** | measures, orders and asks: runs the checker, closes the sprint, proposes the batch, orders the day queue, publishes the panel, checks every front in its files | write product code; answer a project's question; decide for the owner; read the fronts' conversations instead of their files |
| **Front** (a coding session) | codes the decided steps of its batch, one project per session, records evidence and dates in the tree, and stops on a blocker | code on top of a finding or a missing decision; code in two projects |

The owner directs like a film director: holding the picture, not every brush. Each front
holds one brush, and all of them converge on **one picture of the moment** - the project
board - regenerated every time a session closes. Hence the rule for every session: **a
session needs only definitions to go on**, within its responsibility and with its skills;
one that lacks the responsibility or the skill for an item does not improvise - it says
what is missing and asks the owner for the definition.

The words this skill uses: **project** (an app, an API or a shared library with its own
repository, up to a scope with an end), **subject**, **stage**, **step**, **task**,
**progress** (the six levels of the tree), **milestone** (a delivery cut across projects),
**sprint** (the week of the token plan), **stock** (decided work ready for the machine),
**blocker** (the only way back to the owner).

## 1. One tree per project, and nobody types a state (T116)

Each project has one data file with a rigid shape (template
[`PORTFOLIO_PROJECT`](templates/PORTFOLIO_PROJECT.template.md); the full format in
[`references/work-tree.md`](references/work-tree.md)):

- **Charter**: product, repository, result in one sentence, done criterion, external
  deadline, current tree version, out of scope, fronts, people.
- **Tree**: subjects -> stages -> steps -> tasks. A step is what one session takes from
  start to end; a task has exactly one proof.
- **Progress lines**, dated: started, partial, gate, finding, impediment, resolved, done,
  photo.
- **Open questions**, **Future** (optimisations for the next project of the component) and
  **Change requests** (one per structural finding, with the tree version it produced).

Classifying anything takes six questions, asked in order, stopping at the first yes: own
repository -> project; a theme with its own result -> subject; a phase that delivers
something checkable -> stage; one session from start to end -> step; one proof -> task;
something that happened on a date without closing the task -> progress.

**The state of a step is derived, never written.** The checker reads the recorded proofs
and puts each step on one rung of a six-rung ladder: decision to take, decision taken,
process known, code written, code tested, done. A code step is done when both the test and
the commit are confirmed; a human walk-through or an external acceptance still missing
becomes a **pending proof** listed beside it, never a reason to hold the step. Percentages,
days left, velocity, delay and the critical path are all computed.

Rules that keep the tree honest:

- **Ids are stable**: a new id only at the end; a removed item is recorded in a change
  request with its reason and the id is never reused.
- **One step, one subject**: the same work never appears in two steps. Past work that
  crossed repositories becomes one step per repository, each with its own evidence; future
  work lives in one subject and the others point to it.
- **Narrow every dependency** to the finest item that matters (a task of another step when
  only that task matters). A whole subject as a dependency ties finished work to work not
  yet started; a circular dependency means a wrong pointer.
- **Precedence between projects comes from the owner, checked against the code**: a sheet
  the owner fills in (the order; the run dependency and from when; the build dependency;
  blank when unknown, never guessed), compared with a draft derived from the code. Each
  difference is a question, not a correction of either side.
- **Estimates in calendar days, only on open steps.** The step's clock starts at its first
  `started` line; velocity is real days over estimated days on finished steps.
- **The starting photograph** (old work entering governance): each step enters once, at the
  rung read from documents and code, never from old session transcripts; a step found in
  progress gets a `photo` line as its clock and an estimate of what is left. The past is
  never rebuilt nor accused.

## 2. The checker (T117)

A script reads every project file and the milestones file and returns, per project, subject
and stage: steps per rung, percentage done, **to decide** and **stopped** counts,
cross-project dependencies with their state, the questions holding each step, blockers with
the chain up to the milestone they hold, where to resume (the stage in progress and the
steps ready to start), days left with velocity, and per milestone the critical path, the
stock and the traffic light. It **fails on a format error** (duplicate or orphan id,
unknown dependency, circular dependency, open step without estimate, unknown proof type),
and the front that edited the file fixes it before closing. The script is
[`runtime/portfolio/check_tree.py`](../../runtime/portfolio/README.md):

```text
python runtime/portfolio/check_tree.py <data-dir> [--json] [--today YYYY-MM-DD] [--capacity N] [--notes FILE]
```

It exits non-zero on any format error; `--notes` adds the silent-project alert; the panel
reads its `--json`.

## 3. The sprint, the stock and the traffic light (T118, T119)

- **The sprint is the week of the token plan**: it turns when the weekly limit renews,
  whatever the weekday. The budget has **two currencies**: tokens per milestone (a slice
  of the week each) and the owner's hours (decisions only). Every "does it fit" is answered
  in both.
- **Stock** of a milestone = the estimated days of its steps that are **ready** (decided,
  process known, dependencies met). **Consumption** = slice x capacity / velocity, in days
  per sprint. **Coverage** = stock / consumption, in sprints.
- **Traffic light**: green from 2 sprints (the machine codes; the owner's hours go to
  blockers, release words and proofs), amber from 1 to 2 (machine and decision round in
  parallel), **red below 1** - the code has caught up with the decisions: no new front opens
  on that milestone and it gets a **decision round, not a batch**; the other milestones go
  on.
- Keep the stock **ready for the machine** apart from the stock that only needs a human
  proof: a green made of human proofs is not machine work.

The arithmetic and the formats are in [`references/rhythm.md`](references/rhythm.md).

## 4. One yes per batch, and trust earned per front (T120, T128)

At the turn of the sprint the governance session proposes a **batch** per front: ready
steps of active milestones, within each milestone's slice, in order. The owner gives **one
yes** to the batch, and it counts as the yes of each step in it. Steps that need a human
proof go to the owner's list, not to the machine.

- A batch starts with the **lowest-risk** steps; a run of steps without a structural
  correction (the case used ten) unlocks the higher-risk ones (a legal deadline, a shared
  contract).
- A front that improvised (coded on top of something not written) loses the batch: it goes
  back to a yes per step for one sprint.
- Nothing opens without the yes; a step outside the batch still needs its own.
- **The batch reaches the front as a session brief, its first message**: the context, the
  reading order, the batch ordered from the lowest risk, the rules, the hand-back rule
  (blockers as in section 5, the closing note) and the definition of done. Governance
  checks afterwards by file and by note ([section 7](#7-watching-the-fronts-t121-t129-t124)).

## 5. The blocker is the only way back to the owner (T126)

A front codes only what is **written**: a recorded decision, a rule with an id, a task with
its required proof. Anything else is a blocker. The front records it as a progress line on
its step - `finding`, `gate` (a decision is missing) or `impediment` (with who resolves it)
- with the question in one sentence, the options and a recommendation, and **moves to the
next ready step of the batch** that does not depend on it. Steps that depend on the blocked
one are skipped in cascade. No ready step left -> the front closes.

**An impediment that another session resolves carries its address** (T137): its "Resolves"
cites the step or task of the other project's tree, `<project>:<ITEM>`; when that step does
not exist, a change request creates it first. An impediment that only says "their session
handles it" looks free in every queue, and the work it waits for may have no step at all:
the checker alerts it.

**Finding containment.** New work found during a step passes a gate before it becomes a
task:

1. Without it, does the step still keep its promise? Yes -> **optimisation**, goes to Future.
2. Does it resolve entirely inside the step? The **containment test** asks four questions,
   all must be no: does it change what the step delivers or the proof it requires; does it
   revise a recorded decision; does it touch anything outside the step (another step,
   project or shared contract); does it create a new dependency? Four noes -> **local**: a
   new task in the same step, no owner decision.
3. Otherwise, strong evidence that it is structural (a failing test, an external answer,
   code, an official norm) -> **structural**: stop, open a change request (the finding, the
   evidence, every decision that depends on the fact, every tree item affected, the impact).
   Without strong evidence it is a **suspicion**: a local task whose proof confirms or kills
   it, then back to this question.

Local findings may grow a step by at most **50% of its original estimate**; beyond that the
owner is told, because the step may have been badly designed, and decides whether to go on
or to reassess. Growth is reported split into discovery and change. No tool computes the
ceiling yet (the tree keeps no original estimate): the front states the growth in the
progress line of the local task, and governance reads it.

## 6. The day queue and the panel (T122, T123)

The first session of each day regenerates the queue, at most five minutes of reading, in
this order: **blockers** the owner resolves (the step they hold, the days they unlock, who
resolves) -> pending **release words** -> **human proofs** -> **round questions** ordered
by the days they unlock per minute of the owner. Below: alerts (traffic light, silent
projects, late steps) and sessions outside the rules.

The owner answers each project's question **inside that project's session**, never through
governance; each answer becomes a recorded decision and the step returns to ready.

The **panel** is generated from the trees - nobody types a number - and republished at the
same address. The owner validates through a **decision view per project**: to decide,
decided and waiting for code, code waiting for test, proof only; what is done is hidden.

The day queue, the panel and the decision views come from one command, run at the sprint
turn and for the day queue
([`runtime/portfolio/panel.py`](../../runtime/portfolio/README.md); the README gives the
input shapes):

```text
python runtime/portfolio/panel.py <data-dir> --out <governance-dir> --notes <notes> --usage <usage.json> --sessions <sessions.json> [--sprint <sprint.md>] [--sprint-start <measure.json>] [--write-sprint-start <measure.json>] [--pages] [--back-link <href>]
```

Publishing the HTML at the same address is the case's own step.

**The board and the three queues (T133 to T136).** With `--pages` the same command writes
four more pages, and the panel becomes their door (three levels: what waits for the owner,
one line per milestone and per project, the detail folded until asked for):

| Page | Answers | A row is | Its lock |
|---|---|---|---|
| **Project board** | where is each project, how much is left, what is left to decide - three bars per level: decisions, code, dependencies on other projects | a project, down to its open steps | - |
| **Execution queue** | what to code, in which order | a step ready to code; one free per project | the project |
| **Decision queue** | what to decide, in which order, aligned | a project with its free decisions; a decision that depends on another waits, an heir asks for no session | the project |
| **Dependency queue** | what to resolve first | an open impediment, chained by the item its "Resolves" cites, with one "next step" type and a tab | the item |

- **One order for all of them**: the milestone with the earliest deadline, its critical
  path, what unlocks most, the smaller estimate, the owner's order of the projects.
- **A row that asks for a session has a button that copies its prompt.** The prompt's first
  act is the queue's `--start`: it checks the step's **stamp** (the step in the tree is
  still the one the owner copied) and takes the **lock**, created exclusively - so the same
  work is never opened twice. The session runs `--check` after every finding it records,
  and `--release` when it closes, finished or not.
- The pages only order and hand over: the owner still answers each question inside the
  project's session, and governance still decides nothing.
- With `--events` every measure also records what changed in the trees - a step done, an
  impediment opened or resolved, a finding - and each start, check and release records
  its session's act, as lines of the case's event log (T146, `design`): counts and ids
  from which estimates are later compared with the actual days
  ([the event log](../evaluate-harness/references/event-log.md)).

The tools, the order, the stamp, the locks and the tabs file:
[`runtime/portfolio`](../../runtime/portfolio/README.md#the-board-and-the-three-queues).
When the base has a map of its ecosystem ([`abstraction-ladder`](../abstraction-ladder/SKILL.md)),
the map is the **single entrance**: a box alone on its first row, with no arrows, opens the
panel, and `--back-link` puts the way back on the panel.

## 7. Watching the fronts (T121, T129, T124)

- Governance **checks the file, never only the note**: the tree, the commits and the live
  session list are the evidence; a front's note says where to look.
- Governance never carries an answer from one session to another and never answers a
  project's question.
- **One code session per project**, and **one session per subject**: two sessions never
  work the same subject, so their decisions cannot collide. Governance compares the commits
  and the session list and warns when a session wrote in two projects.
- **Silent-project alert**: a project on an active milestone with no front note for 7 days
  raises an alert; off any milestone, 30 days asks "freeze formally or resume".
- Every front closes by appending one line to the fronts' notes file (date, session,
  project and subject, what is done, what is pending, where to resume), updating its tree
  with proofs and dates, running the checker to zero errors, regenerating the board and
  releasing its lock. The whole sequence: [closing a governed front](references/front-close.md).
- **Every file has one owner session, and only that session commits it** (T140), with the
  owner's release word given in it: the project's front owns the code, the project's folder
  and tree, its line of the notes and its prompt; the governance session owns the rest of
  the governance folder and every generated file; the workspace session owns the root
  rules, decisions, agents and skills. A commit request from another session never counts;
  an error found in another owner's file is a `finding`, taken by the owner to that session.

## 8. Scope, milestones and new projects (T127, T125)

- **The end of a project is relative to a versioned baseline scope.** An approved structural
  change makes a new tree version of each affected project, with the before and after.
- A **milestone** is a delivery cut: a date and its source, a closed list of items, a
  declared minimum, a cut rule, and the candidates to leave named in advance (template
  [`MILESTONES`](templates/MILESTONES.template.md)). Milestone dates move only at the
  **monthly scope review** (the first sprint turn of each month): change requests, findings
  outside the cut, dates and slices, measured in both currencies.
- **A new project enters in three times**: register it (outside the counts), collect its
  facts, and raise its pending items only when work on it starts. No project file before the
  owner says work started.

## 9. The rituals

| When | The governance session |
|---|---|
| **Sprint turn** | runs the checker and the panel; closes the last sprint (planned vs done, blockers opened and answered, what stopped and why, checked in the files); records the turn's measure; opens the new sprint with the budget in both currencies, the stock and "does it fit"; proposes the batch and the decision round; asks for **one yes** (at most 20 minutes of the owner) |
| **Day queue** | regenerates the queue, the panel, the board and the three queues; nothing else |
| **Stock trigger** | when a front's closing drops a milestone's coverage below 1, the queue shows "decision round - milestone X" and no new front opens there |
| **Monthly** | the scope review of section 8 |
| **Close** | updates its short state file (where it stopped, what is left to check), and prepares the commit; it never opens its own successor |

## Anti-patterns

- **A baton-passing orchestrator.** A long session that hands over at its context limit has
  no rhythm and loses what it measured. Tie the measure to the sprint turn and the day queue.
- **A yes per step.** The owner's hours go on approvals instead of decisions. One yes per
  batch, and the blocker as the way back.
- **Typing the state.** A hand-written "70% done" drifts from the evidence the same day.
  Record proofs and dates; let the checker derive the rest.
- **Coding on top of a finding.** It feels faster and produces work nobody decided. Record
  the blocker and move to the next ready step.
- **Governance that answers.** Answering a project's question from outside its session
  splits the decision from the place that records it. Order the question; the owner answers
  in the project.
- **Trusting the note.** A note says what the front believes happened. Check the tree and
  the commits.
- **Committing for another session.** Governance fixing a front's tree, or a front
  committing the regenerated panel, puts work under a release word given elsewhere. One
  owner per file; the rest is a finding.
- **Opening work from memory.** Two sessions on one project, or one step opened twice,
  come from starting without the queue. Copy the prompt; let its first act take the lock.

## Checklist before the hand-off

- [ ] The checker ran with 0 errors over every project file and the milestones file.
- [ ] Every milestone has a traffic light; a red one got a decision round, not a batch.
- [ ] The batch holds only ready steps of active milestones, lowest risk first, and the owner gave one yes.
- [ ] The day queue lists blockers first, each with the days it unlocks.
- [ ] Every front's closing was checked in its files, not only in its note.
- [ ] No session wrote in two projects; no subject has two sessions; no lock without a session.
- [ ] Every open impediment that another session resolves cites its item; no file was committed by a session that does not own it.
- [ ] Silent projects were raised; the panel was regenerated, not typed.
- [ ] Governance asked only its own questions, one per message.
