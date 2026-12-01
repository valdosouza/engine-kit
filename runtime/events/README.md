# Events - the event log of a case

**Scope**: method

One JSON line per fact, appended by the tool that measured it when it happened: the source
the trace per session of [`evaluate-harness`](../../skills/evaluate-harness/SKILL.md) is
added up from, instead of prose that someone has to interpret (technique T146). **Design**:
the writer and its first callers are built and tested; no case has kept a log yet.
The whole design - every type, what each tool records and in which order the rest is built
- is in [the event log](../../skills/evaluate-harness/references/event-log.md).

| File | What it does | Inputs | Example | Technique |
|---|---|---|---|---|
| [`events.py`](events.py) | Appends one event (`emit`), checks a whole log (`check`), lists the known types (`types`); as a module, `emit()` raises on a refusal and `try_emit()` never raises | a log file of the case, a type, `--session`, `--project`, `--item`, `--tool`, `--source`, `--data key=value`, `--text key=value`, `--at` | below | T146 |
| [`tests/`](tests/test_events.py) | 13 unittest tests: the envelope and the append, the harness line, what the log refuses, the types, never inside the kit, `try_emit`, the helpers, the command line, isolated mode | - | `python -m unittest discover -s runtime/events/tests -p "test_*.py"` | - |

Python 3.8+, standard library only; runs under `python -I`.

## The command line

```text
python runtime/events/events.py emit  <file> <type> [--session S] [--project P] [--item I] [--tool T]
                                      [--source PATH] [--data key=value ...] [--text key=value ...] [--at ISO]
python runtime/events/events.py check <file>
python runtime/events/events.py types
```

```text
python runtime/events/events.py emit <kb>/_EVAL/events.jsonl card.read --project acme-api --item ORD.E2.P3
       --data fix=3 --data suggest=1 --data ask=0 --data accepted=4 --data minutes=10
```

- A `--data` value is read as JSON when it parses (`3`, `true`, `[1,2]`) and as text
  otherwise; a `--text` value is always text, so a line named `2.1` stays `"2.1"`.
- `check` prints the count per type and the number of sessions, and names every wrong line.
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
([`runtime/build`](../build/README.md), through this writer: it needs Python). A session
records the four conversation facts (`card.read`, `go.given`, `gate.scored`,
`decision.answered`) with `emit`. The other tools are designed, not built: `types` shows
which is which.

One write per event, in append mode, so that two sessions writing at the same moment do
not interleave a line; the file is ASCII with LF endings on every system.
