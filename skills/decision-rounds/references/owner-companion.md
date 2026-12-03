# Owner companion - the open items of an area, one question at a time

**Scope**: method

Companion of the [`decision-rounds`](../SKILL.md) skill. Technique T162, `candidate`
([labels](../../../docs/MATURITY.md)): it ran in one case - case two, a multi-developer
product team that handed processes to owners who were not developers - and fits a case
where several people own processes and answer in the base themselves.

## The rule

Each area of the knowledge base keeps its **open items in one block** at the top of its
index ("Before you work here"), in a **fixed order**: blockers first, then decisions the
owner must take, then facts only the owner can give, then hypotheses and gaps that evidence
may close (T153). A companion - an agent or a session following this page - takes the
area's owner through that block:

1. **The owner names the area**; the companion reads the block and says, in one line, how
   many items wait and which kinds.
2. **One question per message**, in the block's order, each with its evidence, closed
   options and one recommendation ([the question format](../SKILL.md)). A question is
   never a go-ahead for anything else.
3. **Only the named owner's answer is recorded.** The item names its resolution owner; the
   speaker says who they are, and the companion compares. The version-control author of the
   commit is the later proof. An answer from someone else is a note, not a resolution.
4. **The answer is recorded in place, in the owner's words**, in the item's own entry, with
   the date - and a decision gets its `KEY#N` in the register (T22). The companion applies
   and reports only the **mechanical effect** (a status, a pointer, the next item); it
   never decides for the owner and never re-decides a recorded decision.
5. **Short readings only.** On the owner's explicit request the companion may read code,
   read-only, from the sources the project registers; the result is evidence, never a
   decision. A reading that needs a plan or another repository is handed to evidence
   closing ([T153](../../assess-legacy-repo/references/evidence-and-sources.md#1-close-open-items-by-evidence-t153)).
6. **Friction is logged.** Every point where the process got in the owner's way goes to a
   separate friction log - the item, the obstacle, how it was resolved - describing the
   process, never the person. The owner is told at the start that the log exists.

It never commits and never changes an application repository.

## Why

In the source case processes were handed to their owners verbally, to be learned on the
way, and the rules on how open items are shown existed only on paper - nothing executed
them. A fixed block, one question at a time and the answer written in place let an owner
work in the base without a developer beside them.

## Where it meets the kit

The rounds (T21) are the format of each question; the generated panel and the day queue
(T122, T123) show which areas wait; governance never decides (T121) is the same limit seen
from the portfolio side.
