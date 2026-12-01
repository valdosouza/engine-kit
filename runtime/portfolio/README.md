# Portfolio tools - the work-tree checker, the panel, the board and the queues

**Scope**: method

The script half of [`portfolio-governance`](../../skills/portfolio-governance/SKILL.md)
(T117): it reads a portfolio's data folder - one file per project and the milestones file,
in the [work-tree format](../../skills/portfolio-governance/references/work-tree.md) - refuses
a file that departs from the format, and **derives** every state and number the format
forbids typing: the rung of every step, to decide, impeded, stopped, waiting, ready, dates,
velocity, days left, and per milestone the critical path, the stock, the coverage and the
traffic light of [rhythm.md](../../skills/portfolio-governance/references/rhythm.md). Python
3.8+, standard library only, one file; runs under `python -I`. It only reads: it writes no
file and runs no command.

On top of it, [`panel.py`](panel.py) (T122, T123) turns the same measure into the day queue,
the panel page and the decision view per project - see [The panel](#the-panel) below.
[`board.py`](board.py) (T133) and the three queues - [`exec_queue.py`](exec_queue.py) (T134),
[`decision_queue.py`](decision_queue.py) (T135) and
[`dependency_queue.py`](dependency_queue.py) (T136) - turn it into pages whose buttons copy the
prompt that opens a session, with a lock that keeps two sessions off the same work - see
[The board and the three queues](#the-board-and-the-three-queues).

## Files

| File | Job | Inputs | Example | Technique |
|---|---|---|---|---|
| [`check_tree.py`](check_tree.py) | Checks the format and derives the counts; a readable report or, with `--json`, everything as JSON on stdout | `<data-dir>`, `--json`, `--today`, `--capacity`, `--notes`, `--session-words`, `--events` | `python runtime/portfolio/check_tree.py <governance>/data --notes <governance>/notes.md` | T117, T137 |
| [`example/data/`](example/data/milestones.md) | A fictional portfolio: `acme-api`, `acme-web`, `orders-sync` and their milestones, plus a registered-only `_registered.md` | - | see below | - |
| [`panel.py`](panel.py) | Runs the checker in-process and writes the day queue, the panel page, the decision views and, when asked, the sprint turn's measure | `<data-dir>`, `--out`, `--today`, `--notes`, `--usage`, `--sessions`, `--sprint`, `--sprint-start`, `--write-sprint-start`, `--capacity`, `--owner-hours`, `--minutes-per-decision`, `--owner` | see [The panel](#the-panel) | T122, T123 |
| [`decision_view.py`](decision_view.py) | The decision view per project and its index (imported by `panel.py`; no CLI) | the checker's measure | - | T123 |
| [`board.py`](board.py) | The project board: product -> project -> subject -> open step, three bars per level, the prompt to answer the decisions | `<data-dir>`, `--out`, and the [shared options](#the-shared-options) | see [The board](#the-board) | T133 |
| [`exec_queue.py`](exec_queue.py) | The execution queue: the ready steps in one order, one free per project; `--start`, `--check`, `--release` | the same, plus the three actions | see [The execution queue](#the-execution-queue) | T134 |
| [`decision_queue.py`](decision_queue.py) | The decision queue: the free decisions per project, aligned; `--start`, `--check`, `--release` | the same | see [The decision queue](#the-decision-queue) | T135 |
| [`dependency_queue.py`](dependency_queue.py) | The dependency queue: the open impediments as a chain, one type each, in tabs; `--start`, `--check`, `--release` | the same | see [The dependency queue](#the-dependency-queue) | T136 |
| [`tree_events.py`](tree_events.py) | What changed between two measures of the trees, as lines of the case's event log: a rung climbed, a step done, an impediment opened or resolved, a finding, a change request (no CLI: `check_tree.py --events` and the tools below call it) | - | see [The event log](#the-event-log) | T146 |
| [`queue_common.py`](queue_common.py) | What the four share: the portfolio loaded once, the one order, the stamp, the locks, the page (no CLI) | - | - | T133-T136 |
| [`example/data/_dependency-tabs.md`](example/data/_dependency-tabs.md) | The tabs rule of the fictional portfolio's dependency queue | - | - | T136 |
| [`example/notes.md`](example/notes.md) | The fronts' notes of the same portfolio, for the silent-project alert | - | - | - |
| [`example/usage.json`](example/usage.json), [`sessions.json`](example/sessions.json), [`sprint.md`](example/sprint.md), [`sprint-start.json`](example/sprint-start.json) | The panel's other inputs for the same portfolio: the plan's usage, the open sessions, the current sprint file and the turn's measure | - | - | - |
| [`tests/`](tests/test_check_tree.py) | 79 unittest tests of the checker ([`test_check_tree.py`](tests/test_check_tree.py)): every ladder rule, decision propagation, dependencies, impeded and stopped, velocity, critical path, stock and light, silent project, every format error, the example; 26 of the panel ([`test_panel.py`](tests/test_panel.py)): the day-queue order and contents, the decision view, the sprint turn's measure, the HTML, the example; 43 of the board and the queues ([`test_queues.py`](tests/test_queues.py)): the order, one free step per project, the stamp, the locks with start, check and release, the three groups of the decision queue, the chain, the types and the tabs of the dependency queue, the impediment without an address, the panel's doors, the event log of the three queues, the example; 9 of the comparison of two measures ([`test_tree_events.py`](tests/test_tree_events.py)): the first measure, a rung and a step done, an impediment opened and resolved, a change request, a corrected text and an adopted project, the lock, `--json` | - | `python -m unittest discover -s runtime/portfolio/tests -p "test_*.py"` | - |

## What it reads

- **`<data-dir>/<project>.md`**, one per project, from the
  [`PORTFOLIO_PROJECT`](../../skills/portfolio-governance/templates/PORTFOLIO_PROJECT.template.md)
  template. The project's name is the file name. Files whose name starts with `_` are skipped
  (registered-only projects, maps); so is `milestones.md`.
- **`<data-dir>/milestones.md`**, from the
  [`MILESTONES`](../../skills/portfolio-governance/templates/MILESTONES.template.md) template.
  Missing = a warning; the projects are still counted.
- **The fronts' notes file** (`--notes`, [rhythm.md](../../skills/portfolio-governance/references/rhythm.md)
  section 6): lines `YYYY-MM-DD / <session> / <project and subject> / ...`; a line counts for
  every project whose file name appears in its third field (case ignored, spaces read as
  hyphens). Without it, each project's tree **Updated** date stands in, and the output says so.

## The CLI

```text
python runtime/portfolio/check_tree.py <data-dir> [--json] [--today YYYY-MM-DD] [--capacity N] [--notes FILE]
       [--session-words WORDS]
```

| Option | Default | Meaning |
|---|---|---|
| `<data-dir>` | required | the folder with the project files and `milestones.md` |
| `--json` | off | print everything as JSON instead of the readable report (the panel's input) |
| `--today` | the system date | the date every count uses; tests and replays pin it |
| `--capacity` | `15` | estimated days of steps the whole portfolio finishes per sprint; pass the case's own measure |
| `--notes` | none | the fronts' notes file |
| `--session-words` | `session,sessions` | comma-separated words that say "another session resolves it" in an impediment's "Resolves" (a case writing in another language passes its own); such an impediment must cite the item that resolves it (T137) |

Exit codes: `0` no format error (alerts and warnings do not change it); `1` at least one
format error in a project file, the milestones file, or a circular dependency; `2` usage (a
bad date, a missing folder, a capacity not above 0).

The example, pinned to its date:

```text
python runtime/portfolio/check_tree.py runtime/portfolio/example/data --today 2026-03-20 --notes runtime/portfolio/example/notes.md
```

It ends with `0 error(s) / 3 alert(s) / 2 warning(s)`: two late steps, one silent project,
a pending owner walk-through and a pending publication; milestone M1 is amber.

## The output contract

Per project, and inside it per subject and stage:

1. **Completion**: steps done / total steps, the steps per rung (six columns), **to decide**
   (steps and their tasks without proof) and **stopped** (impeded beside it); the state
   (`done`, `in progress`, `to start`).
2. **Cross-project dependencies**: each step waiting on another project's item, with the
   item's rung and whether it is met, to decide, impeded or late.
3. **Decisions missing**: per open step, the open questions (gate `decision` or
   `structural`) holding it, the `decision recorded` tasks at `-`, and the pending steps
   around it.
4. **Blockers**: open impediments (since, what, who resolves) and steps waiting on an unmet
   dependency, each with its chain step -> stage -> subject -> project -> milestones.
5. **Where to resume**: the stages in progress with their steps' rungs, the steps ready to
   start (and the action their rung implies), the late steps.
6. **Days left** (min-max, how many stopped), the project's velocity and the sequential
   forecast.
7. **Milestones** the open steps touch, open steps outside every milestone (sustaining) or
   only in an "after" window, and the last note with its limit.

Per milestone (`M<n>` first, then the `D<n>` "after" windows): the summary line, the stock
(ready steps and days, steps and days to decide), the slice of today, the consumption, the
coverage and the light, days left per project, the critical path (marking dependencies
outside the milestone) and whether it fits the deadline.

`--json` carries all of it and more: every item with its fields, every step's tasks, rung,
proof rung, `pending_proofs`, `pending_publication`, dependencies (met or not, inherited
from where), questions, impediments, dates; the projects' progress, questions, future and
change-request rows; the milestones' slices and numbers; and the three message lists.

A project with a format error prints only its error band in the readable report; the JSON
still carries its counts, and other projects' dependencies on it still resolve.

## Errors, alerts and warnings

The lists of [work-tree.md](../../skills/portfolio-governance/references/work-tree.md)
section 6, as the code implements them:

- **Error** (exit 1): duplicate or orphan id; unknown, off-format or circular dependency; a
  step without tasks or with only `published` tasks; an open step without estimate; a stage
  without Process; an unknown proof, progress or gate type; a progress line on an unknown
  item; and any departure from the fixed shape (first line, sections, fields, column counts,
  dates, estimates, task ids, milestone headings and fields, slices, "after" windows).
- **Alert**: a late step; code before the process (counted from the earliest `photo` line
  of the portfolio; always, when there is none); a milestone that may not or does not fit;
  a red light; a silent project (7 days on an active milestone, 30 off it); an **impediment
  without an address** - its "Resolves" carries a session word and cites no item
  (`<project>:<ITEM>`) that exists in a tree; `--json` marks it `no_address` in `impeded_by`
  (T137). An alert, not an error, so that trees written before the rule still count.
- **Warning**: a photo rung that disagrees or cannot be read; code without a clock; a done
  step without `done` though it had a clock; `done` on a step the count sees open; a
  `commit` task at `-` in a step with a test proof; a question holding a done step; a
  pending proof; a pending publication; a progress line on a stage or subject; a Charter
  field missing; a reference to a project without a file; no notes file or no milestones file.

## How the skill uses it

The governance session runs it at every sprint turn and day queue and generates the panel
from `--json`; a front runs it before closing and fixes every error in the file it edited
([`portfolio-governance`](../../skills/portfolio-governance/SKILL.md), sections 2 and 9).
Nothing it prints is ever copied back into the data files.

## Left in the case it came from

The source checker also located each open question in that case's single decision-queue
file and read a case-specific map of build and run precedence between projects; both were
tied to that case's files and are not part of the format, so they stayed there. The
capacity default (15) is the first case's measured week, kept as a starting point.

## The panel

```text
python runtime/portfolio/panel.py <data-dir> --out <governance-dir> [--today YYYY-MM-DD] [--notes FILE]
       [--usage FILE] [--sessions FILE] [--sprint FILE] [--sprint-start FILE] [--write-sprint-start FILE]
       [--capacity N] [--owner-hours N] [--minutes-per-decision N] [--owner WORDS]
```

It runs the checker in-process (imported from this folder, so it works under `python -I`)
and generates, from the trees and the inputs below, without anybody typing a number. The page
has **three levels**: at the door, what waits for the owner (each number opens its section),
one line per milestone and one card per project; to go deeper, each milestone line opens its
whole card, and each section of the day queue, the projects table, the sprint and the measure
opens in place; a project opens on the board. With `--pages` the same run also writes the board
and the three queues and puts their four doors at the top; `--back-link` adds a link back to
the entry page of the base (its map), so the base has one entrance. The outputs:

| Output (under `--out`) | What it is |
|---|---|
| `DAY-QUEUE.md` | the day queue, at most five minutes of reading, in the order of [rhythm.md](../../skills/portfolio-governance/references/rhythm.md) section 4 |
| `panel/index.html` | the panel: one self-contained page (no external font, script or link), light and dark; milestone cards, the projects table, the sprint, the same day queue, the format errors |
| `panel/decisions/<project>.md` and `panel/decisions/INDEX.md` | the decision view per project and its index, with the registered-only projects at the end |
| the file of `--write-sprint-start` | the sprint turn's measure, read back at the next close with `--sprint-start` |

Every generated Markdown starts with its title and the line
`**Generated**: <date> by runtime/portfolio/panel.py - do not edit` (not a Scope line: it is
the case's file). Generated output belongs in the case's governance folder, never in the kit;
the tests generate into temporary folders.

| Option | Default | Meaning |
|---|---|---|
| `<data-dir>` | required | the checker's data folder; `_registered.md` there feeds the index |
| `--out` | required | the governance folder the outputs go to |
| `--today` | the system date | the date every count uses |
| `--notes` | none | the fronts' notes file: the silent-project alert, the last note per project, the last governance notes |
| `--usage` | none | the plan's usage, read just before generating |
| `--sessions` | none | the open sessions and the project folders; without it the sessions are not checked, and the queue says so |
| `--sprint` | none | the current sprint file: the `**Sprint**`, `**Start**` and `**Turn**` fields and the Batch table |
| `--sprint-start` | none | the measure written at the turn: planned vs done and decision production |
| `--write-sprint-start` | none | write today's measure there (at the sprint turn) |
| `--capacity` | `15` | as in the checker |
| `--owner-hours` | `21` | the owner's decision hours per sprint (the first case: three hours a day, every day) |
| `--minutes-per-decision` | `15` | the owner's minutes per question or blocker, for "days unlocked per minute" and the hours a milestone needs |
| `--owner` | `owner,release word` | comma-separated words that make an impediment's "Resolves" the owner's |
| `--pages` | off | also write `panel/board.html` and the three queue pages, and put their doors on the panel; takes `--order`, `--rules`, `--tabs` and `--events` ([shared options](#the-shared-options)) |
| `--back-link`, `--back-label` | none, `Map` | a link above the title, back to the entry page of the base |
| `--session-words` | `session,sessions` | as in the checker |

Exit codes: `0` generated; `1` generated, but the checker found format errors (they are on
the panel, and the decision views still come out); `2` usage (a bad date or number, a missing
folder or input file, an input that is not JSON).

The example, pinned to its date (one command):

```text
python runtime/portfolio/panel.py runtime/portfolio/example/data --out <scratch> --today 2026-03-20
       --notes runtime/portfolio/example/notes.md --usage runtime/portfolio/example/usage.json
       --sessions runtime/portfolio/example/sessions.json --sprint runtime/portfolio/example/sprint.md
       --sprint-start runtime/portfolio/example/sprint-start.json
```

Its queue has no owner blocker and one third-party blocker, one release word, one pending
walk-through, `AUTH-Q1` as the round question, M1 amber, the silent `acme-web`, two late
steps and four sessions outside the rules.

### The inputs' JSON shapes

`--usage` (every field optional; `renews_at` gives the sprint's turn when there is no sprint
file):

```json
{"collected_at": "YYYY-MM-DD", "source": "where it was read",
 "weekly": {"used_pct": 41, "renews_at": "YYYY-MM-DDTHH:MM:SSZ", "by_model": {"<model>": 55}},
 "extra": {"spent": 12.5, "limit": 50.0, "currency": "USD", "pct": 25}}
```

`--sessions`:

```json
{"collected_at": "YYYY-MM-DD", "source": "where it was read",
 "folders": {"<project>": "<folder>"},
 "sessions": [{"id": "s-1", "title": "...", "folder": "<folder>", "projects": ["<project>"],
               "subject": "<project>:<SUBJECT>", "last_activity": "YYYY-MM-DD"}]}
```

A session is **attached to the project whose folder it runs in**: the deepest folder of
`folders` that holds the session's `folder` (case and slash direction ignored); projects
that share that folder are all attached. `projects`, when present, replaces the folder rule
(for example, when the commits show where the session wrote). `subject` is optional. Names
in `folders` without a data file (a governance folder) are never alerted. Sessions outside
the rules: one attached to two projects; two on one project; two with the same subject; one
that lists a project outside that project's folder.

`--sprint-start` / `--write-sprint-start` (written with `format` 1):

```json
{"format": 1, "today": "YYYY-MM-DD", "capacity": 15.0, "portfolio_velocity": {"factor": 1.0},
 "milestones": [{"id": "M1", "name": "...", "active": true, "summary": {"done": 1, "total": 7},
                 "ready_steps": 2, "ready_days": [3, 3], "to_decide_steps": 2, "to_decide_days": [4, 7],
                 "stock": 3.0, "coverage": 0.89, "light": "red"}],
 "projects": {"<project>": {"summary": {"done": 1, "total": 6}, "last_note": "YYYY-MM-DD",
              "steps": {"<step id>": {"rung": 4, "done": false, "ready": true, "to_decide": false,
                                      "impeded": false, "estimate": [2, 2], "start": "YYYY-MM-DD", "end": null}}}}}
```

`portfolio_velocity` carries the checker's whole object (steps, real, estimated, factor).

### The day queue

1. **Blockers the owner resolves**: each open impediment whose "Resolves" carries an
   `--owner` word, with its milestones, since when, what, who resolves, and the steps and
   days it unlocks (the steps it holds plus every open step waiting on them, in cascade);
   active milestones first, then the most days. Impediments that wait on a third party
   follow, apart.
2. **Release words pending**: done steps with a `published` task at `-`.
3. **Human proofs**: ready steps whose code exists and whose only missing proofs need a human
   eye (owner walk-through, customer check, external acceptance), then done steps with a
   pending proof.
4. **Round questions** with gate `decision` or `structural` that hold an open step, ordered
   by days unlocked per minute of the owner (active milestones first); a red milestone opens
   the section with "Decision round - milestone X" (the stock trigger). Each one is answered
   in its project's session; the queue only says where.
5. **Alerts**: the checker's alerts (red light, may not fit, silent project, code before the
   process), the amber lights, and the late steps in one line.
6. **Sessions outside the rules**, from `--sessions`.

The panel adds per milestone "does it fit" in both currencies (the slice's capacity until
the deadline against the open days it pays for; decisions x minutes against the owner's
hours until the deadline), the stock ready for the machine apart from the stock that is only
the owner's proof, the decision that unlocks most and the next step; per project the last
note and the open sessions; the sprint's batch planned vs done, what moved since the turn and
the decision production.

### The decision view

Per project, the open steps in four lists, grouped by subject: **decisions to take** (to
decide, rung 1, or a `decision recorded` task at `-`, with the questions holding them),
**decision taken, waiting for code** (a `commit`, `build`, `unit test`, `suite` or `gate`
proof missing, with the estimate and whether the step is ready, impeded or waiting),
**code written, test to confirm** (every code proof recorded, the step still open) and **no
code, proof only**. Open questions that hold no open step are listed under the first. Done
steps are hidden and only counted, with the done steps that still carry a pending proof. The
index has one row per project, most decisions to take first, and ends with the projects of
`_registered.md` (its first table whose first column is `Project`).

### Left in the case it came from

The source generator republished the page to a hosted private address after each run; that
is case tooling: republish `panel/index.html` at the same address with whatever the case
uses. It also read the case's single decision-queue file (its release words and owner
actions) and the slice table of its sprint file; the release words now come from the trees
and the slices from the milestones file. The case's session conventions (fixed folders, a
project name for sessions outside the portfolio) became the folder rule above, configurable
in the sessions file; the plan's usage lost its plan and model names (`by_model` is free).
The owner was recognised by name in "Resolves"; the `--owner` words replace it.

## The board and the three queues

Four pages under `<out>/panel/`, each one self-contained (no external font, script or link),
light and dark, generated from the checker's measure in-process. They answer four questions:
**where is each project** (the board), **what to code, in which order** (the execution queue),
**what to decide, in which order** (the decision queue) and **what to resolve first** (the
dependency queue). Every row that asks for a session has a button that **copies the prompt**
that opens it; the prompt's first act is a command that takes a **lock**, so the owner cannot
open the same work twice.

### The shared options

```text
python runtime/portfolio/<tool>.py <data-dir> --out <governance-dir> [--today YYYY-MM-DD] [--capacity N]
       [--notes FILE] [--order FILE] [--rules FILE] [--session-words WORDS] [--owner WORDS] [--tabs FILE]
       [--events FILE]
```

| Option | Default | Meaning |
|---|---|---|
| `--order` | none | the owner's confirmed order of the projects: a text file, one project per line (list marks, backticks and `#` comments ignored); it orders the projects on the board and breaks ties in the queues |
| `--rules` | none | a text file with the case's own lines - the language to answer in, the skills to use, the commit rule - appended to every copied prompt |
| `--owner` | `owner,release word` | who "the owner" is in an impediment's "Resolves" (the dependency queue's "Your decision" and "Your action") |
| `--tabs` | `<data-dir>/_dependency-tabs.md` | the dependency queue's tabs rule; without the file, one tab |
| `--events` | none | the case's event log, a `.jsonl` file outside the kit: every `--start`, `--check` and `--release` appends one line ([The event log](#the-event-log)); without it nothing is recorded |
| `--today`, `--capacity`, `--notes`, `--session-words` | as in the checker | |

Every tool accepts every option, so a copied command line - and a page one tool regenerates
for another - carries the same options everywhere. Exit codes of a generation: `0`; `1` when
the checker found format errors (the page is still written); `2` usage.

### The one order

The queues share one precedence order across projects (`queue_common.Portfolio.ordered`). It
invents nothing; it reuses what the checker measures:

1. the milestone that pays for the step - the earliest deadline first, a step outside every
   milestone last;
2. inside the milestone, the steps on its critical path;
3. the step that unlocks most steps, directly and then in cascade;
4. the smaller estimate, the owner's order of the projects, the order of the tree.

**One code session per project**: only the first ready step of each project is *free*; the
others of the same project wait their turn.

### The stamp and the locks

A **stamp** is ten characters of a hash of a step's structure: its rung, its tasks (text,
required proof, fulfilled or not) and its dependencies (met or not). The prompt carries it, the
session passes it back, and the tool answers `CHANGED` when the step in the tree is no longer
the step the owner copied. A finding recorded on the step is deliberately **not** part of the
stamp: `--check` lists the new progress lines apart, and the session says what they change.

A **lock** is one small JSON file, created exclusively (the second session that asks is
refused whatever the timing):

| Queue | Lock | One per | It disappears |
|---|---|---|---|
| execution | `panel/in-execution/<project>.json` | project | on `--release`, or at a generation once the step is done or gone |
| decision | `panel/in-decision/<project>.json` | project | on `--release`, or once the project has no decision left |
| dependency | `panel/in-resolution/<project>__<item>.json` | item with an impediment | on `--release`, or once the item has no open impediment |

A session releases its lock when it closes **even if its work is not finished**: the lock says
"a session is open", not "the step is not done". The locks and the pages are generated files of
the governance session: a front regenerates them and never commits them
([closing a governed front](../../skills/portfolio-governance/references/front-close.md)).

### The board

```text
python runtime/portfolio/board.py <data-dir> --out <governance-dir> [shared options]
```

`panel/board.html`: the projects grouped by the charter's **Product**, each one a tree down to
its open steps (the finished subjects fold at the end). At every level, three bars:
**Decisions** (steps already decided / steps), **Code** (steps done / steps, with the steps in
code and the days left) and **Dependencies** (items of *other* projects already met / items the
open steps wait on). A project or a subject with a step to decide has the button "Copy the
prompt to answer the decisions": the steps, their `decision recorded` tasks and open questions,
and the rule that the session asks one question per message and, when an item needs a
responsibility or a skill it does not have, asks the owner for the definition instead of
improvising. `board.html#<project>` opens the page on that project.

### The execution queue

```text
python runtime/portfolio/exec_queue.py <data-dir> --out <governance-dir> [shared options]
python runtime/portfolio/exec_queue.py <data-dir> --out <dir> --start <project>:<step> <stamp> <queue date>
python runtime/portfolio/exec_queue.py <data-dir> --out <dir> --check <project>:<step> <stamp> <queue date>
python runtime/portfolio/exec_queue.py <data-dir> --out <dir> --release <project>:<step>
```

`panel/exec-queue.html`: the free steps (one per project) with their prompt, the steps in
execution, and the ones waiting their turn with the reason. The page reloads itself every 20
seconds while visible, and marks (in that browser) the row whose prompt was copied until a
session takes the lock.

| Action | Answer | Exit |
|---|---|---|
| `--start` | `IN EXECUTION` (the lock is written, the page regenerated) | 0 |
| | `ALREADY IN EXECUTION` (the project has a session) | 3 |
| | `CHANGED` (the stamp differs), `OVERTAKEN` (another step of the project is first now), `NOT READY` | 1 |
| | `NOT FOUND` (not a step of any tree) | 2 |
| `--check` | the progress lines recorded since the queue's date on the step and on its dependencies, then `STABLE` or the refusals above | 0 / 1 / 2 |
| `--release` | `RELEASED`; `NOT RELEASED` when the lock belongs to another step of the project | 0 / 1 |

The session runs `--check` before coding and **after every finding it records**: a finding may
change the step's structure or its turn, and the session stops and tells the owner before
going on.

### The decision queue

```text
python runtime/portfolio/decision_queue.py <data-dir> --out <governance-dir> [shared options]
python runtime/portfolio/decision_queue.py <data-dir> --out <dir> --start <project> <stamp> <queue date>
python runtime/portfolio/decision_queue.py <data-dir> --out <dir> --check <project>
python runtime/portfolio/decision_queue.py <data-dir> --out <dir> --release <project>
```

`panel/decision-queue.html`. A step to decide falls in one of three groups: **free** (a
decision of its own - a `decision recorded` task at `-` or an open question that holds it -
and nothing above it still to decide), **waits another** (a decision of its own, but it depends
on a step still to decide) and **heir** (no decision of its own: it is settled with the one
above and asks for no session). A row of the queue is a **project** - the answers go to the
same tree - with its free decisions in the one order inside one prompt; the project enters at
the position of its most urgent decision. The prompt lists, per decision, what it rests on
(already decided or done) and which steps wait for it, in other projects too, and tells the
session not to contradict a recorded decision. `--start` answers `IN DECISION`, `ALREADY IN
DECISION` (3), `CHANGED` or `NOTHING FREE` (1); `--check`, run after each recorded decision,
prints what is still free and how the steps of other projects that depend on this one stand.

### The dependency queue

```text
python runtime/portfolio/dependency_queue.py <data-dir> --out <governance-dir> [shared options]
python runtime/portfolio/dependency_queue.py <data-dir> --out <dir> --start <project>:<item> <stamp> <queue date>
python runtime/portfolio/dependency_queue.py <data-dir> --out <dir> --check <project>:<item> <stamp>
python runtime/portfolio/dependency_queue.py <data-dir> --out <dir> --release <project>:<item>
```

`panel/dependency-queue.html`: one row per open impediment, as a chain. The chain comes from
the impediment's own "Resolves": an item it cites that is not delivered yet is where the
dependency goes through. Each row gets **one type** in the "Next step" column, the first test
that holds, from the firmest evidence (the tree) to the loosest (the text):

| Type | When | Where to go |
|---|---|---|
| Waits another | the cited step is held by another impediment of the queue | that row first |
| Code another step | the cited step, or one above it, is ready to code | the execution queue's prompt |
| No address | the checker's `no_address` | a session only to give it the address |
| Decision first / Waits a step | the cited step is open with nothing ready above it, to decide or not | the decision queue / wait |
| Check and close | every cited item is already delivered | record the `resolved` line |
| Your decision / Your action | "Resolves" carries an `--owner` word, with or without "decide" or "decision" | the session asks, or says what to run |
| Third party / To classify | in a tab apart, or the rest | check at the source / the session reads it |

The order is: whoever waits for nobody first, then the one order above, applied to the step the
impediment sits on. `--start` answers `IN RESOLUTION`, `ALREADY IN RESOLUTION` (3), `RESOLVED`,
`CHANGED` or `WAITS ANOTHER` (1); `--check`, run after the `resolved` line, prints `RESOLVED`
and how every step it held stands now.

**Tabs.** A rule file in the data folder (its name starts with `_`, so the checker skips it)
says in which tab each row appears; the numbering follows the tabs, so the day-to-day tab comes
first and what waits for a third party or for a later decision stays apart. Its two tables
(the example: [`_dependency-tabs.md`](example/data/_dependency-tabs.md)):

```markdown
## Tabs

| Tab | Name | Words | When to look |
|---|---|---|---|
| daily | Day to day | - | What can be resolved and released while the work goes on. |
| vendor | Vendors | vendor; hosting | Waits for a supplier. Only check whether it has delivered. |

## Pinned items

| Item | Tab | Why |
|---|---|---|
| `acme-web:INV.E2.P1` | vendor | the owner's request, with its date |
```

A row goes to the tab it is pinned to; else to the first tab one of whose words (separated by
semicolons, whole words, case ignored) is in "What" or "Resolves"; else to the tab of the
dependency it waits for; else to the tab without words. The rule lives in the data, not in the
code: to move a row, pin it and generate again.

### The event log

With `--events <file>` the tools append to the case's event log
([`runtime/events`](../events/README.md), T146, **design**: built and tested, not yet kept
by a case). Two kinds of line, one writer each:

**The facts of the work, read off the trees** ([`tree_events.py`](tree_events.py)). Every
measure taken with `--events` - `check_tree.py`, the board, a queue - is compared with the
measure before, kept in `tree-state.json` beside the log:

| Difference | Event | Data |
|---|---|---|
| a step's rung | `step.rung_changed` | from, to, the new rung's name |
| a step became done | `step.done` | estimate, real days, start, end, late, its impediment and finding lines |
| a new `impediment` line | `impediment.opened` | its date, the open steps it holds, whether it has no address |
| a new `resolved` line | `impediment.resolved` | its date, days open |
| a new `finding` line | `finding.recorded` | its date, the rung of its step |
| a new change request | `change_request.opened` | its id, decided or not |

The first measure only writes the state, and so does a project the state has never seen. A
progress line is recognised by its item, type, date and order - not by its text, which
never enters the log. The comparison runs under a lock file (`tree-state.lock`): a measure
that finds it taken records nothing and leaves the state for the next one. `check_tree.py`
prints one line about it (on stderr with `--json`); the other tools stay silent.

**The acts of a session, recorded by its queue.** A generation records nothing, except the
release of a lock it drops.

| Queue | `--start` | `--check` | `--release`, or the generation that drops the lock |
|---|---|---|---|
| execution | `step.started`: stamp, position, estimate, milestone, critical, steps it unlocks | `step.checked`: the answer, the new progress lines | `step.released`: done or not, minutes |
| decision | `decision.started`: how many decisions, how many steps wait for them | `decision.checked`: decisions still free, steps of other projects linked | `decision.released`: decisions left, minutes |
| dependency | `impediment.taken`: the next-step type, the tab, days open, steps it holds | `impediment.checked`: the answer; on `RESOLVED` also days open, minutes, steps freed | `impediment.released`: resolved or not, minutes |

`--start` mints the session's id and keeps it in the lock; the other two read it there, so
the lines of one session share it - and a fact read off the trees takes the session that
holds the lock on that work. Given the log, `--start` also prints the id (`Session: ...`):
the session passes it as `--session` to the four lines it records itself
([the event log](../../skills/evaluate-harness/references/event-log.md#the-four-lines-a-session-records)).
The copied command carries `--events`, like every other
option. The lines hold counts and ids, never the text of a step or of an impediment, and a
log that cannot be written costs one printed line - the queue's answer and exit code do not
change.

### Left in the case it came from (board and queues)

The source tools read a measure file written by a separate run of the checker; here every tool
computes it in-process, so a session runs one command, not two. The source grouped the projects
by reading a case-specific precedence document; here the charter's Product groups them and
`--order` carries the owner's order. The prompts named the case's own skills and paths; here
they name the acts (open the execution card, close the front) and `--rules` adds the case's
lines. The source recognised the owner by name and the word for "session" in its own language;
`--owner` and `--session-words` replace both.
