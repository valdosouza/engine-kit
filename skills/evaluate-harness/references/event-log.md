# The event log (design)

**Scope**: method

Companion of [the evaluate-harness skill](../SKILL.md), section 1 (technique T146).
**Design - never run in a real case.** The writer, the three queues, the comparison of two
measures of the trees, the close script, the suite run, the build, the browser run, the
guards, the memory index, the four lines a session records and the tracer that reads the
log are built and tested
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
carries the same id without anybody passing it. Given the log, `--start` also prints the id
(`Session: ...`), for the lines the session records itself. A fact recorded outside a queue
takes `--session` when the session knows its id; without one the field is left out
(proposal: the tracer then joins such lines by project, item and day).

## What each tool records

**One fact, one writer.** The facts of the work - a step done, an impediment resolved - are
read off the tree, whoever did the work; a queue records only the acts of its session (it
started, it checked, it released). So a step closed outside every queue is still in the
log, and no fact is counted twice.

**Built** - the comparison of two measures and the three queues of
[`runtime/portfolio`](../../../runtime/portfolio/README.md#the-event-log), then the close
script, the suite run and the build, then the browser run, the guards and the memory
index:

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
| [`run.mjs`](../../../runtime/browser/README.md#the-event-log) | every run that reached its cases | `browser.verified` | `cases`, `passed`, `failed`, `blocked`, `manual`, `seconds`, `exit`, `engine` |
| [`hook.ps1`](../../../runtime/guards/README.md#the-event-log) | each guard that answered, at an edit or a commit | `guard.fired` | `guard` (`encoding`, `revert`, `commit-door`), `on` (`edit`, `commit`), `findings`, `stopped` (the harness asked the user) |
| [`codepage.py`](../../../runtime/guards/README.md#the-event-log) | a scan that finds damage; a refused replace or repair | `guard.fired` | `guard` (`codepage`), `on` (`scan`, `replace`, `repair`), `stopped`, `why` (a refusal's reason, one word), `findings` and `files` (a scan) |
| | every repair | `encoding.repaired` | `repaired`, `left` (lines), `edits` (lines that differ from the intact copy beyond the accents), `codepage` |
| [`memory_index.py build`](../../../runtime/README.md) | a claim of an episodic log that the build before had not seen | `claim.recorded` | `type` (`finding`, `correction`, `missed`, `wrong`, `collision`), `agent`, `status`, `confidence`, `consolidated` |

Every type the writer knows now has its tool: `events.py types` lists none as designed.

Limits of what is built. The close script cannot know how the work ended: `outcome`
and `kind` are what the caller passes (`--outcome`, `--kind`), and absent otherwise. The
suite line has no "related or whole" field: a related-tests run is made with the test
runner itself, outside this tool, so it leaves no line (proposal: the session records it
with `emit` when the trace needs it). The build runner is PowerShell and writes its line
through the Python writer, so that the refusals live in one place: a machine without
Python records no `build.ran`, and one printed line says so. The same holds for the
browser runner (Node) and for the hook (PowerShell); the hook's line of excuse goes to
its debug trace, because its answer to the harness is the guards' findings and nothing
else. The hook does not know the session - the harness's own id is not the queue's - so
its lines carry the project named in the guards' file and the tracer joins them by
project and day. A `browser.verified` line is written only by a run that reached its
cases: a base that did not load, or a login that was not there, verified nothing.

The claims. A claim has no id, and its text never enters the log, so it is known by its
log and its place in it: a state file beside the event log (`claims-state.json`) keeps how
many claims each episodic log had, and a build records the ones past that count. A claim
reworded, reordered or removed records nothing; a card records nothing (it is knowledge,
not an event of a session). The first build with the log only writes the state. A line
takes the `session:` its log's front matter names; else the session whose closing ran the
build - the close script passes its log and its `--session` to the memory build - which
is right when each session closes its own work and wrong for a log another session left
unindexed (proposal: the log names its session). The same holds for the
browser runner (Node) and for the hook (PowerShell); the hook's line of excuse goes to
its debug trace, because its answer to the harness is the guards' findings and nothing
else. The hook does not know the session - the harness's own id is not the queue's - so
its lines carry the project named in the guards' file and the tracer joins them by
project and day. A `browser.verified` line is written only by a run that reached its
cases: a base that did not load, or a login that was not there, verified nothing.

The claims. A claim has no id, and its text never enters the log, so it is known by its
log and its place in it: a state file beside the event log (`claims-state.json`) keeps how
many claims each episodic log had, and a build records the ones past that count. A claim
reworded, reordered or removed records nothing; a card records nothing (it is knowledge,
not an event of a session). The first build with the log only writes the state. A line
takes the `session:` its log's front matter names; else the session whose closing ran the
build - the close script passes its log and its `--session` to the memory build - which
is right when each session closes its own work and wrong for a log another session left
unindexed (proposal: the log names its session).

How the comparison works: a state file beside the log (`tree-state.json`) keeps, per
project, each step's rung and done flag, the progress lines seen and the change requests
seen. A project the state has never seen is only written to it - a tree adopted today did
not happen today. A progress line is recognised by its item, type, date and order, never by
its text: correcting a typo records nothing, and no text of a line enters the log. Two
measures at once: the comparison runs under a lock file, and the one that finds it taken
records nothing and leaves the state alone. A fact read off the tree takes the session
that holds the lock on that work, when there is one.

## The four lines a session records

Four facts happen in the conversation and pass through no script: the session types the
line, with `emit`, at the step of the skill where the fact is written down anyway. Only a
case that keeps an event log does it (its `AGENTS.md` names the file); a case without one
skips the step.

| When | Type | Data |
|---|---|---|
| [`change-gate`](../../change-gate/references/batch-execution.md#16-the-independent-reader-t138---before-the-yes): the findings of an independent reading were checked at their source and the card's State has its line | `card.read` | `reading` (1, or 2 when the card was read again), `findings`; per item of the request `coverage`, `decisions`, `prerequisites`, `collisions`, `runnable_test`, `gaps`; per class `fix`, `suggest`, `ask`; `accepted` (held at the source), `refused`, `blockers`; `minutes`, `tokens` |
| [`change-gate`](../../change-gate/SKILL.md#step-4---stop-and-the-go-t28), step 4: the go was logged in the work log | `go.given` | `mode` (`plan`, `spec`, `test-first`, `card`), `hours` (from the artifact presented to the go), `presented` (times it went to the gate, this one included), `in_round` (asked on a line of a decision round), `in_batch` (the step was in the batch the owner had approved) |
| [`delivery-gates`](../../delivery-gates/SKILL.md#the-gate-record): a pass was written in the gate record - one line per pass, the failed ones too | `gate.scored` | `gate` (`socratic`, `adversarial`, `walk`), `pass` (1 the first on this delivery or delta, 2 the re-score ...), `score`, `threshold`, `passed`, `findings`, `high` (HIGH and CRITICAL), `to_owner` (points that became a question), `probes`, `delta` (the pass ran on a later delta) |
| [`decision-rounds`](../../decision-rounds/references/ids-and-registers.md#6-after-every-round): an answer became a row of the register - one line per question | `decision.answered` | `question` and `decision` (their ids), `round`, `options`, `recommended` (false is a divergence), `days` (the question waited), `assumption` (`ratified` or `overturned`, when the work had gone on as one), `reserved`, `by_round` (answered by one sentence for the whole round) |

```text
python runtime/events/events.py emit <events file> card.read --session <id> --project acme-api --item ORD.E2.P3
       --data reading=1 --data findings=4 --data coverage=1 --data prerequisites=2 --data gaps=1
       --data fix=3 --data ask=1 --data accepted=3 --data refused=1 --data minutes=10
python runtime/events/events.py emit <events file> go.given --session <id> --project acme-api --item ORD.E2.P3
       --data mode=card --data hours=3 --data presented=1
python runtime/events/events.py emit <events file> gate.scored --session <id> --project acme-api --item ORD.E2.P3
       --data gate=adversarial --data pass=1 --data score=0.72 --data threshold=0.70 --data passed=false
       --data findings=3 --data high=1
python runtime/events/events.py emit <events file> decision.answered --session <id> --project acme-api
       --data question=Q-ORD14 --data decision=ORD#9 --data round=2 --data options=3
       --data recommended=false --data days=4
```

- **Every value is read from the record just written** - the card's State line, the work
  log's row, the gate record, the decision row - never from memory. A number that record
  does not carry is left out: `tokens` only when the harness reports them, `hours` and
  `days` only when both dates are written.
- **Ids, never words.** The line carries the ids of a question and of a decision; the
  owner's words, the finding's text and the option's text stay in their records.
- **`--session`** is the id the queue printed at `--start` (`Session: ...`, printed when
  the queue is given the log); a session that started outside a queue leaves it out.
- **`--item`** is the step of the tree the fact belongs to, when it has one.
- **The writer checks the names and the kinds**: a field outside the type's list, a count
  that is not a whole number, a score outside 0 to 1, a `mode` or a `gate` outside its
  values is refused, and nothing is written. `go.given` always carries `mode`,
  `gate.scored` always `gate`. `python runtime/events/events.py types <type>` prints the
  list; the code is its one home, and a test holds this table to it.
- **A refused or forgotten line never holds the work.** The go, the gate and the decision
  stand on their own records; the log only counts them.

These four stay the weakest lines of the log: a session that forgets the step leaves no
line, and the writer checks a value's kind, not its truth. They stay a proposal until a
case shows the lines agree with the records they summarize.

## The tracer

[`runtime/events/trace.py`](../../../runtime/events/README.md#the-tracer) adds the lines of
each closed session up into one line of `traces.jsonl`, beside the log. **A session is what
closes**: the trace hangs on the `session.closed` line - the one line every adoption level
can write - and takes the lines that carry the session's id. A line with no id joins a
session only when exactly one can take it (the same project, days that hold the line's
day); otherwise it is in no trace, and the run says how many were left out. A session with
no closing is not traced. Which field comes from which line, and what stays absent:
[trace and score](trace-and-score.md#the-tracer-that-is-built).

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
5. The four lines a session records - **built**: the writer checks their data, the three
   skills carry the step.
6. The tracer of [trace and score](trace-and-score.md), reading the log - **built**.

7. The browser run, the guards and the memory index - **built**; the tracer reads a
   session's corrections from the claims.

Past the log, the evaluator that scores the traces is built too
([trace and score](trace-and-score.md#the-evaluator-that-is-built)); what the whole chain
still lacks is a case that keeps the log.

## Open, for the owner and the first case

- **The session outside a queue**: `--session`, else absent, and the tracer joins the line
  by project and day when one session can take it (built as proposed). To confirm: how
  many lines a real case leaves in no trace, and whether the id the tracer gives a session
  known only by its closing is enough.
- **The variant**: no line says which variant a session ran under; the tracer takes
  `--variant` for the sessions of one run. Proposal for the first candidate: the closing
  says it, so that the fact is written when it happens.
- **The past**: the trees already carry dated progress lines, so `step.started`,
  `step.done` and the impediments can be written for the past, each marked
  `"rebuilt": true` in its data. It gives a first history at once; it runs in the case, by
  the session that owns the trees.
- **Where the log is versioned**: with the case's base (history, review) or in its
  derived-artifacts area (no noise in the diffs).
