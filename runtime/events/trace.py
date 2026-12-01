#!/usr/bin/env python3
"""trace.py - the tracer: one trace line per closed session, added up from the event log
(engine-kit runtime, events; evaluate-harness T59, the event log T146).

It reads the case's event log (events.py) and appends, to the traces file beside it, one
JSON line per session that has a `session.closed` line - the fields of
skills/evaluate-harness/references/trace-and-score.md that the lines carry. It interprets
nothing: every value is a count, a number or an id copied or added up from lines the tools
wrote, and a field no line carries is left out and named.

Usage:
  python trace.py <events file> [--out FILE] [--variant NAME] [--session ID ...]
                  [--redo] [--dry-run]

  --out      the traces file (default: traces.jsonl beside the log); never inside the kit
  --variant  the variant the traced sessions ran under (`baseline`, a candidate's id); the
             log does not carry it, so without the option the field is left out
  --session  trace only this session (repeatable)
  --redo     trace again a session that already has its line: the new line carries
             "supersedes": true and the reader takes the newest
  --dry-run  print the lines, write nothing

Which lines make a session:
  - the lines that carry its id (a queue's --start mints it; --session passes it on);
  - a `session.closed` line with no id joins the one session of its project whose lines
    reach that day and that has no closing yet (or one of the same work item: the close
    script run again). When there is none it is a session of its own, with an id made of
    its minute, its project and its work item;
  - any other line with no id joins the one session of its project whose days hold it -
    of the sessions that share its item when some do. With two candidates, or none, the
    line is in no trace, and the run says how many were left out.
A line with "supersedes": true in its data replaces the line it corrects (same type,
session, project and item; same gate and pass, same question, same reading).

The trace (each field only when a line carries it):
  session, date, project, task, kind, outcome, harness   the closing line (the last one)
  variant                                                --variant
  checks     each check of the closing that ran: true when ok, false with findings
  gates      g1_first, g2_first: the score of the first line of the Socratic and of the
             adversarial gate, when it is the first pass and not a delta; g2_high
  rework     gate passes that failed + times an artifact went back to the go gate; left
             out when the session has no `gate.scored` and no `go.given` line
  corrections  the session's `claim.recorded` lines of type correction; left out when the
             session has no claim line (the memory index was not built with the log)
  cost       minutes: from the queue's --start to its --release; tokens: no line has it
  lines, joined   how many lines were added up, how many joined by project and day
  sources    the log and the records its lines point to

Exit codes: 0 done; 2 usage, a log that is not there, a traces file that cannot be written.

Python 3.8+, standard library only; runs under `python -I`.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import events  # noqa: E402  (sibling module: the log's reader and the append)

FORMAT = 1
CLOSED = 'session.closed'
OUT_NAME = 'traces.jsonl'
MAX_SOURCES = 32
# what tells two lines of one type apart inside a session, for "supersedes"
DISCRIMINATORS = {'gate.scored': ('gate', 'pass', 'delta'), 'decision.answered': ('question',), 'card.read': ('reading',)}
RELEASES = ('step.released', 'decision.released', 'impediment.released')
CHECK_HELD = {'ok': True, 'findings': False}       # every other status of a closing check: it did not apply
GATE_FIELDS = (('socratic', 'g1_first'), ('adversarial', 'g2_first'))
MAY_BE_ABSENT = ('task', 'kind', 'variant', 'outcome', 'checks', 'gates', 'rework', 'corrections', 'cost')


def day(row):
    return str(row.get('at'))[:10]


def data_of(row):
    return row.get('data') or {}


def key_of(row):
    data = data_of(row)
    marks = tuple(bool(data.get(k)) if k == 'delta' else data.get(k) for k in DISCRIMINATORS.get(row['type'], ()))
    return (row['type'], row.get('session'), row.get('project'), row.get('item')) + marks


def load(path):
    """The well-formed lines of the log, in order, without the lines a later one corrects; and how many
    lines were wrong."""
    rows, wrong = [], 0
    for number, obj, problems in events.read(path):
        if problems:
            wrong += 1
            continue
        if data_of(obj).get('supersedes'):
            key = key_of(obj)
            for i in range(len(rows) - 1, -1, -1):
                if key_of(rows[i]) == key:
                    del rows[i]
                    break
        rows.append(obj)
    return rows, wrong


def closings(rows):
    return [r for r in rows if r['type'] == CLOSED]


def project_of(rows):
    return next((r['project'] for r in rows if r.get('project')), None)


def candidate(row, sessions):
    """The one session a line with no id belongs to, or None: the same project, days that hold the line's
    day; for a closing, a session not closed yet or closed for the same work item; for another line, the
    sessions that share its item when some do."""
    if not row.get('project'):
        return None
    found = []
    for sid, rows in sessions.items():
        days = [day(r) for r in rows]
        if project_of(rows) != row['project'] or not min(days) <= day(row) <= max(days):
            continue
        if row['type'] == CLOSED:
            closed = closings(rows)
            if closed and not any(c.get('item') == row.get('item') for c in closed):
                continue
        found.append(sid)
    if row['type'] != CLOSED and row.get('item'):
        same = [sid for sid in found if any(r.get('item') == row['item'] for r in sessions[sid])]
        found = same or found
    return found[0] if len(found) == 1 else None


def own_id(row, taken):
    """The id of a session known only by its closing: the minute, the project and the work item."""
    base = '-'.join([str(row['at'])[:16].replace(':', '')] + [str(p) for p in (row.get('project'), row.get('item')) if p])
    sid, n = base, 1
    while sid in taken:
        n += 1
        sid = '%s-%d' % (base, n)
    return sid


def sessions_of(rows):
    """{session id: its lines}, {session id: lines joined by project and day}, the lines left in no session."""
    sessions, joined, loose = {}, {}, []
    for row in rows:
        if row.get('session'):
            sessions.setdefault(row['session'], []).append(row)
        else:
            loose.append(row)
    for only_closings in (True, False):
        left = []
        for row in loose:
            if (row['type'] == CLOSED) != only_closings:
                left.append(row)
                continue
            sid = candidate(row, sessions)
            if sid is None and only_closings:
                sid = own_id(row, sessions)
                sessions[sid] = []
            if sid is None:
                left.append(row)
                continue
            sessions[sid].append(row)
            sessions[sid].sort(key=lambda r: str(r.get('at')))
            joined[sid] = joined.get(sid, 0) + 1
        loose = left
    return sessions, joined, loose


def first_pass(rows, gate):
    """The first line of a gate in the session, when it is the first pass on the delivery itself."""
    for row in rows:
        data = data_of(row)
        if row['type'] == 'gate.scored' and data.get('gate') == gate and not data.get('delta'):
            return data if data.get('pass', 1) == 1 else None
    return None


def trace_of(sid, rows, joined, variant, log_name):
    closing = closings(rows)[-1]
    told = data_of(closing)
    trace = {'trace': FORMAT, 'session': sid, 'date': day(closing)}
    task = closing.get('item') or next((r['item'] for r in rows if r.get('item') and r['type'].endswith(('.started', '.taken'))), None)
    for key, value in (('project', project_of(rows)), ('task', task), ('kind', told.get('kind')), ('variant', variant),
                       ('harness', closing.get('harness')), ('outcome', told.get('outcome'))):
        if value:
            trace[key] = value
    checks = dict((name, CHECK_HELD[status]) for name, status in sorted((told.get('checks') or {}).items())
                  if status in CHECK_HELD)
    if checks:
        trace['checks'] = checks
    gates = {}
    for gate, field in GATE_FIELDS:
        first = first_pass(rows, gate)
        if first and 'score' in first:
            gates[field] = first['score']
        if first and gate == 'adversarial' and 'high' in first:
            gates['g2_high'] = first['high']
    if gates:
        trace['gates'] = gates
    passes = [data_of(r) for r in rows if r['type'] == 'gate.scored']
    gos = [data_of(r) for r in rows if r['type'] == 'go.given']
    if passes or gos:
        trace['rework'] = (sum(1 for p in passes if p.get('passed') is False)
                           + sum(max(0, g.get('presented', 1) - 1) for g in gos))
    claims = [data_of(r) for r in rows if r['type'] == 'claim.recorded']
    if claims:
        trace['corrections'] = sum(1 for c in claims if c.get('type') == 'correction')
    minutes = [data_of(r)['minutes'] for r in rows
               if r['type'] in RELEASES and 'minutes' in data_of(r) and not data_of(r).get('pruned')]
    if minutes:
        trace['cost'] = {'minutes': sum(minutes)}
    trace['lines'] = len(rows)
    if joined:
        trace['joined'] = joined
    sources = [log_name]
    for row in rows:
        if row.get('source') and row['source'] not in sources:
            sources.append(row['source'])
    trace['sources'] = sources[:MAX_SOURCES]
    return trace


def absent(trace):
    out = [key for key in MAY_BE_ABSENT if key not in trace]
    if 'cost' in trace and 'tokens' not in trace['cost']:
        out.append('cost.tokens')
    return out


def traced(path):
    """The sessions that already have a trace line in the file."""
    done = set()
    if not os.path.isfile(path):
        return done
    with open(path, encoding='utf-8') as f:
        for line in f:
            try:
                obj = json.loads(line)
            except ValueError:
                continue
            if isinstance(obj, dict) and obj.get('session') and 'late' not in obj:
                done.add(obj['session'])
    return done


def main(argv=None):
    if hasattr(sys.stdout, 'reconfigure'):
        try:
            sys.stdout.reconfigure(encoding='utf-8')
        except (ValueError, OSError):
            pass
    ap = argparse.ArgumentParser(description='One trace line per closed session, added up from the event log.')
    ap.add_argument('log', help='the case\'s event log')
    ap.add_argument('--out', help='the traces file (default: %s beside the log)' % OUT_NAME)
    ap.add_argument('--variant', help='the variant the traced sessions ran under (baseline, a candidate\'s id)')
    ap.add_argument('--session', action='append', metavar='ID', help='trace only this session (repeatable)')
    ap.add_argument('--redo', action='store_true', help='trace again a session that already has its line')
    ap.add_argument('--dry-run', action='store_true', help='print the lines, write nothing')
    args = ap.parse_args(argv)
    if not os.path.isfile(args.log):
        print('%s: not found' % args.log)
        return 2
    out = args.out or os.path.join(os.path.dirname(os.path.abspath(args.log)), OUT_NAME)
    rows, wrong = load(args.log)
    sessions, joined, loose = sessions_of(rows)
    done = traced(out)
    wanted = set(args.session or [])
    written = already = still_open = 0
    for sid in sorted(wanted - set(sessions)):
        print('%s: no line of the log carries this session' % sid)
    for sid, lines in sessions.items():
        if wanted and sid not in wanted:
            continue
        if not closings(lines):
            still_open += 1
            continue
        if sid in done and not args.redo:
            already += 1
            continue
        trace = trace_of(sid, lines, joined.get(sid, 0), args.variant, os.path.basename(args.log))
        if sid in done:
            trace['supersedes'] = True
        if args.dry_run:
            print(json.dumps(trace, ensure_ascii=True, separators=(', ', ': ')))
        else:
            try:
                events.append(out, trace, what='the traces file')
            except ValueError as exc:
                print('REFUSED: %s' % exc)
                return 2
            except OSError as exc:
                print('cannot write %s: %s' % (out, exc))
                return 2
        written += 1
        gone = absent(trace)
        print('%s: %d line(s)%s' % (sid, trace['lines'], ' - absent: ' + ', '.join(gone) if gone else ''))
    print('traces: %d %s, %d already there, %d session(s) with no closing, %d line(s) in no session, '
          '%d wrong line(s) skipped' % (written, 'would be written' if args.dry_run else 'written', already,
                                         still_open, len(loose), wrong))
    if not args.dry_run and written:
        print('file: %s' % out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
