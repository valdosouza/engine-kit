# Portfolio tools - the work-tree checker and the panel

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

## Files

| File | Job | Inputs | Example | Technique |
|---|---|---|---|---|
| [`check_tree.py`](check_tree.py) | Checks the format and derives the counts; a readable report or, with `--json`, everything as JSON on stdout | `<data-dir>`, `--json`, `--today`, `--capacity`, `--notes` | `python runtime/portfolio/check_tree.py <governance>/data --notes <governance>/notes.md` | T117 |
| [`example/data/`](example/data/milestones.md) | A fictional portfolio: `acme-api`, `acme-web`, `orders-sync` and their milestones, plus a registered-only `_registered.md` | - | see below | - |
| [`panel.py`](panel.py) | Runs the checker in-process and writes the day queue, the panel page, the decision views and, when asked, the sprint turn's measure | `<data-dir>`, `--out`, `--today`, `--notes`, `--usage`, `--sessions`, `--sprint`, `--sprint-start`, `--write-sprint-start`, `--capacity`, `--owner-hours`, `--minutes-per-decision`, `--owner` | see [The panel](#the-panel) | T122, T123 |
| [`decision_view.py`](decision_view.py) | The decision view per project and its index (imported by `panel.py`; no CLI) | the checker's measure | - | T123 |
| [`example/notes.md`](example/notes.md) | The fronts' notes of the same portfolio, for the silent-project alert | - | - | - |
| [`example/usage.json`](example/usage.json), [`sessions.json`](example/sessions.json), [`sprint.md`](example/sprint.md), [`sprint-start.json`](example/sprint-start.json) | The panel's other inputs for the same portfolio: the plan's usage, the open sessions, the current sprint file and the turn's measure | - | - | - |
| [`tests/`](tests/test_check_tree.py) | 79 unittest tests of the checker ([`test_check_tree.py`](tests/test_check_tree.py)): every ladder rule, decision propagation, dependencies, impeded and stopped, velocity, critical path, stock and light, silent project, every format error, the example; 26 of the panel ([`test_panel.py`](tests/test_panel.py)): the day-queue order and contents, the decision view, the sprint turn's measure, the HTML, the example | - | `python -m unittest discover -s runtime/portfolio/tests -p "test_*.py"` | - |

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
```

| Option | Default | Meaning |
|---|---|---|
| `<data-dir>` | required | the folder with the project files and `milestones.md` |
| `--json` | off | print everything as JSON instead of the readable report (the panel's input) |
| `--today` | the system date | the date every count uses; tests and replays pin it |
| `--capacity` | `15` | estimated days of steps the whole portfolio finishes per sprint; pass the case's own measure |
| `--notes` | none | the fronts' notes file |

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
  a red light; a silent project (7 days on an active milestone, 30 off it).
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
and generates, from the trees and the inputs below, without anybody typing a number:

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
