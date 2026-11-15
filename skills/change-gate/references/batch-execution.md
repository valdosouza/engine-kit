# Executing a governed batch: the execution card, the blocker, the draft DDL

**Scope**: method

Companion of the [`change-gate`](../SKILL.md) skill, for a step that a portfolio governs
([`portfolio-governance`](../../portfolio-governance/SKILL.md): a work tree, milestones, a
batch with one yes). It adds three things to the gate's sequence: the **execution card**
before the first yes (T111), the **blocked step** instead of improvisation (T105), and the
**draft DDL** kept beside the prompt (T131). Distilled from case zero - the modernization
of a legacy business application - where unattended fronts coded a batch while the owner
was away: one day of fixes committed on top of findings that no step held (nine commits
that no milestone counted) is what these rules exist to prevent.

## 1. The execution card (T111) - before the first yes

**Before any product code on a governed step.** Not needed for a read-only question, or
for a step whose only proof is a `document` (that step still has to be in the tree).

### 1.1 Place the work

1. Find the step in the project's tree file: name, estimate, depends on, the stage's
   Process, the tasks with their required and recorded proofs.
2. Run the tree checker and read "where to resume": is the step **ready to start**? Note
   the milestone it counts in, or "sustaining".
3. **No step in the tree?** Then the work is a finding, and it goes through the change door
   first ([`portfolio-governance`](../../portfolio-governance/SKILL.md) section 5): local ->
   a new task in an existing step; optimisation -> Future; structural -> a change request
   with evidence, and the owner's decision that the new step enters. **No step, no card.**

### 1.2 The gate: is the step ready?

Ready = not done, dependencies met, no pending decision on it or around it, no open
impediment. Check:

- **Decisions**: every `decision recorded` task has its proof; the question that holds the
  step is answered; what the card will do is **written** in some recorded decision.
- **Process**: the stage has its Process (the design, an earlier card, the plan). `-` on
  the stage means code before the process: stop and write the design first (a `document`
  step, not a code step).
- **Dependencies**: all met (the checker says).
- **Impediment**: none open on the step or its tasks.

If any fails, **refuse the card**, record the blocker (section 2) and move on. Never start
"only the part that works".

### 1.3 Rules by id

When the step touches a rule-heavy domain with a catalog (T15), ask the domain's oracle (or
read the catalog) and paste on the card the rule ids with source, validity, the state on
each system and the vector that proves it. A rule without an id gets its catalog entry
proposed and registered **in the same commit as the card**. No domain rule enters code
without an id; what the source leaves open is the owner's decision, not the code's choice.

### 1.4 Collision pre-flight

- The working copy: modified files outside this front are listed and **never touched**;
  if the step needs one of them, stop and ask.
- One worktree per front ([`front-protocol`](../../front-protocol/SKILL.md)); local-only
  branches need care with rebases.
- Other fronts in the same repository: the fronts' notes and the open-session list say who
  is open where. Two code sessions on one project is forbidden: stop and tell the owner.
- Files shared with another open step of the same repository: agree the order before the
  first yes.

### 1.5 Write the card

One file per card, beside the subject's documents in the knowledge base (never in the code
folder). Sections, in this order:

1. **State**: date; what is already done and committed; what is left.
2. **Step(s) and milestone**: `project:SUBJ.E<n>.P<n>`, the milestone, the estimate, the
   batch of the sprint if any.
3. **Decisions it rests on**: the decision ids and where they are - and what the card does
   NOT decide.
4. **Rules by id** and their vectors (1.3).
5. **Where to change**: files and functions (with lines when known); what needs no
   treatment, and why.
6. **Order of changes**: numbered, **each with its own test and its own commit**; the first
   is always the lowest risk.
7. **Locks**: what the card never does (send to an outside system, publish, touch a
   customer's data, convert an encoding...), the project's own staging locks.
8. **Done criterion**: the required proof of each task, what closes the step and what is
   left to the owner (a walk-through, an external acceptance, a customer check).
9. **Result** (filled while executing): per change, what came out, the test, the commit,
   the findings.

### 1.6 The yes

- A step **in the sprint's batch** with the owner's yes may start: follow the batch order,
  lowest risk first.
- A step **outside the batch**, or a front under structural correction (it lost the batch
  for improvising): ask the owner for the card's yes, one question per message, saying what
  the card will do and what it will not.

### 1.7 Execute with the card

- Record the step's `started` line in the tree today: it is the velocity clock.
- One change of the order at a time: change, test, prove, commit (where a release word is
  required, the commit is prepared), note it in **Result**.
- Never mark a task done without its recorded proof. What needs a human eye goes to the
  owner, listed in the closing note.

## 2. The blocked step and the cascade skip (T105)

A front codes only what is written. On **a new finding** (not on the card nor in the tree),
**a missing decision** (a new question, a `decision recorded` task without proof, a rule
without id, a design option the card did not close) or **an impediment** (an unmet
dependency, a proof failing outside the step):

1. **Stop that step.** Never code on top of it, never "the part that already works".
2. **Record the blocker in the tree, in the same turn**: a progress line (`impediment` with
   who resolves it, or `finding`), or an open question with gate `decision` holding the
   step - the question in plain words, the options and a recommendation. Note it on the card
   too.
3. **Say how many days of steps it holds**: the step's estimate plus every step that
   depends on it.
4. **Move to the next ready step of the batch that does not depend on it.** Steps that
   depend on the blocked one are skipped in cascade, not attempted.
5. No ready step left -> close the front.

A local finding that fits inside the step becomes a new task of that step (with its
required proof) - after it is recorded, never before.

The blocker is the only way back to the owner: the day queue puts it on top, and the
owner answers it inside the project's session.

## 3. Draft DDL beside the prompt (T131)

When a front's prompt designs a schema change before the migration exists:

- The draft is a `.sql` file **beside the prompt** (`<prompt>-ddl-<topic>-draft.sql`),
  **never applied** to any database.
- Its syntax is **checked by a parser** (the database's own dry-run or a SQL parser), and
  the check is recorded in its header with the date.
- It is **reviewed** with the prompt's round (the conceptual guardian, the decision ids it
  implements).
- Its **migration number is left "to confirm"**: parallel worktrees reserve numbers, and
  the number is taken when the migration is written in the code repository.
- When the real migration exists, the draft's header points at it (file and commit) and
  the draft stays as history: it is never deleted and never edited again.
