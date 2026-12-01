#!/usr/bin/env python3
"""events.py - the event log of a case (engine-kit runtime, events, T146).

One JSON line per fact, appended by the tool that measured it at the moment it happened:
a step started from the execution queue, an impediment resolved, a card read by the
independent reader. The file belongs to the case (for example <kb>/_EVAL/events.jsonl) and
is what a trace per session, an estimate calibration or a feedback pass is built from -
without anybody parsing prose.

Usage:
  python events.py emit  <file> <type> [--session S] [--project P] [--item I] [--tool T]
                         [--source PATH] [--data key=value ...] [--text key=value ...] [--at ISO]
  python events.py check <file>
  python events.py types [<type>]

  emit    appends one event. A value of --data is read as JSON when it parses (3, true,
          [1,2]) and as text otherwise; a value of --text is always text (a line named
          2.1 stays "2.1"). Refused: an unknown type (a case's own types start
          with "x."), a text longer than 80 characters or with a line break, a nested
          object deeper than one level - the log carries counts and pointers, no content.
          The four lines a session types (card.read, go.given, gate.scored,
          decision.answered) also have their data checked: a name outside the type's
          list or a value of another kind is refused
  check   reads every line: the envelope, the type, the data. Prints the counts per type
          and the sessions; exit 1 when a line is wrong
  types   the known types, who writes each and whether its writer is built; with a type,
          the data of that type when a session types it

Rules of the file: append-only (a wrong line is corrected by a new line with
"supersedes": true in its data); a value that was not measured is left out; never inside
the kit's own folder.

As a module: emit(path, type, ...) raises on a refusal; try_emit(...) never raises - it
prints one line and returns False, so a tool that records an event never fails because
of the log.

Exit codes: 0 done; 1 a wrong line (check) or a refused event (emit); 2 usage.

Python 3.8+, standard library only; runs under `python -I`.
"""

import argparse
import datetime
import json
import os
import re
import sys

FORMAT = 1
NL = chr(10)
MAX_TEXT = 80
MAX_SOURCE = 240
MAX_LIST = 32
HERE = os.path.dirname(os.path.abspath(__file__))
KIT_ROOT = os.path.dirname(os.path.dirname(HERE))
HARNESS_FILE = 'harness.txt'
RE_TYPE = re.compile('^[a-z][a-z_]*([.][a-z][a-z_]*)+$')
FIELDS = ('event', 'at', 'type', 'session', 'project', 'item', 'harness', 'tool', 'data', 'source')

# type -> (who writes it, 'built' when its writer exists in the kit, 'designed' when it does not yet)
TYPES = {
    'step.started': ('runtime/portfolio/exec_queue.py --start', 'built'),
    'step.checked': ('runtime/portfolio/exec_queue.py --check', 'built'),
    'step.released': ('runtime/portfolio/exec_queue.py --release', 'built'),
    'decision.started': ('runtime/portfolio/decision_queue.py --start', 'built'),
    'decision.checked': ('runtime/portfolio/decision_queue.py --check', 'built'),
    'decision.released': ('runtime/portfolio/decision_queue.py --release', 'built'),
    'impediment.taken': ('runtime/portfolio/dependency_queue.py --start', 'built'),
    'impediment.checked': ('runtime/portfolio/dependency_queue.py --check', 'built'),
    'impediment.released': ('runtime/portfolio/dependency_queue.py --release', 'built'),
    'step.rung_changed': ('runtime/portfolio/tree_events.py, a measure against the one before', 'built'),
    'step.done': ('runtime/portfolio/tree_events.py, a measure against the one before', 'built'),
    'impediment.opened': ('runtime/portfolio/tree_events.py, a measure against the one before', 'built'),
    'impediment.resolved': ('runtime/portfolio/tree_events.py, a measure against the one before', 'built'),
    'finding.recorded': ('runtime/portfolio/tree_events.py, a measure against the one before', 'built'),
    'change_request.opened': ('runtime/portfolio/tree_events.py, a measure against the one before', 'built'),
    'suite.ran': ('runtime/testing/suite.py run', 'built'),
    'build.ran': ('runtime/build/build.ps1', 'built'),
    'browser.verified': ('runtime/browser/run.mjs', 'built'),
    'guard.fired': ('runtime/guards/hook.ps1; runtime/guards/codepage.py', 'built'),
    'encoding.repaired': ('runtime/guards/codepage.py repair', 'built'),
    'session.closed': ('runtime/close/close.py', 'built'),
    'claim.recorded': ('runtime/memory_index.py build, a build against the one before', 'built'),
    'card.read': ('the session, by `emit`: the independent reader of change-gate', 'built'),
    'go.given': ('the session, by `emit`: the go of change-gate', 'built'),
    'gate.scored': ('the session, by `emit`: a pass of delivery-gates', 'built'),
    'decision.answered': ('the session, by `emit`: an answer recorded by decision-rounds', 'built'),
}

# Four facts happen in the conversation and pass through no script: a session types them. Nothing can check
# the numbers it types, so the writer checks what it can - the names of the data and the kind of each value.
# type -> ((key, kind, meaning), ...). Kinds: count (a whole number, 0 or more), number (0 or more), share
# (0 to 1), flag (true or false), text, or the tuple of the values a choice takes.
SESSION_DATA = {
    'card.read': (
        ('reading', 'count', '1 for the first reading of the card, 2 when it was read again'),
        ('findings', 'count', 'the findings the reader returned'),
        ('coverage', 'count', 'findings of item 1, coverage'),
        ('decisions', 'count', 'findings of item 2, decisions'),
        ('prerequisites', 'count', 'findings of item 3, real prerequisites'),
        ('collisions', 'count', 'findings of item 4, collisions'),
        ('runnable_test', 'count', 'findings of item 5, a test someone else can run'),
        ('gaps', 'count', 'findings of item 6, gaps'),
        ('fix', 'count', 'findings of class fix'),
        ('suggest', 'count', 'findings of class suggest'),
        ('ask', 'count', 'findings of class ask'),
        ('accepted', 'count', 'findings that held when checked at their source'),
        ('refused', 'count', 'findings that did not hold, and suggestions refused'),
        ('blockers', 'count', 'findings that became a blocker'),
        ('minutes', 'number', 'how long the reading took'),
        ('tokens', 'count', 'what the reading cost, when the harness reports it'),
    ),
    'go.given': (
        ('mode', ('plan', 'spec', 'test-first', 'card'), 'the artifact the go approves'),
        ('hours', 'number', 'from the artifact presented to the go'),
        ('presented', 'count', 'times the artifact went to the gate, this one included'),
        ('in_round', 'flag', 'the go was asked on a line of a decision round'),
        ('in_batch', 'flag', 'the step was in the batch the owner had approved: no yes of its own'),
    ),
    'gate.scored': (
        ('gate', ('socratic', 'adversarial', 'walk'), 'which gate'),
        ('pass', 'count', '1 for the first pass on this delivery or delta, 2 for the re-score ...'),
        ('score', 'share', 'the score of the pass'),
        ('threshold', 'share', 'the score the gate asks'),
        ('passed', 'flag', 'the verdict of the pass'),
        ('findings', 'count', 'open points, findings or walk observations'),
        ('high', 'count', 'HIGH and CRITICAL findings'),
        ('to_owner', 'count', 'points that became a numbered question'),
        ('probes', 'count', 'probes the pass left'),
        ('delta', 'flag', 'the pass ran on a later delta, not on the delivery'),
    ),
    'decision.answered': (
        ('question', 'text', 'the id of the question'),
        ('decision', 'text', 'the id of the decision it became'),
        ('round', 'count', 'the number of the round'),
        ('options', 'count', 'the options the question offered'),
        ('recommended', 'flag', 'the owner took the recommended option (false: a divergence)'),
        ('days', 'number', 'from the question asked to the answer'),
        ('assumption', ('ratified', 'overturned'), 'when the work had gone on as an assumption'),
        ('reserved', 'flag', 'a question reserved for the owner, never assumed'),
        ('by_round', 'flag', 'answered by one sentence for the whole round, not by its own id'),
    ),
}
SESSION_NEEDS = {'go.given': ('mode',), 'gate.scored': ('gate',)}  # what such a line cannot go without
ANY_DATA = (('supersedes', 'flag', 'this line corrects an earlier one'),
            ('rebuilt', 'flag', 'written afterwards from the records, not when the fact happened'))
KIND_WORDS = {'count': 'a whole number, 0 or more', 'number': 'a number, 0 or more', 'share': 'a number from 0 to 1',
              'flag': 'true or false', 'text': 'a short text'}


def now():
    return datetime.datetime.now().replace(microsecond=0)


def kit_version():
    try:
        with open(os.path.join(KIT_ROOT, '.claude-plugin', 'plugin.json'), encoding='utf-8') as f:
            return json.load(f).get('version')
    except (OSError, ValueError):
        return None


def harness_of(path):
    """The harness in force: the kit's version and, when the case keeps one line in `harness.txt`
    beside the log (the revision of its own rules), that line. None when neither is known."""
    parts = []
    version = kit_version()
    if version:
        parts.append('kit %s' % version)
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(path)), HARNESS_FILE), encoding='utf-8') as f:
            line = f.readline().strip()
        if line:
            parts.append(line[:MAX_TEXT])
    except OSError:
        pass
    return ' + '.join(parts) or None


def session_id(*parts):
    """A session's id: the minute it started and what it works on (`2026-03-20T1042-acme-api-ORD.E2.P3`)."""
    return '-'.join([now().strftime('%Y-%m-%dT%H%M')] + [str(p).replace(':', '-') for p in parts if p])


def minutes_since(text):
    """Whole minutes from a `YYYY-MM-DD HH:MM` text to now; None when the text is not one."""
    try:
        start = datetime.datetime.strptime(str(text), '%Y-%m-%d %H:%M')
    except ValueError:
        return None
    return max(0, int((now() - start).total_seconds() // 60))


def days_between(first, last):
    """Whole days between two `YYYY-MM-DD` texts (only the first ten characters are read); None when unreadable."""
    try:
        a = datetime.date.fromisoformat(str(first)[:10])
        b = datetime.date.fromisoformat(str(last)[:10])
    except ValueError:
        return None
    return (b - a).days


def _scalar(value, where):
    if value is None or isinstance(value, (bool, int, float)):
        return
    if isinstance(value, str):
        if len(value) > MAX_TEXT or NL in value or chr(13) in value:
            raise ValueError('%s: a text of the log has one line and at most %d characters - record a count or a '
                             'pointer, not content' % (where, MAX_TEXT))
        return
    raise ValueError('%s: %s is not a number, a boolean or a short text' % (where, type(value).__name__))


def _value(value, where, depth=0):
    if isinstance(value, (list, tuple)):
        if len(value) > MAX_LIST:
            raise ValueError('%s: a list of the log has at most %d values' % (where, MAX_LIST))
        for v in value:
            _scalar(v, where)
    elif isinstance(value, dict):
        if depth:
            raise ValueError('%s: an object inside an object - one level only' % where)
        for k, v in value.items():
            _value(v, '%s.%s' % (where, k), depth + 1)
    else:
        _scalar(value, where)


def kind_text(kind):
    return 'one of ' + ', '.join(kind) if isinstance(kind, tuple) else KIND_WORDS[kind]


def _is_kind(value, kind):
    if isinstance(kind, tuple):
        return isinstance(value, str) and value in kind
    if kind == 'flag':
        return isinstance(value, bool)
    if kind == 'text':
        return isinstance(value, str)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
        return False
    if kind == 'count':
        return isinstance(value, int)
    return value <= 1 if kind == 'share' else True


def session_problems(kind, data):
    """What is wrong with the data of a line a session types (SESSION_DATA): a name outside the type's list,
    a value of another kind, a field the line cannot go without."""
    shape = dict((key, k) for key, k, _ in SESSION_DATA[kind] + ANY_DATA)
    out = []
    for key, value in data.items():
        if key not in shape:
            out.append('data.%s: not a field of %s (`types %s` lists them)' % (key, kind, kind))
        elif not _is_kind(value, shape[key]):
            out.append('data.%s: %s' % (key, kind_text(shape[key])))
    for key in SESSION_NEEDS.get(kind, ()):
        if key not in data:
            out.append('%s needs data.%s' % (kind, key))
    return out


def problems_of(obj):
    """What is wrong with one event: [] when it is well formed."""
    out = []
    if not isinstance(obj, dict):
        return ['not an object']
    if obj.get('event') != FORMAT:
        out.append('"event" must be %d' % FORMAT)
    kind = obj.get('type')
    if not isinstance(kind, str) or not RE_TYPE.match(kind):
        out.append('"type" must look like area.fact')
    elif kind not in TYPES and not kind.startswith('x.'):
        out.append('unknown type "%s" (a case\'s own types start with "x.")' % kind)
    try:
        datetime.datetime.fromisoformat(str(obj.get('at')))
    except ValueError:
        out.append('"at" must be an ISO date and time')
    for key in obj:
        if key not in FIELDS:
            out.append('unknown field "%s"' % key)
    for key in ('session', 'project', 'item', 'harness', 'tool'):
        if key in obj:
            try:
                _scalar(obj[key], key)
                if not isinstance(obj[key], str):
                    out.append('"%s" must be a text' % key)
            except ValueError as exc:
                out.append(str(exc))
    if 'source' in obj and (not isinstance(obj['source'], str) or len(obj['source']) > MAX_SOURCE or NL in obj['source']):
        out.append('"source" must be one path of at most %d characters' % MAX_SOURCE)
    data = obj.get('data', {})
    if not isinstance(data, dict):
        out.append('"data" must be an object')
    else:
        try:
            for k, v in data.items():
                _value(v, 'data.%s' % k)
        except ValueError as exc:
            out.append(str(exc))
        if kind in SESSION_DATA:
            out.extend(session_problems(kind, data))
    return out


def build(path, kind, session=None, project=None, item=None, tool=None, data=None, source=None, at=None, harness=None):
    """One event as a dict, in the envelope's order; a field with no value is left out."""
    obj = {'event': FORMAT, 'at': at or now().isoformat(), 'type': kind}
    harness = harness if harness is not None else harness_of(path)
    for key, value in (('session', session), ('project', project), ('item', item), ('harness', harness), ('tool', tool)):
        if value:
            obj[key] = str(value)
    obj['data'] = dict((k, v) for k, v in (data or {}).items() if v is not None)
    if source:
        obj['source'] = str(source).replace(chr(92), '/')
    return obj


def append(path, obj, what='the event log'):
    """Append one JSON line to a file of the case (the event log, the traces). Raises ValueError for a place
    inside the kit, OSError on a write."""
    full = os.path.abspath(path)
    here, kit = os.path.normcase(full), os.path.normcase(KIT_ROOT)
    if here == kit or here.startswith(kit + os.sep):
        raise ValueError('%s is a file of the case: never inside the kit (%s)' % (what, KIT_ROOT))
    folder = os.path.dirname(full)
    if folder:
        os.makedirs(folder, exist_ok=True)
    line = (json.dumps(obj, ensure_ascii=True, separators=(', ', ': ')) + NL).encode('ascii')
    handle = os.open(full, os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, 'O_BINARY', 0))
    try:
        os.write(handle, line)          # one write per line, so that two sessions do not interleave one
    finally:
        os.close(handle)


def emit(path, kind, **fields):
    """Append one event to `path`; returns the event. Raises ValueError on a refusal, OSError on a write."""
    obj = build(path, kind, **fields)
    wrong = problems_of(obj)
    if wrong:
        raise ValueError('; '.join(wrong))
    append(path, obj)
    return obj


def try_emit(path, kind, **fields):
    """emit() for a tool whose own work must not fail because of the log: False and one printed line on any error."""
    if not path:
        return False
    try:
        emit(path, kind, **fields)
        return True
    except (ValueError, OSError) as exc:
        print('events: %s not recorded - %s' % (kind, exc))
        return False


def read(path):
    """Yield (line number, event or None, problems) for every non-empty line of the log."""
    with open(path, encoding='utf-8') as f:
        for n, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except ValueError:
                yield n, None, ['not JSON']
                continue
            yield n, obj, problems_of(obj)


def parse_data(pairs, texts=None):
    data = {}
    for pair in pairs or []:
        if '=' not in pair:
            raise ValueError('--data takes key=value, got "%s"' % pair)
        key, text = pair.split('=', 1)
        try:
            data[key.strip()] = json.loads(text)
        except ValueError:
            data[key.strip()] = text
    for pair in texts or []:
        if '=' not in pair:
            raise ValueError('--text takes key=value, got "%s"' % pair)
        key, text = pair.split('=', 1)
        data[key.strip()] = text
    return data


def cmd_emit(args):
    try:
        obj = emit(args.file, args.type, session=args.session, project=args.project, item=args.item,
                   tool=args.tool or 'emit', data=parse_data(args.data, args.text), source=args.source, at=args.at)
    except ValueError as exc:
        print('REFUSED: %s' % exc)
        return 1
    except OSError as exc:
        print('cannot write %s: %s' % (args.file, exc))
        return 2
    print('recorded: %s%s' % (obj['type'], ' (%s)' % obj['session'] if obj.get('session') else ''))
    return 0


def cmd_check(args):
    if not os.path.isfile(args.file):
        print('%s: not found' % args.file)
        return 2
    counts, sessions, bad, total = {}, set(), 0, 0
    for n, obj, wrong in read(args.file):
        total += 1
        if wrong:
            bad += 1
            print('line %d: %s' % (n, '; '.join(wrong)))
            continue
        counts[obj['type']] = counts.get(obj['type'], 0) + 1
        if obj.get('session'):
            sessions.add(obj['session'])
    for kind in sorted(counts):
        print('%6d  %s' % (counts[kind], kind))
    print('%d event(s), %d session(s), %d wrong line(s)' % (total, len(sessions), bad))
    return 1 if bad else 0


def cmd_types(args):
    if not args.name:
        for kind, (writer, state) in TYPES.items():
            print('%-24s %-9s %s' % (kind, state, writer))
        return 0
    if args.name not in TYPES:
        print('unknown type "%s" (a case\'s own types start with "x.")' % args.name)
        return 1
    print('%s - %s - %s' % ((args.name,) + TYPES[args.name][::-1]))
    if args.name not in SESSION_DATA:
        print('Its data is written by the tool, not typed.')
        return 0
    needs = SESSION_NEEDS.get(args.name, ())
    print('Data (each only when it was measured%s):' % ('; always: ' + ', '.join(needs) if needs else ''))
    for key, kind, meaning in SESSION_DATA[args.name] + ANY_DATA:
        print('  %-14s %-44s %s' % (key, kind_text(kind), meaning))
    return 0


def main(argv=None):
    if hasattr(sys.stdout, 'reconfigure'):
        try:
            sys.stdout.reconfigure(encoding='utf-8')
        except (ValueError, OSError):
            pass
    ap = argparse.ArgumentParser(description='Append to, and check, the event log of a case.')
    sub = ap.add_subparsers(dest='cmd')
    p = sub.add_parser('emit', help='append one event')
    p.add_argument('file')
    p.add_argument('type')
    p.add_argument('--session')
    p.add_argument('--project')
    p.add_argument('--item')
    p.add_argument('--tool', help='who records it (default "emit")')
    p.add_argument('--source', help='the record the fact was taken from: a path of the case')
    p.add_argument('--data', action='append', metavar='KEY=VALUE', help='one number, boolean, short text or list')
    p.add_argument('--text', action='append', metavar='KEY=VALUE', help='one short text, never read as a number')
    p.add_argument('--at', help='ISO date and time (default: now)')
    p = sub.add_parser('check', help='read every line and count the events per type')
    p.add_argument('file')
    p = sub.add_parser('types', help='the known event types; with a type, its data')
    p.add_argument('name', nargs='?', help='one type: who writes it and, for a line a session types, its data')
    args = ap.parse_args(argv)
    if args.cmd is None:
        ap.print_usage()
        return 2
    return {'emit': cmd_emit, 'check': cmd_check, 'types': cmd_types}[args.cmd](args)


if __name__ == '__main__':
    sys.exit(main())
