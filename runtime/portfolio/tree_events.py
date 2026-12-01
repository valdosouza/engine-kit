#!/usr/bin/env python3
"""tree_events.py - what changed between two measures of the trees, as events (engine-kit runtime, T146).

The tree is the truth of a portfolio, and nobody types a state in it. So the facts of the
work - a step that climbed a rung, a step done, an impediment opened or resolved, a finding,
a change request - are read off the difference between the measure of now and the measure
before, whoever did the work and from whichever session. Every measure taken with --events
(the checker, the board, a queue) passes here.

  the state    <the log's folder>/tree-state.json: per project, each step's rung and done
               flag, the progress lines seen and the change requests seen
  first time   a project that is not in the state yet is only written to it: no event (a
               tree adopted today did not happen today)
  two at once  the comparison runs under a lock file created exclusively; a measure that
               finds it taken records nothing and leaves the state alone - the next one
               sees the same difference

The events (runtime/events, counts and ids only - never the text of a line):

  step.rung_changed      from, to, to_name
  step.done              estimate, real_days, start, end, late, impediments, findings
  impediment.opened      date, holds (open steps it holds), no_address
  impediment.resolved    date, days_open
  finding.recorded       date, rung (of its step)
  change_request.opened  id, decided

A progress line is recognised by its item, its type, its date and its order among the lines
that share the three - not by its text, so correcting a typo records nothing.

No command line of its own: `check_tree.py --events FILE` and the tools of queue_common
call record(). Python 3.8+, standard library only; runs under `python -I`.
"""

import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
EVENTS_DIR = os.path.join(os.path.dirname(HERE), 'events')
if EVENTS_DIR not in sys.path:
    sys.path.insert(0, EVENTS_DIR)

import events as event_log  # noqa: E402

STATE = 1
STATE_FILE = 'tree-state.json'
LOCK_FILE = 'tree-state.lock'
STALE_SECONDS = 60
TOOL = 'check_tree'
LINE_TYPES = {'impediment': 'impediment.opened', 'resolved': 'impediment.resolved', 'finding': 'finding.recorded'}


def step_of(item_id):
    parts = (item_id or '').split('.')
    return '.'.join(parts[:3]) if len(parts) >= 3 else item_id


def line_keys(progress):
    """[(key, line)]: item|type|date|order among the lines that share the three."""
    seen, out = {}, []
    for pr in progress or []:
        base = '%s|%s|%s' % (pr.get('item') or '', pr.get('type') or '', pr.get('date') or '')
        seen[base] = seen.get(base, 0) + 1
        out.append(('%s|%d' % (base, seen[base]), pr))
    return out


def snapshot(data):
    projects = {}
    for pn, P in data['projects'].items():
        steps = dict((sid, {'rung': it.get('rung'), 'done': bool(it.get('done'))})
                     for sid, it in P['items'].items() if it.get('kind') == 'step' and 'rung' in it)
        projects[pn] = {'steps': steps, 'lines': [k for k, _ in line_keys(P.get('progress'))],
                        'crs': [str(c.get('cr')) for c in P.get('change_requests') or [] if c.get('cr')]}
    return {'state': STATE, 'measured': data.get('today'), 'projects': projects}


def compare(before, data):
    """The events between a saved state and a measure: [(type, project, item, data)], in the trees' order."""
    out = []
    for pn, P in data['projects'].items():
        old = (before.get('projects') or {}).get(pn)
        if old is None:                 # a project the state has never seen: adopted, not lived
            continue
        steps = dict((sid, it) for sid, it in P['items'].items() if it.get('kind') == 'step' and 'rung' in it)
        progress = P.get('progress') or []
        for sid, it in steps.items():
            was = (old.get('steps') or {}).get(sid)
            if was is None:
                continue
            if it.get('rung') != was.get('rung'):
                out.append(('step.rung_changed', pn, sid,
                            {'from': was.get('rung'), 'to': it.get('rung'), 'to_name': it.get('rung_name')}))
            if it.get('done') and not was.get('done'):
                mine = [pr for pr in progress if step_of(pr.get('item')) == sid]
                out.append(('step.done', pn, sid,
                            {'estimate': it.get('estimate'), 'real_days': it.get('real_days'), 'start': it.get('start'),
                             'end': it.get('end'), 'late': it.get('late'),
                             'impediments': sum(1 for pr in mine if pr['type'] == 'impediment'),
                             'findings': sum(1 for pr in mine if pr['type'] == 'finding')}))
        known = set(old.get('lines') or [])
        for key, pr in line_keys(progress):
            kind = LINE_TYPES.get(pr.get('type'))
            if kind is None or key in known:
                continue
            item, date = pr.get('item'), pr.get('date')
            if kind == 'impediment.opened':
                holds = sum(1 for it in steps.values() if not it.get('done')
                            and any(c.get('item') == item and c.get('what') == pr.get('what') for c in it.get('impeded_by') or []))
                marked = [c.get('no_address') for it in steps.values() for c in it.get('impeded_by') or []
                          if c.get('item') == item and c.get('what') == pr.get('what')]
                more = {'holds': holds, 'no_address': bool(marked and marked[0])}
            elif kind == 'impediment.resolved':
                opened = [p['date'] for p in progress if p.get('item') == item and p.get('type') == 'impediment'
                          and p.get('date') and (not date or p['date'] <= date)]
                more = {'days_open': event_log.days_between(max(opened), date) if opened and date else None}
            else:
                more = {'rung': (steps.get(step_of(item)) or {}).get('rung')}
            out.append((kind, pn, item, dict(date=date, **more)))
        seen = set(old.get('crs') or [])
        for c in P.get('change_requests') or []:
            cr = str(c.get('cr') or '')
            if cr and cr not in seen:
                decision = (c.get('decision') or '').strip()
                out.append(('change_request.opened', pn, None, {'id': cr[:40], 'decided': decision not in ('', '-')}))
    return out


def _take(lock):
    try:
        os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
        return True
    except FileExistsError:
        try:
            if time.time() - os.path.getmtime(lock) > STALE_SECONDS:     # a measure that died holding it
                os.remove(lock)
                return _take(lock)
        except OSError:
            pass
        return False
    except OSError:
        return False


def record(data, events_path, session_for=None, state_path=None, data_dir=None):
    """Compare `data` (the checker's measure, as plain JSON values) with the saved state, append the events
    and save the new state. Returns (events written, a one-line note). Never raises: a log or a state that
    cannot be written costs the note."""
    if not events_path:
        return 0, ''
    folder = os.path.dirname(os.path.abspath(events_path))
    state_path = state_path or os.path.join(folder, STATE_FILE)
    lock = os.path.join(folder, LOCK_FILE)
    try:
        os.makedirs(folder, exist_ok=True)
    except OSError as exc:
        return 0, 'events: the tree was not compared - %s' % exc
    if not _take(lock):
        return 0, 'events: another measure is comparing the trees now - nothing recorded by this one'
    try:
        try:
            with open(state_path, encoding='utf-8') as f:
                before = json.load(f)
            if not isinstance(before, dict) or before.get('state') != STATE:
                before = {}
        except (OSError, ValueError):
            before = {}
        written = 0
        for kind, proj, item, more in compare(before, data):
            session = session_for(proj, item, kind) if session_for else None
            source = None
            if data_dir:
                try:
                    source = os.path.relpath(os.path.join(data_dir, proj + '.md'), os.path.dirname(os.path.abspath(data_dir)))
                except ValueError:
                    source = None
            if event_log.try_emit(events_path, kind, session=session, project=proj, item=item, tool=TOOL,
                                  data=more, source=source):
                written += 1
        now = snapshot(data)
        for pn, old in (before.get('projects') or {}).items():      # a project absent from this measure keeps its state
            now['projects'].setdefault(pn, old)
        tmp = state_path + '.tmp'
        with open(tmp, 'w', encoding='utf-8', newline='') as f:
            json.dump(now, f, ensure_ascii=True, sort_keys=True)
        os.replace(tmp, state_path)
        first = not before
        return written, ('events: the trees\' state was written for the first time (%s) - no event' % STATE_FILE if first
                         else 'events: %d recorded from the trees' % written)
    except OSError as exc:
        return 0, 'events: the tree was not compared - %s' % exc
    finally:
        try:
            os.remove(lock)
        except OSError:
            pass
