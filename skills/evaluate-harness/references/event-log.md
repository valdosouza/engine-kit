# The event log (design)

**Scope**: method

Companion of [the evaluate-harness skill](../SKILL.md), section 1 (technique T146).
**Design - never run in a real case.** The writer, the three queues, the comparison of two
measures of the trees, the close script, the suite run and the build are built and tested
([`runtime/events`](../../../runtime/events/README.md)); no case has kept a log yet,
so every type, field and number below is a proposal for the first run to confirm or
correct.

## Why

The [trace](trace-and-score.md#the-trace) is "built from records that already exist". In
case zero - the modernization of a legacy business application - those records exist and
are prose: a work log, a gate record, the progress lines of a tree, a closing note. A
tracer that reads prose has to interpret it, and an interpretation is the agent's view by
another door. The event log removes the reading: **the tool that measured a fact appends
one line when the fact happens**. A trace, an estimate calibration and a feedback pass then
add up lines; none of them parses a document.

```text
tools -> events.jsonl -> traces.jsonl (one line per session) -> score, front, verdict
                      -> calibration: estimate against actual, what turns into an impediment
                      -> feedback: which check finds defects, where the recommendation misses
```

## The rules of the file

One JSON object per line, in a file of the case (for example `<kb>/_EVAL/events.jsonl`),
beside the traces and outside the kit.

- **The tool writes, from what it measured.** How the agent thinks the session went is not
  a field.
- **Counts and pointers only.** No code, no text of a decision, no client or person: a text
  has one line and at most 80 characters, and the writer refuses more. The file can be read
  by people who must not see the case.
- **Append-only.** A wrong line is corrected by a new line with `"supersedes": true` in its
  data; the reader takes the newest.
- **Absent, never estimated.** A value that was not measured is left out.
- **It never fails the tool.** A log that cannot be written costs one printed line; the
  queue, the build or the closing goes on.
- **Opt-in per case.** A tool records only when it is given the file (`--events`).

## The line

| Field | Meaning |
|---|---|
| `event` | the format version, `1` |
| `at` | date and time, ISO |
| `type` | `area.fact`, from the lists below; a case's own types start with `x.` |
| `session` | the session the fact belongs to (below) |
| `project`, `item` | the project and the tree item (`acme-api`, `ORD.E2.P3`) |
| `harness` | the kit's version and, when the case keeps one line in `harness.txt` beside the log, the revision of its own rules |
| `tool` | who recorded it |
| `data` | the numbers of the fact: numbers, booleans, short texts, lists of them, one level of object |
| `source` | the record the fact was taken from: a path of the case |

```json
{"event": 1, "at": "2026-03-20T10:42:00", "type": "step.started", "session": "2026-03-20T1042-acme-api-ORD.E2.P3", "project": "acme-api", "item": "ORD.E2.P3", "harness": "kit 0.8.0 + case r5120", "tool": "exec_queue", "data": {"stamp": "9f2c41d0aa", "queue": "2026-03-20", "position": 1, "estimate": [1, 2], "milestone": "M1", "critical": true, "unlocks": 3}, "source": "data/acme-api.md"}
```

**The session.** A queue's `--start` mints the id - the minute and what it works on - and
keeps it in the lock; `--check` and `--release` read it there, so every line of one session
carries the same id without anybody passing it. A fact recorded outside a queue takes
`--session` when the session knows its id; without one the field is left out (proposal: the
tracer then joins such lines by project, item and day).

## What each tool records

**One fact, one writer.** The facts of the work - a step done, an impediment resolved - are
read off the tree, whoever did the work; a queue records only the acts of its session (it
started, it checked, it released). So a step closed outside every queue is still in the
log, and no fact is counted twice.

**Built** - the comparison of two measures and the three queues of
[`runtime/portfolio`](../../../runtime/portfolio/README.md#the-event-log), then the close
script, the suite run and the build:

| Tool | Moment | Type | Data |
|---|---|---|---|
| `tree_events.py`, called by every measure taken with `--events` (the checker, the board, a queue) | a step's rung differs from the measure before | `step.rung_changed` | `from`, `to`, `to_name` |
| | a step became done | `step.done` | `estimate`, `real_days`, `start`, `end`, `late`, `impediments`, `findings` |
| | a new `impediment` line | `impediment.opened` | `date`, `holds` (open steps it holds), `no_address` |
| | a new `resolved` line | `impediment.resolved` | `date`, `days_open` |
| | a new `finding` line | `finding.recorded` | `date`, `rung` (of its step) |
| | a new change request | `change_request.opened` | `id`, `decided` |
| `exec_queue.py` | `--start` | `step.started` | `stamp`, `queue` (its date), `position`, `estimate`, `milestone`, `critical`, `unlocks` |
| | `--check` | `step.checked` | `answer` (`STABLE`, `CHANGED`, `OVERTAKEN`, `NOT READY`), `new_progress`, `overtaken` |
| | `--release`, or the generation that finds the step done | `step.released` | `done`, `minutes`, `pruned` |
| `decision_queue.py` | `--start` | `decision.started` | `stamp`, `queue`, `position`, `decisions`, `waiting` (steps that wait for them), `critical` |
| | `--check` | `decision.checked` | `free` (decisions still free), `linked` (steps of other projects that depend on the project) |
| | `--release`, or the generation that finds none left | `decision.released` | `free_left`, `minutes`, `pruned` |
| `dependency_queue.py` | `--start` | `impediment.taken` | `stamp`, `queue`, `position`, `kind` (the next-step type), `tab`, `days_open`, `holds`, `critical` |
| | `--check` | `impediment.checked` | `answer` (`OPEN`, `CHANGED`, `WAITS ANOTHER`, `RESOLVED`), `holds`; on `RESOLVED`: `days_open`, `minutes`, `ready_now` (steps it freed) |
| | `--release`, or the generation that finds it resolved | `impediment.released` | `resolved`, `minutes`, `pruned` |
| [`close.py`](../../../runtime/close/README.md) | every run that is not a dry run | `session.closed` | `checks` (each check's status), `fix`, `warn`, `exit`, `level`, `mode`, `tickets`; `outcome` and `kind` only when the caller gives them |
| [`suite.py run`](../../../runtime/testing/README.md) | every run | `suite.ran` | `status`, `found`, `passed`, `failed`, `errors`, `skipped`, `seconds`, `commit`, `line`, `suite`, `parts`, `partial`, `timed_out`, `expect_red` |
| [`build.ps1`](../../../runtime/build/README.md) | every build | `build.ran` | `build`, `line`, `verdict`, `errors`, `warnings`, `hints`, `risky`, `unparsed`, `silencers`, `seconds`, `exit`, `overlay` |

**Designed** - the type names are fixed in the writer; the tools do not record them yet:

| Tool | Moment | Type | Data (proposal) |
|---|---|---|---|
| `runtime/browser` | every verification | `browser.verified` | passed, failed, blocked, manual |
| `runtime/guards`, `codepage.py` | when one stops or repairs | `guard.fired`, `encoding.repaired` | which guard, stopped or warned; lines repaired and left |
| `memory_index.py` | the rebuild | `claim.recorded` | the claim's type, the agent or skill it is about, its confidence |

Three limits of what is built. The close script cannot know how the work ended: `outcome`
and `kind` are what the caller passes (`--outcome`, `--kind`), and absent otherwise. The
suite line has no "related or whole" field: a related-tests run is made with the test
runner itself, outside this tool, so it leaves no line (proposal: the session records it
with `emit` when the trace needs it). The build runner is PowerShell and writes its line
through the Python writer, so that the refusals live in one place: a machine without
Python records no `build.ran`, and one printed line says so.

How the comparison works: a state file beside the log (`tree-state.json`) keeps, per
project, each step's rung and done flag, the progress lines seen and the change requests
seen. A project the state has never seen is only written to it - a tree adopted today did
not happen today. A progress line is recognised by its item, type, date and order, never by
its text: correcting a typo records nothing, and no text of a line enters the log. Two
measures at once: the comparison runs under a lock file, and the one that finds it taken
records nothing and leaves the state alone. A fact read off the tree takes the session
that holds the lock on that work, when there is one.

**Recorded by the session** - four facts happen in the conversation and pass through no
script. The skill's own step runs `python runtime/events/events.py emit`:

| Skill | Type | Data (proposal) |
|---|---|---|
| [`change-gate`](../../change-gate/references/batch-execution.md), the independent reader | `card.read` | findings per item (the six) and per class (`fix`, `suggest`, `ask`), accepted and refused, minutes, tokens |
| `change-gate`, the yes | `go.given` | hours between the card ready and the yes |
| [`delivery-gates`](../../delivery-gates/SKILL.md) | `gate.scored` | the first-pass score, the HIGH count, whether the work went back |
| [`decision-rounds`](../../decision-rounds/SKILL.md) | `decision.answered` | the number of options, whether the chosen one was the recommended one, days the question waited |

These four are the weakest lines of the log: a session that forgets the step leaves no
line, and nothing checks the numbers it types. They stay a proposal until a case shows the
lines agree with the records they summarize.

## What it answers

| Question | From |
|---|---|
| How far are the estimates from the actual days, per kind of step and per project | `step.started`, `step.released`, `step.done` |
| Which steps turn into an impediment, and how long each kind stays open | `impediment.taken`, `impediment.resolved`, `impediment.opened` |
| How often a session finds its step changed under it | `step.checked` |
| Which of the reader's six items find real defects, and what a finding costs | `card.read` |
| Where the owner chooses against the recommendation | `decision.answered` |
| The trace of a session | every line with its `session`, added up by the tracer |

With one case the volume is small: means, rates and the error of an estimate work; a model
trained on these lines does not, for a long time.

## Order of building

1. The writer, its command line and its check - **built**.
2. The three queues - **built**.
3. The comparison between two measures of the trees - **built**.
4. The close script, the suite run and the build - **built**.
5. The four lines a session records.
6. The tracer of [trace and score](trace-and-score.md), reading the log.

## Open, for the owner and the first case

- **The session outside a queue**: `--session`, else absent (the proposal above), or an id
  the tool derives from the working folder.
- **The past**: the trees already carry dated progress lines, so `step.started`,
  `step.done` and the impediments can be written for the past, each marked
  `"rebuilt": true` in its data. It gives a first history at once; it runs in the case, by
  the session that owns the trees.
- **Where the log is versioned**: with the case's base (history, review) or in its
  derived-artifacts area (no noise in the diffs).
