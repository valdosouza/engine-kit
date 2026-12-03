# Workflow state, promoted knowledge and the session closure

**Scope**: method

Companion of the [`close-and-retain`](../SKILL.md) skill. Three rules from case two (a
multi-developer product team): one workflow state per change with a close that blocks
(T150, `candidate`), knowledge promoted out of the change folder (T160, `operating`), and
the closure of every session (T161, `candidate`) ([labels](../../../docs/MATURITY.md)).
T150 and T161 fit a team with many changes and many sessions in flight; a solo case with
one change at a time can skip them.

## 1. One workflow state per change, a close that blocks (T150)

**The rule.** Each change folder holds **one state file** (for example `WORKFLOW_STATE.md`)
listing every step and gate of the case's change workflow with its result.

- **Written by tools, not by memory.** Every agent and script of the workflow updates its
  own row when its step ends; one tool owns the file's shape. The state survives a change
  of session or of developer.
- **A status line in every reply** of the workflow's agents: where the change is, what is
  next. The developer never has to ask.
- **A waiver is a line, never silence.** A step that is skipped gets one line
  `skip: <reason>`, written by the developer only - never by an agent.
- **The close blocks.** The closer stops when a row has no result and no skip line, and
  names the row. The way out is the step's result or the developer's skip line.

**Why.** In the source case the change workflow grew gates a developer could not keep in
mind, and work moved between sessions and developers. A row per gate tells the developer
where the change is, survives the move, and turns "I think we ran it" into a file the close
reads.

**Where it meets the kit.** The closer (T45) reads the file before it writes anything
([the sequence](../SKILL.md#the-sequence), step 1); the delivery gates
([`delivery-gates`](../../delivery-gates/SKILL.md)) and the test gate write their rows. A
case that keeps an evidence-driven work tree (T116) may generate the file from it.

## 2. Promote knowledge out of the change folder (T160)

**The rule.** When a change was built on knowledge that sits only in its own folder - a
spec, a mechanics note, a flow drawn while working - the change folder is a **working
folder**, not the home of that knowledge. What holds for the next change moves to the
area's own place (its `PIPELINES/`, its rules, a card), **written from the change document
and re-read against the committed code**; the change document gets a line pointing to it.

- A rule that asks "has the area a mapped pipeline?" is read literally - a pipeline file in
  the area's folder - and is not widened to count change folders.
- The promotion is part of the retention chain ([the sequence](../SKILL.md#the-sequence),
  step 5), in the same task.

**Why.** In the source case an area had no pipeline folder although an extension of it had
been built and committed: its flow lived in the change folder, where the next change in
that area would not look.

## 3. The session closure lifecycle (T161)

**The rule.** Every AI session **ends with a closure**, so the open sessions are only work
in progress. The closure runs in the session being closed - it needs that session's
context and tools - in four steps, each one ability:

1. **Park the session's own files**: everything the session created or edited and did not
   commit goes into a named change set (a changelist, a branch, a stash with a name),
   with a commit message draft. Files another session owns are named, never moved (T140).
2. **Keep or discard the knowledge**: the retention chain ([`retain-knowledge`](../../retain-knowledge/SKILL.md))
   decides what the session learned that stays.
3. **Prepare the commit of the session's own base files**: only files this session wrote in
   the knowledge base, never product code, never a generated file that also carries
   another session's work. In the kit the commit is prepare-only
   ([prepare-only](../../change-gate/references/prepare-only.md)); a case that decided to
   let its closing agent commit its own base files records that decision and keeps the
   same limits.
4. **Archive or hand off**: the session is archived, or a new session starts from a short
   hand-off note and the old one is archived. Reversible; a pinned session is closed only
   by hand.

A **sweep** closes many old sessions in batches from a session opened for it, one row per
session, each confirmed by the developer.

**Why.** A session left open holds files nobody parked and lessons nobody kept; when every
finished session is closed, the list of open sessions is the list of work in progress, and
nothing else.

**Where it meets the kit.** Save and resume (T30) is the hand-off half of step 4; one owner
session per file (T140) decides what step 1 may touch.
