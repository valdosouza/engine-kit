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
  python events.py types

  emit    appends one event. A value of --data is read as JSON when it parses (3, true,
          [1,2]) and as text otherwise; a value of --text is always text (a line named
          2.1 stays "2.1"). Refused: an unknown type (a case's own types start
          with "x."), a text longer than 80 characters or with a line break, a nested
          object deeper than one level - the log carries counts and pointers, no content
  check   reads every line: the envelope, the type, the data. Prints the counts per type
          and the sessions; exit 1 when a line is wrong
  types   the known types, who writes each and whether its writer is built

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
    'browser.verified': ('runtime/browser', 'designed'),
    'guard.fired': ('runtime/guards', 'designed'),
    'encoding.repaired': ('runtime/guards/codepage.py', 'designed'),
    'session.closed': ('runtime/close/close.py', 'built'),
    'claim.recorded': ('runtime/memory_index.py', 'designed'),
    'card.read': ('the session, by `emit`: the independent reader of change-gate', 'designed'),
    'go.given': ('the session, by `emit`: the yes of change-gate', 'designed'),
    'gate.scored': ('the session, by `emit`: delivery-gates', 'designed'),
    'decision.answered': ('the session, by `emit`: decision-rounds', 'designed'),
}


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


def emit(path, kind, **fields):
    """Append one event to `path`; returns the event. Raises ValueError on a refusal, OSError on a write."""
    full = os.path.abspath(path)
    here, kit = os.path.normcase(full), os.path.normcase(KIT_ROOT)
    if here == kit or here.startswith(kit + os.sep):
        raise ValueError('the event log is a file of the case: never inside the kit (%s)' % KIT_ROOT)
    obj = build(path, kind, **fields)
    wrong = problems_of(obj)
    if wrong:
        raise ValueError('; '.join(wrong))
    folder = os.path.dirname(full)
    if folder:
        os.makedirs(folder, exist_ok=True)
    line = (json.dumps(obj, ensure_ascii=True, separators=(', ', ': ')) + NL).encode('ascii')
    handle = os.open(full, os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, 'O_BINARY', 0))
    try:
        os.write(handle, line)          # one write per event, so that two sessions do not interleave a line
    finally:
        os.close(handle)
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
    for kind, (writer, state) in TYPES.items():
        print('%-24s %-9s %s' % (kind, state, writer))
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
    sub.add_parser('types', help='the known event types')
    args = ap.parse_args(argv)
    if args.cmd is None:
        ap.print_usage()
        return 2
    return {'emit': cmd_emit, 'check': cmd_check, 'types': cmd_types}[args.cmd](args)


if __name__ == '__main__':
    sys.exit(main())
