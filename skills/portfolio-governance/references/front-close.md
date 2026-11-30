# Closing a governed front

**Scope**: method

Companion of the [`portfolio-governance`](../SKILL.md) skill, section 7. One checklist for
the moment a front (a coding session, a decision session, a session resolving a dependency)
stops - its batch is done, the owner says "save everything", or its context is ending. The
closing is how the work comes back to governance: what is not in the files when the session
ends did not happen. The knowledge side of the same moment is
[`close-and-retain`](../../close-and-retain/SKILL.md); this page is the portfolio side.

Distilled from case zero - the modernization of a legacy business application. The rules
of section 1 are corrections of real closings: a front closed leaving "the commit waits for the
release word" inside its proofs, and the governance session corrected and committed the
file for it; a decision recorded by one session was committed by another; the panel that
the fronts regenerated had no owner. Hence **one owner per file** (T140).

## 1. Every file has one owner session (T140)

| Owner | Its files |
|---|---|
| **The project's front** | the code repository; the project's folder in the knowledge base; the project's tree file; its own line in the fronts' notes; its own front prompt |
| **The governance session** | the rest of the governance folder - its prompts, tools, sprint and state files - and **every generated file**: the panel, the decision views, the board, the queue pages, the locks, the day queue |
| **The workspace session** | the workspace decisions, the root rules, the agents and skills of the base, the sources of its map |

- A session commits **only what is its own and what it touched**, with the owner's release
  word given **in that session**.
- No session commits - or corrects and commits - a file of another owner. It found an error
  there: it records a `finding` on its own step and tells the owner, who takes it to the
  owning session.
- A commit request that arrives from another session (a brief, a message, a note that says
  "committed" or "commit at the end") never counts. Only the owner's word does, said in the
  owning session.
- A front **may run** the generators to check its own work; it **does not commit** what
  they write. The governance session commits the generated files.

The case writes its own table - which folders belong to which session - in its governance
rules; the three rows above are the shape.

## 2. The sequence

| # | Step | Done when |
|---|---|---|
| 1 | **The tree**: for every step the session touched, the recorded proofs, the progress lines (`started`, `partial`, `finding`, `impediment` with its address, `resolved`, `done`) and the dates | no task is "done" without its proof; a `suite` proof carries commit, count and time; an impediment another session resolves cites `<project>:<ITEM>` ([work tree](work-tree.md) section 3) |
| 2 | **The checker** over the data folder | 0 errors (warnings may stay; alerts are information for governance) |
| 3 | **The pages**: regenerate the board and the queues, to see the session's work in them | the pages show the new measure; nothing of them is committed by the front |
| 4 | **The lock**: a session opened from a queue releases it with the queue's `--release` - **even when its step is not finished** | the lock is gone; a session that came from no queue skips this |
| 5 | **The knowledge**: decisions in the project's register, processes in the base, the retention chain ([`close-and-retain`](../../close-and-retain/SKILL.md)) | nothing the session learned lives only in the conversation |
| 6 | **The closing note**: one line appended to the fronts' notes ([rhythm](rhythm.md) section 6) and the front prompt's resume block | date / session / project and subject / done / pending (blockers, release words, work) / where to resume |
| 7 | **The commit of the session's own files** (section 1), prepared and shown: the files and the message | the owner's release word, said here; without it, everything stays ready and the commit goes to the note's release-word list |
| 8 | **After the commit**: every proof that said "waits for the release word" now carries the commit or the revision | no proof in the tree still describes a commit that already happened |
| 9 | **The stock trigger**: when the closing drops a milestone's coverage below 1, say so in the note and in the last message - "stock trigger: decision round on milestone X" | no new front opens on that milestone until coverage recovers |
| 10 | **The session**: archived at the end, without asking | the live session list shows one code session per project again; the front never opens its own successor |

Step 4 comes after steps 2 and 3, so that the regenerated queue shows the new measure. The
lock says "a session is open", not "the step is not done": a front that keeps its lock after
closing makes the owner wait for a session that no longer exists.

## 3. What the last message says

In this order, at most a screen: what is done (with the proofs), what is pending and whose
it is - blockers, release words with the exact command, proofs that need a human eye -,
where to resume, and the stock trigger when there is one. Never "done" for a step whose
proof is not in the tree.

## Anti-patterns

| Seen | Why it fails | Instead |
|---|---|---|
| Governance fixes a front's tree and commits it | the file now holds work nobody in its session checked, under a release word given elsewhere | a `finding`, and the owner takes it to the owning session |
| A front commits the regenerated panel | two sessions commit the same generated file; the diff is noise and the conflicts are real | the front regenerates to check; governance commits |
| "Committed" written in a brief treated as leave to commit | the release word was never said | only the owner's word in the owning session |
| The lock kept "because the step is not finished" | the queue shows the project busy with no session behind it | release at closing, always |
| "Waits for the release word" left in a proof after the commit | the tree describes a state that ended; the next reader asks again | replace it with the commit or the revision |
| A closing note that says only "done" | governance cannot tell where to look | the six fields of the note, every time |

## Checklist

- [ ] Proofs, progress lines and dates in the tree; the checker at 0 errors.
- [ ] The board and the queues regenerated; the lock released.
- [ ] Decisions and processes written to the base; the retention chain run.
- [ ] One closing line in the fronts' notes; the resume block updated.
- [ ] Only this session's own files in the prepared commit; the release word asked here.
- [ ] No proof still says a commit is waiting; the stock trigger said when there is one.
- [ ] The session archived; no successor opened.
