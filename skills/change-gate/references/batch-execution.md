# Executing a governed batch: the execution card, the blocker, the draft DDL

**Scope**: method

Companion of the [`change-gate`](../SKILL.md) skill, for a step that a portfolio governs
([`portfolio-governance`](../../portfolio-governance/SKILL.md): a work tree, milestones, a
batch with one yes). It adds to the gate's sequence: the **execution card** before the
first yes (T111), read by an **independent reader** before any code (T138), with **the
related tests per change and the whole suite once per step** (T139); the **blocked step**
instead of improvisation (T105); and the **draft DDL** kept beside the prompt (T131).
Distilled from case zero - the modernization of a legacy business application - where
unattended fronts coded a batch while the owner was away: one day of fixes committed on top
of findings that no step held (nine commits that no milestone counted) is what these rules
exist to prevent.

## 1. The execution card (T111) - before the first yes

**Before any product code on a governed step.** Not needed for a read-only question, or
for a step whose only proof is a `document` (that step still has to be in the tree).

### 1.1 Place the work

0. A session opened from the **execution queue** runs the queue's `--start` before reading
   anything else, and goes on only on `IN EXECUTION`
   ([`runtime/portfolio`](../../../runtime/portfolio/README.md#the-execution-queue)): the
   lock is what keeps a second session off the project.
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
   is always the lowest risk. The test of a change is its own test plus the tests **related
   to the files it touches**; **the whole suite is ONE change of the order, the last**
   (section 1.9).
7. **Locks**: what the card never does (send to an outside system, publish, touch a
   customer's data, convert an encoding...), the project's own staging locks.
8. **Done criterion**: the required proof of each task, what closes the step and what is
   left to the owner (a walk-through, an external acceptance, a customer check).
9. **Result** (filled while executing): per change, what came out, the test, the commit,
   the findings.

### 1.6 The independent reader (T138) - before the yes

Whoever wrote the card reads in it what they meant, not what is written. Before the first
yes and before any code, the card is read by someone who did not see the conversation: an
agent with a **clean context** (a new agent, never a copy of this session), **read-only**,
that receives the path of the card and the request below - none of the session's reasoning,
no summary. It checks the card against the tree, the decisions and the code.

The request (copy it as it is; change only the paths):

> Read the card `<path>` as someone who will execute it without being able to ask its author
> anything. You only read: edit no file and run nothing that writes. Open what the card
> cites - the step in the project's tree `<tree file>`, the decisions and the rules, and the
> code in `<code folder>` - and answer the six items. Every finding carries its source (file
> and line, or the card's section); without a source it is not a finding.
> 1. **Coverage**: does every task of the step in the tree, with its required proof, have a
>    numbered change in "Order of changes" and a line in "Done criterion"? Does any numbered
>    change answer no task and no cited decision (a leftover)?
> 2. **Decisions**: does every decision and every rule id the card cites exist where the
>    card says, and say what the card claims? Does the card do anything no cited decision
>    covers (it decides by itself)? Does it contradict the tree, the stage's process or a
>    decision?
> 3. **Real prerequisites**: does what each change needs in order to start and to run its
>    test (a file, a function, a table, a route, data, a tool) exist today where the card
>    says, or is it made by an earlier change of the same order? Are the step's dependencies
>    the ones of the tree?
> 4. **Collisions**: do two changes with no order between them touch the same file, setting
>    or table? Is any file of "Where to change" modified in the working copy, or part of
>    another open step?
> 5. **A test someone else can run**: does the test of each change name the command, the
>    data and the expected result, so that someone who did not write the card can run it and
>    know whether it passed?
> 6. **Gaps**: a reference that does not open, a blank field, an assumption not marked as
>    one.
>
> Return a list. For each finding: the source, what is wrong and its class - **fix**
> (mechanical: a path, a line, a reference), **suggest** (with the reason) or **ask** (an
> owner's decision is missing). For an item with no finding, write "nothing found" and what
> you checked.

What the session does with the answer - the reader does not decide, and **every finding is
checked at its source before it counts**:

- **fix** -> correct the card at once.
- **A coverage gap, a missing prerequisite or a contradiction** -> resolved **before** the
  yes; when the way out needs a decision, it is a blocker (section 2) and the card does not
  go on.
- **suggest**, and any change of scope -> the owner decides. A refused suggestion is noted
  with its reason and does not come back without new evidence.
- Note in the card's **State** the line "Independent reading (date)": what changed, what was
  confirmed, what was refused.
- The card changed its order, its scope or its "Where to change" after the reading -> read
  it again.
- A case that keeps an event log records the reading once that State line is written: one
  `card.read` line - the findings per item and per class, how many held, the minutes - read
  from the line, counts only
  ([the four lines a session records](../../evaluate-harness/references/event-log.md#the-four-lines-a-session-records)).

One reading does not find everything: in the source case two readers of the same card found
different defects, and a reading cost about ten minutes and some 200 thousand tokens - the
price of a contradiction caught before the code. The idea of validating a ticket with a
fresh-context reader before implementation comes from
[BMAD-METHOD](https://github.com/bmad-code-org/BMAD-METHOD) (MIT; its product-owner
agent's validation checks); the six items and the handling above are the kit's own words,
fitted to the card ([notices](../../../THIRD-PARTY-NOTICES.md)).

### 1.7 The yes

- A step **in the sprint's batch** with the owner's yes may start, **after the independent
  reading with no open finding**: follow the batch order, lowest risk first.
- A step **outside the batch**, or a front under structural correction (it lost the batch
  for improvising): ask the owner for the card's yes, one question per message, saying what
  the card will do, what it will not, and what the independent reading changed and
  confirmed.
- A case that keeps an event log records the yes: one `go.given` line with `mode=card`, and
  `in_batch=true` when the yes was the batch's
  ([the four lines a session records](../../evaluate-harness/references/event-log.md#the-four-lines-a-session-records)).

### 1.8 Execute with the card

- Record the step's `started` line in the tree today: it is the velocity clock.
- One change of the order at a time: change, test, prove, commit (where a release word is
  required, the commit is prepared), note it in **Result**.
- Never mark a task done without its recorded proof. What needs a human eye goes to the
  owner, listed in the closing note.
- A session opened from a queue runs the queue's `--check` after every finding it records,
  and stops on anything but `STABLE`.

### 1.9 Related tests per change, the whole suite once per step (T139)

Running the whole suite after every change of the order buys little and costs the session's
time: in the source case a run took from two to twenty minutes and ran two to four times
per step (a baseline first, then after each change, then after the gates' corrections).

1. **Per change**: its own test and the tests related to the files it touched - the test
   runner's own "related tests" or "changed since" mode, or the test folder of the unit.
2. **What that mode cannot see** - a change in SQL, a migration, an operations script, a
   dependency manifest, vendored code: anything a test reads as a file instead of importing
   - asks for the project's [fences](../../fences/SKILL.md) by name. A related-tests run
   that found zero tests for such a file proved nothing.
3. **The whole suite runs once per step, at the end** - after the delivery gates and their
   corrections - on the step's last commit, and again only if code changes after it. **Only
   that run is the `suite` proof**, recorded with the commit, the count and the time
   ([work tree](../../portfolio-governance/references/work-tree.md), proof types); it is
   the suite gate of [`test-gate`](../../test-gate/SKILL.md).
4. **The baseline is not repeated** when the last recorded suite result is of the same
   starting commit.
5. The runner's own serial or isolation switches, and the tests that need a live database,
   stay as the project has them: this rule changes how often, never how.

Where the unit has no suite, the build and the logged walk stand in, as before. Measured in
the source case before the rule was adopted: one test file ran in 13 seconds against 141 for
the suite; depending on the file touched, the related mode selected from one test to about
seven in ten of a project's tests, and found **zero** tests for a migration and for an
operations file that a test reads as text; in two of four projects "related plus fences" was
almost the whole suite - the gain is the suite run once, not the partial run.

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
