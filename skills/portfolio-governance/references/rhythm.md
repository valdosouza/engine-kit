# The rhythm: sprint, stock, queue and panel

**Scope**: method

Companion of the [`portfolio-governance`](../SKILL.md) skill, sections 3, 4, 6 and 9.

## 1. Two currencies

| Currency | Who spends it | On what | Limit |
|---|---|---|---|
| **The owner's hours** | the owner | decisions only: blockers, round questions, the yes to the batch, release words, human proofs | a fixed daily budget the owner states (the case: three hours a day, every day; weekends are a bonus, never planned) |
| **Tokens** | the fronts, unattended | coding the batch | the weekly plan, split into a **slice** per milestone |

Every "does it fit" is answered in both. A red milestone's slice moves to the owner's hours,
not to tokens.

## 2. Stock, consumption, coverage

Per active milestone (one with a deadline and an open step):

- **Stock** = sum of the estimates (range midpoint) of its **ready** steps. Report beside it
  the days **to decide**.
- **Capacity** = estimated days of steps the whole portfolio finishes per sprint, measured
  (the case started from its first measured week and lets a flag override it). The
  checker's default is 15, that first case's week; `--capacity` sets the case's own.
- **Velocity** = the portfolio's real days / estimated days over finished steps (1 until
  measured).
- **Consumption** = slice x capacity / velocity, in estimated days per sprint.
- **Coverage** = stock / consumption, in sprints.
- **Decision production** = days of steps unlocked per owner hour: what the owner's hours
  must produce to keep coverage up.

| Coverage | Light | What governance does |
|---|---|---|
| 2 sprints or more | green | the machine codes; the owner's hours go to blockers, release words and proofs |
| 1 to 2 | amber | machine and decision round in parallel; the queue puts first the questions that unlock most days per minute |
| below 1 | red | no new front on that milestone; a decision round before any tokens are spent there; the other milestones go on |

Without a slice today there is no coverage and no light, and the output says so.

## 3. The sprint file

One file for the current sprint; closed sprints move to a folder. Sections:

1. **Budget** in both currencies, and the slices.
2. **Stock and lights** per milestone (from the checker).
3. **Does it fit**: per milestone, days left against the deadline and the slice.
4. **Batch**: per front, the ready steps in order, lowest risk first, and the steps held
   back for trust (section 4 of the skill).
5. **Decision round**: the questions in order of days unlocked.
6. **Close** (written at the next turn): batch planned vs done, blockers opened and
   answered, decisions produced, what stopped and why.

The turn also records the measure it started from (a small JSON beside the panel), so the
next close compares against it.

The panel reads only the header fields `**Sprint**`, `**Start**` and `**Turn**` and the Batch
section's table (`| Milestone | Project | Step | Estimate | Note |`); without a Turn it takes
the date the plan renews, and without a Start the turn measure's date or the turn minus seven
days. At the close it shows each batch row's state today, how many steps ready at the turn are
done, and per milestone the change in done, ready and to-decide steps; decision production is
the days that left "to decide" since the turn over the owner's hours of the sprint.

## 4. The day queue

Generated, never typed; at most five minutes of reading:

1. **Blockers** the owner resolves: the step held, the days unlocked, who resolves, the
   options and the recommendation.
2. **Release words** pending (commits, pushes, publications the owner runs).
3. **Human proofs** (walk-throughs, external or customer checks).
4. **Round questions**, ordered by days unlocked per minute.
5. Below: alerts (lights, silent projects, late steps) and sessions
   outside the rules (two projects in one session, two sessions on one subject).

A blocker is an open impediment: it is the owner's when its "Resolves" names the owner (the
generator's `--owner` words), otherwise it waits on a third party and is listed below the
owner's. The days a blocker or a question unlocks are the estimates of the open steps it
holds plus every open step waiting on them, in cascade. Human proofs list the ready steps
whose only missing proofs need a human eye and the done steps with a pending proof. A
question recorded with the same id in two projects is one entry, and at equal days the
earlier deadline comes first. A red milestone opens the round questions with "decision
round - milestone X" (the stock trigger).

## 5. The panel and the decision view

- The panel is generated from the trees and the milestones file and republished at the same
  private address after each generation. Inputs the session refreshes before generating:
  the plan's usage and the list of open sessions per project folder.
- A session is attached to the project whose folder it runs in (the deepest project folder
  that contains it; a session may also list its projects); one attached to two projects, two
  on one project, two on one subject, and one listing a project outside that project's folder
  are sessions outside the rules.
- Each milestone's "does it fit" in tokens sets the slice's capacity from today to the
  deadline against the open days it pays for, a step in two milestones being paid by the one
  with the earlier deadline; in hours, the owner's minutes per decision against the owner's
  hours until the deadline.
- The **decision view** per project lists: subjects with a decision to take (to answer),
  decided and waiting for code (to code), code waiting for test, proof only; done is
  hidden. The owner validates through it, not item by item.
- An executive summary may sit at the door, stamped with its date and a line saying to
  confirm in the decision log when it is old.

## 6. The fronts' notes file

Append-only, one line per front turn: date / session id / project and subject / what is
done / what is pending (blockers, release words, work) / where to resume. Governance reads
it to know where to look, then checks the files. The last note per project feeds the
silent-project alert (7 days on an active milestone, 30 off it). The checker reads lines
starting `YYYY-MM-DD / <session> / <project> ...` and credits each to every project whose
file name appears in the third field; a project with no note falls back to its tree's
**Updated** date, and the output says so.

## 7. Opening a governance session

First message of a new session in the governance folder, at the sprint turn or for the day
queue:

> You are the portfolio governance session. Read the root rules, the protocol, the state
> file and the sprint file; run the panel generator; follow the protocol's cycle (sprint
> turn or day queue).

It closes by updating the short state file and preparing the commit. It never opens its
own successor: the next one opens at the next turn or the next day, from the state file.
