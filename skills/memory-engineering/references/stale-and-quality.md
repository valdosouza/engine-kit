# Stale check and knowledge-quality scorecard

**Scope**: method

Companion of the [`memory-engineering`](../SKILL.md) skill. Two read-only measures of the
knowledge base from case two (a multi-developer product team): the two-level stale check of
documents that cite code (T158) and the knowledge-quality scorecard (T159). Both are
`candidate` ([labels](../../../docs/MATURITY.md)): they pay off on a base with hundreds of
documents; a small base can read its documents by hand.

## 1. Two-level stale check (T158)

**The rule.** A document that describes code (a pipeline, a mechanism) records the
revision it was read at (`read_at: r<NNN>` in its front matter, or a commit hash), and
cites code in one parseable shape (`` `Unit.ext` 120-140 ``). A tool then checks it at two
levels:

| Level | Check | Verdict |
|---|---|---|
| 1, by file | a cited file changed in version control after `read_at` | `stale-candidate`, with the first later revision, its author and date |
| 2, by lines | only for those files: a cited line range intersects the diff of the later revisions | `stale` |

- Level 1 is one history query per file - cheap. Level 2 runs only where level 1 fired.
- A cited file name becomes a path through an index of the code tree's file names; an
  **ambiguous name is reported, never guessed**.
- A document is checked against the tree of its own project; a client overlay's document
  first against the overlay, then against the base for a file the overlay does not have.
- **The tool only reports.** It never edits a document or a status; the area's owner
  decides the fix. The verdict is shown where the reader is (a badge on the document's
  page); the close script warns, never fails.
- A document that cannot be checked (no citations, no revision) is listed in a section
  "not checkable" with its reason. New documents must carry both; old ones are not
  retrofitted.

**Why.** A document that describes code looks authoritative long after the code moved.
In the source case about half the pipeline documents named their revision only in prose
and many cited no code at all; neither could be checked until the shape was fixed. Level 1
alone flags too much - a file changes for many reasons - so level 2 keeps the signal to
the lines the document relies on.

**Where it meets the kit.** Link and provenance hygiene (T93) asks every derived document
to carry its source revision; this check reads it. The graph freshness stamp (T07) does the
same for the code graph.

## 2. Knowledge-quality scorecard (T159)

**The rule.** The quality of the base is measured, on five points, by a **re-runnable,
read-only tool**, so every score can be checked and every improvement shown:

| Point | What is counted |
|---|---|
| One fact per file | cards and rules that hold more than one rule |
| The first line says when to use it | descriptions and first lines that say what a piece is for and when; skill descriptions under a fixed size |
| Index files point to the pieces | areas whose index misses pieces, and pieces no index lists |
| Old facts are marked | superseded facts without their mark or pointer |
| The reason is written | cards without the failure the rule prevents (a card's problem section counts as its reason) |

- **New and touched files comply; there is no backfill.** The tool counts the old ones so
  the trend is visible.
- The score is raised by a phase plan, worst point first; the tool runs first, so every
  phase has a before and an after.
- A reason added to a root rule is copied from its decision, never invented.

**Why.** "The base is good" was an opinion until something counted it. In the source case
the first run found skill descriptions over the budget every session pays for (T62)
and cards without a stated reason; both became measurable phases.
