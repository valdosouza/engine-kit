# Events - the event log of a case

**Scope**: method

One JSON line per fact, appended by the tool that measured it when it happened: the source
the trace per session of [`evaluate-harness`](../../skills/evaluate-harness/SKILL.md) is
added up from, instead of prose that someone has to interpret (technique T146). **Design**:
the writer, its callers, the tracer and the evaluator are built and tested; no case has kept
a log yet.
The whole design - every type, what each tool records and in which order the rest is built
- is in [the event log](../../skills/evaluate-harness/references/event-log.md).

| File | What it does | Inputs | Example | Technique |
|---|---|---|---|---|
| [`events.py`](events.py) | Appends one event (`emit`), checks a whole log (`check`), lists the known types and, for one type, its data (`types`); as a module, `emit()` raises on a refusal and `try_emit()` never raises | a log file of the case, a type, `--session`, `--project`, `--item`, `--tool`, `--source`, `--data key=value`, `--text key=value`, `--at` | below | T146 |
| [`trace.py`](trace.py) | The tracer: one trace line per closed session, added up from the log and appended to the traces file beside it; names what no line carries; a second run writes nothing | the log, `--out`, `--variant`, `--session`, `--redo`, `--dry-run` | [below](#the-tracer) | T59, T146 |
| [`tests/`](tests/test_trace.py) | 20 unittest tests of the tracer ([`test_trace.py`](tests/test_trace.py)): a whole session into one trace, what is left out and named, a session with no closing, the second run and `--redo`, a late line, `--dry-run`, `--session`; the first pass of a gate, rework, the minutes, the task, a corrected line, a wrong line; a closing with no id joined, run again, of another work item, alone; a line two sessions could take; never inside the kit, counts and pointers only, isolated mode | - | same command | - |
| [`score.py`](score.py) | The evaluator: per trace the components G, R, H, D, E, the quality Q and the cost C; per task kind and variant the medians and spreads; per candidate the reading against the baseline's noise band and the verdict the rule proposes. Prints a report, writes nothing, decides nothing | the traces file, `--config`, `--traces`, `--json` | [below](#the-evaluator) | T59 |
| [`score.example.json`](score.example.json) | The owner's decision the evaluator reads, to copy beside the traces as `score.json`: the weights, the minimum of sessions, the baseline's name, the cost unit, the decision's id | - | - | T59 |
| [`tests/`](tests/test_score.py) | 22 unittest tests of the evaluator ([`test_score.py`](tests/test_score.py)): the design's example trace and its score, the cap of a HIGH finding, escapes, a field that is not there, the newest line, lines that are not a trace; the weights with and without the owner's file, a wrong configuration; the design's worked example and its four verdicts, the band under ten sessions, the components both have, none in common, one unit of cost, two task kinds, no baseline, another baseline name; the list of traces, nothing written, the tracer's own line in isolated mode | - | same command | - |
| [`tests/`](tests/test_memory_events.py) | 10 unittest tests of the memory index's lines ([`test_memory_events.py`](tests/test_memory_events.py)): nothing without the option, the first build, a new log and a claim added, a reworded claim and a card, the log's own session, a log that cannot be written, the lock, isolated mode; the tracer's count of corrections | - | same command | - |
| [`tests/`](tests/test_events.py) | 22 unittest tests of the writer: the envelope and the append, the harness line, what the log refuses, the types, never inside the kit, `try_emit`, the helpers, the four lines a session types (their data by name and kind, what a line cannot go without, the design's table held to the code), the command line, isolated mode | - | `python -m unittest discover -s runtime/events/tests -p "test_*.py"` | - |

Python 3.8+, standard library only; runs under `python -I`.

## The command line

```text
python runtime/events/events.py emit  <file> <type> [--session S] [--project P] [--item I] [--tool T]
                                      [--source PATH] [--data key=value ...] [--text key=value ...] [--at ISO]
python runtime/events/events.py check <file>
python runtime/events/events.py types [<type>]
```

```text
python runtime/events/events.py emit <kb>/_EVAL/events.jsonl card.read --project acme-api --item ORD.E2.P3
       --data fix=3 --data suggest=1 --data ask=0 --data accepted=4 --data minutes=10
python runtime/events/events.py types card.read
```

- A `--data` value is read as JSON when it parses (`3`, `true`, `[1,2]`) and as text
  otherwise; a `--text` value is always text, so a line named `2.1` stays `"2.1"`.
- `check` prints the count per type and the number of sessions, and names every wrong line.
- `types` lists every type, who writes it and whether that writer is built; `types <type>`
  prints, for a line a session types, each field of its data, its kind and its meaning.
- Exit codes: `0` done; `1` a refused event (`emit`) or a wrong line (`check`); `2` usage
  (a missing file, a log that cannot be written).

## The line

`event` (the format, `1`), `at`, `type`, and - each only when it has a value - `session`,
`project`, `item`, `harness`, `tool`, then `data` and `source`. `harness` is filled by the
writer: the kit's version and, when the case keeps one line in a `harness.txt` beside the
log (the revision of its own rules), that line.

## What the writer refuses

| Refused | Why |
|---|---|
| A type that is not in its list and does not start with `x.` | the names are fixed, so that two tools never call one fact two ways; `x.` is the case's own space |
| A text longer than 80 characters or with a line break; a list over 32 values; an object inside an object | the log carries counts and pointers, never content: it can be read by people who must not see the case |
| A field outside the envelope | a new field is a new format version |
| In `card.read`, `go.given`, `gate.scored` and `decision.answered`: a data name outside the type's list, a value of another kind (a count that is not a whole number, a score outside 0 to 1, a choice outside its values), `go.given` without `mode`, `gate.scored` without `gate` | these four are typed by a session, and nothing else checks them: two sessions must not call one number two ways. The lines the tools write are not held to a list |
| A file inside the kit's folder | the log is a case artifact |

`try_emit()` turns each refusal, and any write error, into one printed line
(`events: <type> not recorded - <why>`): the tool that called it goes on.

## Who writes it today

The tools of [`runtime/portfolio`](../portfolio/README.md#the-event-log), with
`--events <file>`: every measure of the trees records what changed since the one before
(six types, from `step.rung_changed` to `change_request.opened`), and the three queues
record the acts of their sessions (nine types, from `step.started` to
`impediment.released`). The close script records `session.closed`
([`runtime/close`](../close/README.md)), a suite run `suite.ran`
([`runtime/testing`](../testing/README.md)) and a build `build.ran`
([`runtime/build`](../build/README.md), through this writer: it needs Python). The browser
run records `browser.verified` ([`runtime/browser`](../browser/README.md#the-event-log)),
the guards' hook and `codepage.py` record `guard.fired` and `encoding.repaired`
([`runtime/guards`](../guards/README.md#the-event-log)), and a build of the memory index
records `claim.recorded` for each claim the build before had not seen
([`memory_index.py`](../memory_index.py) `build --events`; the close script passes it its
log and its session). A session
records the four conversation facts (`card.read`, `go.given`, `gate.scored`,
`decision.answered`) with `emit`, at the step of
[`change-gate`](../../skills/change-gate/SKILL.md),
[`delivery-gates`](../../skills/delivery-gates/SKILL.md) and
[`decision-rounds`](../../skills/decision-rounds/SKILL.md) where the fact is written down
([the four lines](../../skills/evaluate-harness/references/event-log.md#the-four-lines-a-session-records)).
Every type has its writer: `types` lists each with the tool that writes it.

One write per event, in append mode, so that two sessions writing at the same moment do
not interleave a line; the file is ASCII with LF endings on every system.

## The tracer

```text
python runtime/events/trace.py <kb>/_EVAL/events.jsonl [--out FILE] [--variant NAME] [--session ID ...]
                               [--redo] [--dry-run]
```

```text
2026-03-20T1042-acme-api-ORD.E2.P3: 9 line(s) - absent: corrections, cost.tokens
traces: 1 written, 0 already there, 0 session(s) with no closing, 0 line(s) in no session, 0 wrong line(s) skipped
```

One line of `traces.jsonl` (beside the log, or `--out`) per session that has a
`session.closed` line: the fields of
[trace and score](../../skills/evaluate-harness/references/trace-and-score.md#the-tracer-that-is-built)
that the lines carry. It interprets nothing - a value is copied or added up from lines
the tools wrote - and a field no line carries is left out and named in the run's output.

- **A session is what closes.** The lines that carry a session's id are its lines. A
  closing with no id joins the one session of its project whose lines reach that day and
  that is not closed yet (or was closed for the same work item: the close script run
  again); with none, it is a session of its own, named by its minute, project and work
  item. Any other line with no id joins the one session of its project whose days hold
  it - of those that share its item when some do. Two candidates, or none: the line is in
  no trace and the run counts it.
- **A session with no closing is not traced**; the run counts those too.
- **Append-only, and a second run writes nothing**: a session that has its line is
  skipped. `--redo` writes a new line with `"supersedes": true`.
- **A corrected event** (`"supersedes": true` in its data) replaces the line it corrects
  before anything is added up.
- `--variant` names the variant the traced sessions ran under; the log does not carry it,
  so without the option the field is left out.
- `corrections` is the number of the session's `claim.recorded` lines of type `correction`;
  a session with no claim line has none.
- Exit codes: `0` done; `2` usage, a log that is not there, a traces file that cannot be
  written or sits inside the kit.

## The evaluator

```text
python runtime/events/score.py <kb>/_EVAL/traces.jsonl [--config FILE] [--traces] [--json]
```

```text
weights: G=1 R=1 H=1 D=1 E=1 - from score.json (EVAL#1); minimum 5 session(s) per variant
traces: 32, 0 with no component to score, 0 with no kind or no variant (in no comparison), 0 line(s) that are not a trace

task kind: bug
  baseline     12 session(s)  Q 0.64 (0.58 - 0.70, IQR 0.06); C tokens 180000 (150000 - 230000, IQR 30000); components: G 12
  C-3           6 session(s)  Q 0.73 (0.69 - 0.78); C tokens 195000 (170000 - 220000); components: G 6
  C-3 against baseline (on G; 6 and 12 session(s)): Q 0.64 -> 0.73 (+0.09), band 0.06: better; C 180000 -> 195000 (+15000 tokens), band 30000: equal
    -> promote: the candidate dominates the baseline

proposed, for the owner to decide: C-3 promote
```

It scores every trace by the formulas of
[trace and score](../../skills/evaluate-harness/references/trace-and-score.md#the-evaluator-that-is-built),
groups them by task kind and variant, and reads each candidate against the baseline. **It
writes nothing and decides nothing**: the report is a proposal, and the verdict is the
owner's numbered decision.

- **The weights are fixed before the first candidate is scored**: `score.json` beside the
  traces (or `--config`), from [`score.example.json`](score.example.json). Every report
  prints the weights it used and where they came from - the decision's id, or "the
  defaults" when there is no file.
- **The score uses what is there.** A field a trace does not have gives no component; a
  trace with none is counted and not scored; a trace with no `kind` or no `variant` is
  scored and enters no comparison.
- **Two variants are compared on what both have**, inside one task kind: the components
  present in at least one trace of each, and one unit of cost for both (tokens when both
  have them, else minutes, else no cost axis).
- **The noise band** of an axis is the baseline's own spread on it: the interquartile
  range from 10 sessions up, half the range below. A difference inside the band is equal.
- **A variant under the minimum of sessions is no evidence**, whatever its numbers.
- `--traces` lists every trace with its components, the worst first within its variant:
  where a variant fails is what the next hypothesis needs.
- Exit codes: `0` done; `2` usage, a file that is not there, a configuration that is wrong.
