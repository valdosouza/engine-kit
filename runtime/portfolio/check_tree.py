#!/usr/bin/env python3
"""check_tree.py - the work-tree checker of portfolio governance (engine-kit runtime, T117).

Reads the data folder of a portfolio - one `<project>.md` per project and `milestones.md` -
checks it against the work-tree format of the `portfolio-governance` skill
(skills/portfolio-governance/references/work-tree.md and rhythm.md) and DERIVES everything
that is never typed: the rung of every step on the six-rung ladder, to decide, impeded,
stopped, waiting, ready to start, start, end, days open, late, velocity, days left, the
forecast, and per milestone the critical path, the stock, the consumption, the coverage and
the traffic light; per project, the days since its last note (the silent-project alert).

Usage:
  python check_tree.py <data-dir> [--json] [--today YYYY-MM-DD] [--capacity N] [--notes FILE]
                       [--session-words WORDS] [--events FILE]

  <data-dir>   folder with <project>.md files and milestones.md; files starting with "_"
               (registered-only projects) are skipped
  --json       print everything (items, derived states, numbers, messages) as JSON instead
               of the readable report
  --today      the date the counts use (default: the system date)
  --capacity   estimated days of steps the whole portfolio finishes per sprint (default 15)
  --notes      the fronts' notes file, for the silent-project alert (without it, each
               project's tree "Updated" date is used, and a warning says so)
  --session-words  comma-separated words that say "another session resolves it" in an
               impediment's "Resolves" (default "session,sessions"): such an impediment must
               cite the tree item that resolves it, or it is alerted as one without an address

Exit codes: 0 no format error; 1 at least one format error (a project file, the milestones
file, or a circular dependency); 2 usage (bad date, missing folder).

Python 3.8+, standard library only; runs under `python -I`.
"""

import argparse
import datetime
import json
import os
import re
import sys

CAPACITY = 15.0
LIGHT = ((1.0, 'red'), (2.0, 'amber'))          # coverage < 1 red; < 2 amber; else green
SILENT_DAYS = {'active': 7, 'off': 30}
MILESTONES_FILE = 'milestones.md'
SESSION_WORDS = 'session,sessions'      # in a "Resolves": another session of ours resolves the impediment

# Proof types (work-tree.md section 3) and the rung each one reaches (section 4)
PROOF_KNOWLEDGE = {'decision recorded', 'document'}                                       # 2
PROOF_CODE = {'commit', 'build'}                                                          # 4
PROOF_TEST = {'unit test', 'suite', 'gate', 'external acceptance (staging)'}              # 5
PROOF_END = {'owner walk-through', 'external acceptance (production)', 'customer check'}  # 5, or the confirmed test
PROOF_AUTO_TEST = {'unit test', 'suite', 'gate'}        # with the commit, they make a code step done
PROOF_OUT = {'published'}                               # outside the ladder
PROOFS = PROOF_KNOWLEDGE | PROOF_CODE | PROOF_TEST | PROOF_END | PROOF_OUT
GATES = {'decision', 'structural', 'local', 'suspicion', 'optimisation'}
GATES_THAT_HOLD = {'decision', 'structural'}
PROGRESS_TYPES = {'started', 'partial', 'gate', 'finding', 'impediment', 'resolved', 'done', 'photo'}
RUNGS = {1: 'decision to take', 2: 'decision taken', 3: 'process known',
         4: 'code written', 5: 'code tested', 6: 'done'}
SECTIONS = ['Charter', 'Tree', 'Progress', 'Open questions', 'Future', 'Change requests']
COLUMNS = {
    'Progress': ['Date', 'Item', 'Type', 'What', 'Resolves'],
    'Open questions': ['Id', 'Question', 'Where', 'Holds', 'Deadline', 'Gate'],
    'Future': ['Id', 'Improvement', 'Origin', 'Reference to what was delivered'],
    'Change requests': ['CR', 'Finding', 'Evidence', 'Decision', 'Tree version'],
}
CHARTER_FIELDS = ['Product', 'Repository', 'Result', 'Done criterion', 'External deadline', 'Current tree',
                  'Out of scope', 'Fronts', 'People']
ITEM_FIELDS = {'subject': {'Result', 'Depends on', 'Fronts'},
               'stage': {'Depends on', 'Process'},
               'step': {'Estimate', 'Depends on', 'Process'}}

RE_SUBJECT = re.compile(r'^### ([A-Z][A-Z0-9]{0,7}) / (.+)$')
RE_STAGE = re.compile(r'^#### ([A-Z][A-Z0-9]{0,7}\.E\d+) / (.+)$')
RE_STEP = re.compile(r'^##### ([A-Z][A-Z0-9]{0,7}\.E\d+\.P\d+) / (.+)$')
RE_FIELD = re.compile(r'^- \*\*(.+?)\*\*:\s*(.*)$')
RE_HEADER = re.compile(r'^\*\*(Scope|Updated)\*\*:\s*(.*)$')
RE_TASK_ID = re.compile(r'^([A-Z][A-Z0-9]{0,7}\.E\d+\.P\d+)\.T\d+$')
RE_ESTIMATE = re.compile(r'^(\d+)(?:-(\d+))?$')
RE_DATE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
RE_REF = re.compile(r'^(?:([a-z][a-z0-9-]+):)?([A-Z][A-Z0-9]{0,7}(?:\.E\d+(?:\.P\d+(?:\.T\d+)?)?)?)$')
RE_MILESTONE = re.compile(r'^## ((?:M|D)\d+) / (.+)$')
RE_SLICE = re.compile(r'^(\d+)\s*%(?:\s+until\s+(\d{4}-\d{2}-\d{2}))?$')
RE_NOTE = re.compile(r'^(\d{4}-\d{2}-\d{2}) / (.+?) / (.+?)(?: / |$)')
# a tree item cited inside free text (an impediment's "Resolves"): a stage, a step or a task, with or without its project
RE_REF_IN_TEXT = re.compile(r'(?:\b([a-z][a-z0-9-]+):)?\b([A-Z][A-Z0-9]{0,7}\.E\d+(?:\.P\d+(?:\.T\d+)?)?)\b')


# ---------------------------------------------------------------- helpers

def cells(line):
    s = line.strip()
    if not (s.startswith('|') and s.endswith('|') and len(s) > 1):
        return None
    return [c.strip() for c in s[1:-1].split('|')]


def is_separator(cs):
    return all(re.fullmatch(r':?-{3,}:?', c) for c in cs)


def is_empty(v):
    return v is None or v.strip() in ('', '-')


def read_date(text):
    if not RE_DATE.match(text or ''):
        return None
    try:
        return datetime.date.fromisoformat(text)
    except ValueError:
        return None


def span(lo, hi):
    return '%s' % lo if lo == hi else '%s-%s' % (lo, hi)


def days(lo, hi):
    return span(lo, hi) + (' day' if lo == hi == 1 else ' days')


def pct(n, d):
    return '%d%%' % round(100 * n / d) if d else '-'


def num(x):
    return '%.2f' % x


def parent_of(iid):
    return iid.rsplit('.', 1)[0] if '.' in iid else None


def split_list(text):
    return [] if is_empty(text) else [x.strip() for x in text.split('/') if x.strip()]


# ---------------------------------------------------------------- reading a project file

class Project:
    def __init__(self, name):
        self.name = name
        self.header = {}         # Scope, Updated
        self.charter = {}
        self.tree_version = None
        self.items = {}          # id -> dict(kind, name, fields, tasks, ...)
        self.order = []          # subject, stage and step ids in file order
        self.progress = []
        self.questions = []
        self.future = []
        self.changes = []
        self.errors = []
        self.alerts = []
        self.warnings = []

    def steps(self):
        return [i for i in self.order if self.items[i]['kind'] == 'step']

    def below(self, iid):
        """The steps under an item (the item itself for a step; its step for a task)."""
        it = self.items[iid]
        if it['kind'] == 'task':
            return [parent_of(iid)]
        if it['kind'] == 'step':
            return [iid]
        return [k for k in self.order if self.items[k]['kind'] == 'step' and k.startswith(iid + '.')]


def read_project(path, name):
    p = Project(name)
    with open(path, encoding='utf-8') as f:
        text = f.read()
    if text.startswith('\ufeff'):
        text = text[1:]
    lines = text.splitlines()
    if not lines or not re.match(r'^# %s - charter$' % re.escape(name), lines[0]):
        p.errors.append('%s.md:1: the first line must be "# %s - charter"' % (name, name))
    section = None
    current = None       # tree item being read
    seen = []
    for n, line in enumerate(lines, 1):
        where = '%s.md:%d' % (name, n)
        if line.startswith('## '):
            title = line[3:].strip()
            m = re.fullmatch(r'Tree v(\d+)', title)
            if m:
                section = 'Tree'
                p.tree_version = int(m.group(1))
            elif title in SECTIONS and title != 'Tree':
                section = title
            else:
                p.errors.append('%s: unknown section "%s"' % (where, title))
                section = None
            if section is not None and section in seen:
                p.errors.append('%s: section "%s" repeated' % (where, title))
            seen.append(section)
            current = None
            continue
        if section is None:
            m = RE_HEADER.match(line)
            if m:
                p.header[m.group(1)] = m.group(2).strip()
            continue
        if section == 'Charter':
            m = RE_FIELD.match(line)
            if m:
                p.charter[m.group(1)] = m.group(2).strip()
            continue
        if section == 'Tree':
            for rx, kind in ((RE_SUBJECT, 'subject'), (RE_STAGE, 'stage'), (RE_STEP, 'step')):
                m = rx.match(line)
                if m:
                    iid = m.group(1)
                    if iid in p.items:
                        p.errors.append('%s: duplicate id %s' % (where, iid))
                    parent = parent_of(iid)
                    if parent and parent not in p.items:
                        p.errors.append('%s: orphan id %s: its parent %s is not before it' % (where, iid, parent))
                    current = {'id': iid, 'kind': kind, 'name': m.group(2).strip(), 'fields': {}, 'tasks': [],
                               'line': n}
                    p.items[iid] = current
                    p.order.append(iid)
                    break
            else:
                if line.startswith('#'):
                    p.errors.append('%s: heading off the pattern: %s' % (where, line[:60]))
                    continue
                m = RE_FIELD.match(line)
                if m:
                    if current is None:
                        p.errors.append('%s: field "%s" outside a tree item' % (where, m.group(1)))
                        continue
                    field = m.group(1)
                    if field not in ITEM_FIELDS[current['kind']]:
                        p.errors.append('%s: field "%s" does not exist on a %s (%s)'
                                        % (where, field, current['kind'], current['id']))
                    if field in current['fields']:
                        p.errors.append('%s: field "%s" repeated on %s' % (where, field, current['id']))
                    current['fields'][field] = m.group(2).strip()
                    continue
                cs = cells(line)
                if cs is not None:
                    if current is None or current['kind'] != 'step':
                        p.errors.append('%s: table outside a step' % where)
                        continue
                    if len(cs) != 4:
                        p.errors.append('%s: the task table has 4 columns (found %d)' % (where, len(cs)))
                        continue
                    if cs[0] == 'Task' or is_separator(cs):
                        continue
                    tid, what, required, proof = cs
                    sid = current['id']
                    mt = RE_TASK_ID.match(tid)
                    if not mt or mt.group(1) != sid:
                        p.errors.append('%s: task %s is not a child of %s' % (where, tid, sid))
                    if tid in p.items:
                        p.errors.append('%s: duplicate id %s' % (where, tid))
                    if required not in PROOFS:
                        p.errors.append('%s: unknown proof type "%s"' % (where, required))
                    t = {'id': tid, 'kind': 'task', 'name': what, 'required': required, 'proof': proof,
                         'done': not is_empty(proof), 'line': n, 'step': sid}
                    p.items[tid] = t
                    current['tasks'].append(tid)
            continue
        # the four tables at the end
        cs = cells(line)
        if cs is None or is_separator(cs) or cs[0] == COLUMNS[section][0]:
            continue
        expected = len(COLUMNS[section])
        if len(cs) != expected:
            p.errors.append('%s: %s has %d columns (found %d)' % (where, section, expected, len(cs)))
            continue
        if section == 'Progress':
            date = read_date(cs[0])
            if date is None:
                p.errors.append('%s: date "%s" is not YYYY-MM-DD' % (where, cs[0]))
            if cs[2] not in PROGRESS_TYPES:
                p.errors.append('%s: unknown progress type "%s"' % (where, cs[2]))
            p.progress.append({'line': n, 'date': date, 'date_text': cs[0], 'item': cs[1], 'type': cs[2],
                               'what': cs[3], 'resolves': cs[4]})
        elif section == 'Open questions':
            if cs[5] not in GATES:
                p.errors.append('%s: unknown gate "%s"' % (where, cs[5]))
            p.questions.append({'line': n, 'id': cs[0], 'question': cs[1], 'where': cs[2], 'holds': cs[3],
                                'deadline': cs[4], 'gate': cs[5], 'project': name, 'steps': []})
        elif section == 'Future':
            p.future.append(dict(zip(['id', 'improvement', 'origin', 'reference'], cs)))
        else:
            p.changes.append(dict(zip(['cr', 'finding', 'evidence', 'decision', 'tree_version'], cs)))
    for s in SECTIONS:
        if s not in seen:
            p.errors.append('%s.md: missing section "%s"' % (name, 'Tree v<n>' if s == 'Tree' else s))
    for field in CHARTER_FIELDS:
        if field not in p.charter:
            p.warnings.append('%s.md: the Charter has no "%s" field' % (name, field))
    # the fields of each item
    for iid in p.order:
        it = p.items[iid]
        where = '%s.md:%d' % (name, it['line'])
        deps = it['fields'].get('Depends on')
        if deps is None:
            p.errors.append('%s: %s without "Depends on"' % (where, iid))
            deps = '-'
        it['deps'] = split_list(deps)
        if it['kind'] == 'stage' and 'Process' not in it['fields']:
            p.errors.append('%s: stage %s without "Process" ("-" until its design is written)' % (where, iid))
        if it['kind'] in ('stage', 'step'):
            it['process'] = None if is_empty(it['fields'].get('Process')) else it['fields']['Process']
        if it['kind'] == 'step':
            est = it['fields'].get('Estimate')
            it['est'] = None
            if not is_empty(est):
                m = RE_ESTIMATE.match(est)
                if not m:
                    p.errors.append('%s: %s with an Estimate off the format "%s": days, n or min-max' % (where, iid, est))
                else:
                    lo = int(m.group(1))
                    hi = int(m.group(2) or lo)
                    if hi < lo:
                        p.errors.append('%s: %s with an inverted Estimate "%s"' % (where, iid, est))
                        lo, hi = hi, lo
                    it['est'] = (lo, hi)
            counted = [t for t in it['tasks'] if p.items[t]['required'] not in PROOF_OUT]
            if not it['tasks']:
                p.errors.append('%s: step %s without tasks' % (where, iid))
            elif not counted:
                p.errors.append('%s: step %s only has "published" tasks, which stay outside the ladder: '
                                'nothing makes it climb' % (where, iid))
    # progress lines: the item must exist; the Item is a step or a task
    for pr in p.progress:
        if pr['item'] not in p.items:
            p.errors.append('%s.md:%d: progress line on an unknown item %s' % (name, pr['line'], pr['item']))
            pr['item'] = None
        elif p.items[pr['item']]['kind'] not in ('step', 'task'):
            p.warnings.append('%s.md:%d: progress "%s" on %s (a %s); the Item is the step or the task'
                              % (name, pr['line'], pr['type'], pr['item'], p.items[pr['item']]['kind']))
    return p


# ---------------------------------------------------------------- references and the graph

def resolve(ref, origin, projects):
    """((project, id), None) or (None, (kind, message)); kind 'error' or 'warning'."""
    m = RE_REF.match(ref)
    if not m:
        return None, ('error', 'reference off the format "%s"' % ref)
    proj = m.group(1) or origin
    iid = m.group(2)
    if proj not in projects:
        return None, ('warning', 'project "%s" has no file yet (ref %s)' % (proj, ref))
    if iid not in projects[proj].items:
        return None, ('error', 'unknown dependency: item %s does not exist in %s (ref %s)' % (iid, proj, ref))
    return (proj, iid), None


def split_words(text):
    return [w.strip().lower() for w in (text or '').split(',') if w.strip()]


def no_address(text, origin, projects, session_words):
    """An impediment's "Resolves" says another session resolves it and cites no item that exists in a tree.

    Without the item (`<project>:<ITEM>`) nothing can chain the impediment to the work that resolves it: a
    queue shows it as free, and that work may not even have a step (work-tree.md section 3)."""
    low = (text or '').lower()
    if not any(re.search(r'\b%s\b' % re.escape(w), low) for w in session_words):
        return False
    for m in RE_REF_IN_TEXT.finditer(text):
        proj = m.group(1) or origin
        if proj in projects and m.group(2) in projects[proj].items:
            return False
    return True


def build_graph(projects):
    """For each step: its resolved dependencies (at the written granularity) and the graph step -> steps."""
    graph = {}
    for name, P in projects.items():
        for sid in P.steps():
            it = P.items[sid]
            parts = sid.split('.')
            inherited = []
            # a step inherits the dependencies of its subject and its stage
            for anc in (parts[0], '.'.join(parts[:2])):
                if anc in P.items:
                    inherited += [(anc, d) for d in P.items[anc]['deps']]
            inherited += [(sid, d) for d in it['deps']]
            it['deps_res'] = []
            target = graph.setdefault((name, sid), set())
            seen = set()
            for owner, d in inherited:
                r, err = resolve(d, name, projects)
                if err:
                    (P.errors if err[0] == 'error' else P.warnings).append('%s: %s: %s' % (name, owner, err[1]))
                    continue
                if r in seen:
                    continue
                seen.add(r)
                kind = projects[r[0]].items[r[1]]['kind']
                steps = [(r[0], k) for k in projects[r[0]].below(r[1])]
                steps = [x for x in steps if x != (name, sid)]
                it['deps_res'].append({'ref': d, 'proj': r[0], 'id': r[1], 'kind': kind, 'owner': owner,
                                       'steps': steps})
                target.update(steps)
    return graph


def find_cycles(graph):
    state = {}
    cycles = []

    def visit(node, stack):
        state[node] = 1
        for v in sorted(graph.get(node, ())):
            if state.get(v) == 1:
                cycles.append(stack[stack.index(v):] + [v] if v in stack else [node, v])
            elif state.get(v) is None:
                visit(v, stack + [v])
        state[node] = 2

    sys.setrecursionlimit(max(sys.getrecursionlimit(), 10000))
    for node in sorted(graph):
        if state.get(node) is None:
            visit(node, [node])
    unique = {}
    for c in cycles:
        unique.setdefault(frozenset(c), c)
    return sorted(unique.values(), key=len)


# ---------------------------------------------------------------- the fronts' notes (silent project)

def read_notes(path, projects):
    """The last note of each project. A line reads "YYYY-MM-DD / <session> / <project> / ...";
    the note counts for every project whose file name appears in the third field (spaces read
    as hyphens, case ignored)."""
    last = {}
    with open(path, encoding='utf-8') as f:
        for line in f.read().splitlines():
            m = RE_NOTE.match(line.strip())
            if not m:
                continue
            date = read_date(m.group(1))
            if date is None:
                continue
            field = m.group(3).lower()
            field_ = field.replace(' ', '-')
            for name in projects:
                key = name.lower()
                if key in field or key in field_:
                    if name not in last or date > last[name]:
                        last[name] = date
    return last


# ---------------------------------------------------------------- milestones

def read_milestones(path, projects):
    milestones, errors = [], []
    current = None
    with open(path, encoding='utf-8') as f:
        text = f.read()
    if text.startswith('\ufeff'):
        text = text[1:]
    lines = text.splitlines()
    fn = MILESTONES_FILE
    if not lines or not lines[0].startswith('# Portfolio milestones'):
        errors.append('%s:1: the first line must be "# Portfolio milestones"' % fn)
    for n, line in enumerate(lines, 1):
        m = RE_MILESTONE.match(line)
        if m:
            current = {'id': m.group(1), 'name': m.group(2).strip(), 'items': [], 'fields': {}, 'line': n,
                       'after_window': m.group(1).startswith('D')}
            milestones.append(current)
            continue
        if line.startswith('## '):
            errors.append('%s:%d: heading off the pattern "## M<n> / <name>" (or "## D<n> / <name>" for an '
                          '"after" window): %s' % (fn, n, line[:60]))
            current = None
            continue
        mf = RE_FIELD.match(line)
        if mf and current:
            current['fields'][mf.group(1)] = mf.group(2).strip()
            continue
        cs = cells(line)
        if cs and current and not is_separator(cs) and cs[0] != 'Item':
            if len(cs) != 2:
                errors.append('%s:%d: the milestone table has 2 columns (found %d)' % (fn, n, len(cs)))
                continue
            if ':' not in cs[0]:
                errors.append('%s:%d: %s: item without a project "%s" (use <project>:<id>)' % (fn, n, current['id'], cs[0]))
                continue
            r, err = resolve(cs[0], None, projects)
            if err:
                errors.append('%s:%d: %s: %s' % (fn, n, current['id'], err[1]))
                continue
            if projects[r[0]].items[r[1]]['kind'] not in ('stage', 'step'):
                errors.append('%s:%d: %s: a milestone points at a stage or a step, not %s' % (fn, n, current['id'], cs[0]))
                continue
            current['items'].append({'ref': cs[0], 'proj': r[0], 'id': r[1], 'why': cs[1]})
    for mk in milestones:
        where = '%s:%d' % (fn, mk['line'])
        for field in ('Deadline', 'Deadline source', 'Result'):
            if field not in mk['fields']:
                errors.append('%s: %s without "%s"' % (where, mk['id'], field))
        deadline = mk['fields'].get('Deadline', '')
        mk['deadline'] = read_date(deadline)
        if mk['deadline'] is None and deadline not in ('to decide', ''):
            errors.append('%s: %s with Deadline "%s": YYYY-MM-DD or "to decide"' % (where, mk['id'], deadline))
        if not mk['items']:
            errors.append('%s: %s points at no item' % (where, mk['id']))
        for field in ('Minimum', 'Cut'):
            if not mk['after_window'] and field not in mk['fields']:
                errors.append('%s: %s without "%s" (a milestone is a date, a list, a minimum and a cut)'
                              % (where, mk['id'], field))
        mk['slice'], err = read_slice(mk['fields'].get('Slice'))
        if err:
            errors.append('%s: %s: %s' % (where, mk['id'], err))
        mk['after'] = mk['fields'].get('After')
        if mk['after_window'] and not mk['after']:
            errors.append('%s: %s is an "after" window and does not say "After" which milestone' % (where, mk['id']))
    ids = [mk['id'] for mk in milestones]
    for mk in milestones:
        if mk['after'] and mk['after'] not in ids:
            errors.append('%s:%d: %s comes after "%s", which does not exist' % (fn, mk['line'], mk['id'], mk['after']))
    return milestones, errors


def read_slice(text):
    """The milestone's slice of the sprint's tokens: "-" (none), "50%" or segments
    "30% until 2026-11-16 / 50%" - each segment holds until its date (inclusive); the last,
    without a date, from then on."""
    if is_empty(text):
        return [], None
    segs = []
    for part in [x.strip() for x in text.split('/')]:
        m = RE_SLICE.match(part)
        if not m:
            return [], 'Slice off the format "%s": "N%%" or "N%% until YYYY-MM-DD / M%%"' % text
        until = read_date(m.group(2)) if m.group(2) else None
        if m.group(2) and until is None:
            return [], 'Slice with an invalid date "%s"' % m.group(2)
        segs.append((int(m.group(1)), until))
    for a, b in zip(segs, segs[1:]):
        if a[1] is None:
            return [], 'Slice "%s": only the last segment may go without "until"' % text
        if b[1] and b[1] <= a[1]:
            return [], 'Slice "%s": the dates must grow' % text
    return segs, None


def slice_today(segs, today):
    """The slice that holds today, as a fraction, or None (no slice, or its last date is past)."""
    for share, until in segs:
        if until is None or today <= until:
            return share / 100
    return None


# ---------------------------------------------------------------- the counts

class Count:
    def __init__(self, projects, graph, milestones, today, capacity=CAPACITY, notes=None, rule_from=None,
                 session_words=None):
        self.projects = projects
        self.session_words = split_words(SESSION_WORDS) if session_words is None else session_words
        self.graph = graph
        self.milestones = milestones
        self.today = today
        self.capacity = capacity
        self.notes = notes or {}
        self.rule_from = rule_from          # code-before-process counts from this date (the starting photograph)
        self.portfolio_velocity = {'factor': None}
        self.milestones_of = {}
        self.memo_dec = {}
        self.memo_imp = {}
        self.busy = set()

    def item(self, node):
        return self.projects[node[0]].items[node[1]]

    # --- 1. what each step has on its own
    def prepare_step(self, name, sid):
        P = self.projects[name]
        it = P.items[sid]
        tasks = [P.items[t] for t in it['tasks']]
        counted = [t for t in tasks if t['required'] not in PROOF_OUT]
        proved = [t for t in counted if t['done']]
        # a code step is done with the test and the commit confirmed: no knowledge, code or automated-test task
        # left at "-" and at least one test proof recorded; a walk-through, external acceptance or customer
        # check still missing becomes a pending proof
        base = PROOF_KNOWLEDGE | PROOF_CODE | PROOF_AUTO_TEST
        has_code = any(t['required'] in PROOF_CODE | PROOF_AUTO_TEST for t in counted)
        test_and_commit = (has_code and all(t['done'] for t in counted if t['required'] in base)
                           and any(t['required'] in PROOF_TEST | PROOF_END for t in proved))
        if counted and (all(t['done'] for t in counted) or test_and_commit):
            it['proof_rung'] = 6
        elif any(t['required'] in PROOF_TEST | PROOF_END for t in proved):
            it['proof_rung'] = 5
        elif any(t['required'] in PROOF_CODE for t in proved):
            it['proof_rung'] = 4
        else:
            it['proof_rung'] = None
        it['done'] = it['proof_rung'] == 6
        it['tasks_without_proof'] = [t['id'] for t in counted if not t['done']]
        it['pending_proofs'] = it['tasks_without_proof'] if it['done'] else []
        it['pending_publication'] = it['done'] and any(t['required'] in PROOF_OUT and not t['done'] for t in tasks)
        # pending decision on the step: (a) by a task; (b) by the open questions (link_questions)
        it['decisions_missing'] = [t['id'] for t in counted if t['required'] == 'decision recorded' and not t['done']]
        it.setdefault('questions', [])
        stage = P.items.get(parent_of(sid))
        it['process_ok'] = bool(it.get('process')) or bool(stage and stage.get('process'))
        # progress lines of the step and of its tasks
        mine = [pr for pr in P.progress if pr['item'] and (pr['item'] == sid or pr['item'] in it['tasks'])]
        it['photo'] = next((pr for pr in mine if pr['type'] == 'photo'), None)
        started = [pr['date'] for pr in mine if pr['type'] == 'started' and pr['date']]
        finished = [pr['date'] for pr in mine if pr['type'] == 'done' and pr['date']]
        it['started'] = min(started) if started else None
        if finished and not it['done']:
            P.warnings.append('%s: %s: has `done` (%s) but the count does not see it done (proofs missing in %s)'
                              % (name, sid, max(finished), ', '.join(it['tasks_without_proof'])))
        it['start'] = it['photo']['date'] if it['photo'] and it['photo']['date'] else it['started']
        it['end'] = max(finished) if finished and it['done'] else None
        # open impediments: each `resolved` closes the most recent impediment of the same item
        open_ = []
        for pr in mine:
            if pr['type'] == 'impediment':
                open_.append(pr)
            elif pr['type'] == 'resolved':
                for k in range(len(open_) - 1, -1, -1):
                    if open_[k]['item'] == pr['item']:
                        del open_[k]
                        break
        # an impediment written on the stage or the subject goes down to its steps
        for pr in P.progress:
            if pr['item'] and pr['type'] == 'impediment' and P.items[pr['item']]['kind'] in ('stage', 'subject') \
                    and sid.startswith(pr['item'] + '.'):
                resolved = any(q['type'] == 'resolved' and q['item'] == pr['item'] and q['line'] > pr['line']
                               for q in P.progress)
                if not resolved:
                    open_.append(pr)
        it['impediments'] = open_ if not it['done'] else []
        for pr in it['impediments']:
            pr['no_address'] = no_address(pr['resolves'], name, self.projects, self.session_words)

    # --- 2. dependency met
    def met(self, dep):
        it = self.projects[dep['proj']].items[dep['id']]
        if dep['kind'] == 'task':
            return it['done']
        return all(self.item(s)['done'] for s in dep['steps']) if dep['steps'] else True

    def open_deps(self, node):
        """The steps `node` depends on that are not delivered yet (through an unmet dependency)."""
        out = []
        for dep in self.item(node)['deps_res']:
            if self.met(dep):
                continue
            for s in dep['steps']:
                if not self.item(s)['done'] and s not in out:
                    out.append(s)
        return out

    # --- 3. to decide, with the propagation around the step
    def to_decide(self, node):
        if node in self.memo_dec:
            return self.memo_dec[node]
        if node in self.busy:        # a cycle: already an error; does not propagate
            return False
        self.busy.add(node)
        it = self.item(node)
        if it['done']:
            r = False
            it['pending_around'] = []
        else:
            it['pending_around'] = [d for d in self.open_deps(node) if self.to_decide(d)]
            r = bool(it['decisions_missing'] or it['questions'] or it['pending_around'])
        self.busy.discard(node)
        self.memo_dec[node] = r
        return r

    # --- 4. impeded, folded up through the dependencies
    def impeded(self, node):
        if node in self.memo_imp:
            return self.memo_imp[node]
        if node in self.busy:
            return []
        self.busy.add(node)
        it = self.item(node)
        causes = []
        if not it['done']:
            causes = [{'where': node, 'progress': pr} for pr in it['impediments']]
            for d in self.open_deps(node):
                for c in self.impeded(d):
                    if c not in causes:
                        causes.append(c)
        self.busy.discard(node)
        self.memo_imp[node] = causes
        return causes

    # --- 5. everything together
    def derive(self):
        for name, P in self.projects.items():
            for sid in P.steps():
                self.prepare_step(name, sid)
        for name, P in self.projects.items():
            for sid in P.steps():
                node = (name, sid)
                it = P.items[sid]
                it['to_decide'] = self.to_decide(node)
                it['impeded_by'] = self.impeded(node)
                it['impeded'] = bool(it['impeded_by'])
                if it['proof_rung']:
                    it['rung'] = it['proof_rung']
                elif it['to_decide']:
                    it['rung'] = 1
                elif it['process_ok']:
                    it['rung'] = 3
                else:
                    it['rung'] = 2
                it['stopped'] = not it['done'] and (it['to_decide'] or it['impeded'])
                it['waiting'] = [d for d in it['deps_res'] if not self.met(d)]
                it['ready'] = not it['done'] and not it['waiting'] and not it['to_decide'] and not it['impeded']
                it['clock'] = it['start'] is not None
                it['days_open'] = (self.today - it['start']).days if it['clock'] and not it['done'] else None
                it['late'] = bool(it['est'] and it['days_open'] is not None and it['days_open'] > it['est'][1])
                it['real_days'] = max(1, (it['end'] - it['start']).days) if it['start'] and it['end'] else None
                it['tasks_to_decide'] = it['tasks_without_proof'] if it['to_decide'] else []
        for name, P in self.projects.items():
            for iid in P.order:
                if P.items[iid]['kind'] != 'step':
                    P.items[iid]['summary'] = self.summary(name, P.below(iid))
            P.summary = self.summary(name, P.steps())
            P.velocity = self.velocity([(name, s) for s in P.steps()])
            P.forecast = self.forecast(P.summary, P.velocity)
        self.portfolio_velocity = self.velocity([(n, s) for n, P in self.projects.items() for s in P.steps()])
        for mk in self.milestones:
            self.milestone_summary(mk)
        for mk in self.milestones:
            for node in mk['steps']:
                self.milestones_of.setdefault(node, []).append(mk['id'])
        active = {mk['id'] for mk in self.milestones if mk['active']}
        for name, P in self.projects.items():
            open_steps = [s for s in P.steps() if not P.items[s]['done']]
            P.outside_milestones = [s for s in open_steps if (name, s) not in self.milestones_of]
            P.after_only = [s for s in open_steps if (name, s) in self.milestones_of
                            and all(m.startswith('D') for m in self.milestones_of[(name, s)])]
            P.active_milestone = any(set(self.milestones_of.get((name, s), ())) & active for s in open_steps)
            P.last_note = self.notes.get(name)
            P.note_source = 'note' if P.last_note else None
            if P.last_note is None:        # no note: the tree's "Updated" date counts, and the output says so
                updated = read_date((P.header.get('Updated') or '')[:10])
                if updated:
                    P.last_note, P.note_source = updated, 'tree'
            P.days_silent = (self.today - P.last_note).days if P.last_note else None
            P.silent_limit = SILENT_DAYS['active' if P.active_milestone else 'off']
        self.report()

    def summary(self, name, sids):
        return self.summary_of([self.projects[name].items[s] for s in sids])

    def summary_of(self, its):
        r = {'total': len(its), 'done': sum(1 for i in its if i['done']),
             'rungs': dict((d, sum(1 for i in its if i['rung'] == d)) for d in RUNGS),
             'to_decide': sum(1 for i in its if i['to_decide']),
             'tasks_to_decide': sum(len(i['tasks_to_decide']) for i in its),
             'stopped': sum(1 for i in its if i['stopped']),
             'impeded': sum(1 for i in its if i['impeded']),
             'waiting': sum(1 for i in its if i['waiting'] and not i['done']),
             'ready': sum(1 for i in its if i['ready']),
             'late': sum(1 for i in its if i['late'])}
        open_ = [i for i in its if not i['done'] and i['est']]
        r['days_left'] = (sum(i['est'][0] for i in open_), sum(i['est'][1] for i in open_))
        stopped = [i for i in open_ if i['stopped']]
        r['days_left_stopped'] = (sum(i['est'][0] for i in stopped), sum(i['est'][1] for i in stopped))
        r['without_estimate'] = sum(1 for i in its if not i['done'] and not i['est'])
        if its and r['done'] == r['total']:
            r['state'] = 'done'
        elif any(i['clock'] or (i['rung'] or 0) >= 4 for i in its if not i['done']) or \
                (r['done'] and r['done'] < r['total']):
            r['state'] = 'in progress'
        else:
            r['state'] = 'to start'
        return r

    def velocity(self, nodes):
        """Over done steps with start, end and Estimate: real days / estimated days (range midpoint)."""
        real = est = 0.0
        n = 0
        for node in nodes:
            it = self.item(node)
            if it['done'] and it['real_days'] and it['est']:
                real += it['real_days']
                est += (it['est'][0] + it['est'][1]) / 2
                n += 1
        return {'steps': n, 'real': real, 'estimated': est, 'factor': (real / est) if est else None}

    def forecast(self, summary, vel):
        """Forecast: today + days left x velocity (sequential; without a measured velocity, 1)."""
        f = vel['factor'] or 1.0
        lo, hi = summary['days_left']
        if not hi:
            return None
        return (self.today + datetime.timedelta(days=round(lo * f)),
                self.today + datetime.timedelta(days=round(hi * f)))

    # --- milestones: steps covered, days per project, critical path and deadline
    def milestone_steps(self, mk):
        nodes = []
        for item in mk['items']:
            for s in self.projects[item['proj']].below(item['id']):
                if (item['proj'], s) not in nodes:
                    nodes.append((item['proj'], s))
        return nodes

    def critical_path(self, nodes):
        """The longest chain of open steps linked by dependency (in days, by the range maximum), from `nodes`
        and their open dependencies (outside the milestone too: the calendar needs them)."""
        memo = {}
        busy = set()

        def best(node):
            if node in memo:
                return memo[node]
            if node in busy:
                return (0, 0, [])
            busy.add(node)
            it = self.item(node)
            lo, hi = it['est'] or (0, 0)
            sub = (0, 0, [])
            for d in self.open_deps(node):
                c = best(d)
                if c[1] > sub[1] or (c[1] == sub[1] and c[0] > sub[0]):
                    sub = c
            busy.discard(node)
            memo[node] = (lo + sub[0], hi + sub[1], sub[2] + [node])
            return memo[node]

        top = (0, 0, [])
        for node in nodes:
            if self.item(node)['done']:
                continue
            c = best(node)
            if c[1] > top[1] or (c[1] == top[1] and c[0] > top[0]):
                top = c
        return top

    def milestone_summary(self, mk):
        nodes = self.milestone_steps(mk)
        mk['steps'] = nodes
        its = [self.item(node) for node in nodes]
        mk['summary'] = self.summary_of(its)
        by_proj = {}
        for node in nodes:
            it = self.item(node)
            if not it['done'] and it['est']:
                pp = by_proj.setdefault(node[0], [0, 0, 0, 0])
                pp[0] += it['est'][0]
                pp[1] += it['est'][1]
                if it['stopped']:
                    pp[2] += it['est'][0]
                    pp[3] += it['est'][1]
        mk['days_left_by_project'] = by_proj
        lo, hi, chain = self.critical_path(nodes)
        mk['critical'] = {'min': lo, 'max': hi, 'chain': chain, 'outside': [n for n in chain if n not in nodes]}
        mk['days_to_deadline'] = (mk['deadline'] - self.today).days if mk['deadline'] else None
        if mk['deadline'] is None or mk['summary']['done'] == mk['summary']['total']:
            mk['fit'] = None
        elif hi <= mk['days_to_deadline']:
            mk['fit'] = 'fits'
        elif lo <= mk['days_to_deadline']:
            mk['fit'] = 'may not fit'
        else:
            mk['fit'] = 'does not fit'
        # stock, consumption, coverage and light (rhythm.md section 2)
        open_ = [i for i in its if not i['done'] and i['est']]
        ready = [i for i in open_ if i['ready']]
        decide = [i for i in open_ if i['to_decide']]
        mk['ready_days'] = (sum(i['est'][0] for i in ready), sum(i['est'][1] for i in ready))
        mk['to_decide_days'] = (sum(i['est'][0] for i in decide), sum(i['est'][1] for i in decide))
        mk['ready_steps'] = len(ready)
        mk['to_decide_steps'] = len(decide)
        mk['slice_today'] = slice_today(mk['slice'], self.today)
        factor = self.portfolio_velocity['factor'] or 1.0
        mk['velocity_factor'] = factor
        mk['active'] = (not mk['after_window']) and mk['deadline'] is not None and mk['fit'] is not None
        if mk['slice_today']:
            mk['consumption'] = mk['slice_today'] * self.capacity / factor
            stock = (mk['ready_days'][0] + mk['ready_days'][1]) / 2
            mk['stock'] = stock
            mk['coverage'] = stock / mk['consumption'] if mk['consumption'] else None
            if mk['coverage'] is None:
                mk['light'] = None
            else:
                mk['light'] = next((c for lim, c in LIGHT if mk['coverage'] < lim), 'green')
        else:
            mk['stock'] = (mk['ready_days'][0] + mk['ready_days'][1]) / 2
            mk['consumption'] = mk['coverage'] = mk['light'] = None

    # --- alerts and warnings (format errors came out while reading)
    def report(self):
        for name, P in self.projects.items():
            seen = set()                    # an impediment on a stage goes down to several steps: alerted once
            for sid in P.steps():
                it = P.items[sid]
                where = '%s: %s' % (name, sid)
                for pr in it['impediments']:
                    if pr.get('no_address') and pr['line'] not in seen:
                        seen.add(pr['line'])
                        P.alerts.append('%s: %s impediment without an address: its "Resolves" says another session '
                                        'resolves it ("%s") and cites no item of a tree; write the `<project>:<ITEM>` '
                                        'of the step or task that resolves it, or ask for the missing step by a change '
                                        'request' % (name, pr['item'], pr['resolves'][:60]))
                if not it['done'] and it['est'] is None:
                    P.errors.append('%s.md:%d: step %s open (%s) without Estimate' % (name, it['line'], sid, RUNGS[it['rung']]))
                if it['late']:
                    P.alerts.append('%s late: estimated %s / open for %d days' % (where, span(*it['est']), it['days_open']))
                if it['rung'] in (4, 5) and not it['process_ok'] and not it['photo'] and it['started'] \
                        and (self.rule_from is None or it['started'] >= self.rule_from):
                    P.alerts.append('%s code before the process: %s with Process "-" on the stage and the step, '
                                    'started on %s' % (where, RUNGS[it['rung']], it['started']))
                if it['photo']:
                    read = self.photo_rung(it['photo']['what'])
                    if read is None:
                        P.warnings.append('%s: photo line without a readable rung ("%s"); write "<rung read> - <source>"'
                                          % (where, it['photo']['what'][:40]))
                    elif read != it['rung']:
                        P.warnings.append('%s: the photo says rung %d (%s) and the count derives %d (%s)'
                                          % (where, read, RUNGS[read], it['rung'], RUNGS[it['rung']]))
                if it['proof_rung'] == 5:
                    for t in it['tasks']:
                        if P.items[t]['required'] == 'commit' and not P.items[t]['done']:
                            P.warnings.append('%s: task %s (commit) at "-" in a step that already has a test proof'
                                              % (where, t))
                for q in it['questions']:
                    if it['done']:
                        P.warnings.append('%s: question %s (%s) holds a done step' % (where, q['id'], q['project']))
                if it['done'] and it['clock'] and not it['end']:
                    P.warnings.append('%s: done step without `done` (clock since %s; end unknown)' % (where, it['start']))
                if it['rung'] in (4, 5) and not it['clock']:
                    P.warnings.append('%s: step with code (%s) and no clock (`started` or `photo`)' % (where, RUNGS[it['rung']]))
                if it['pending_proofs']:
                    kinds = ', '.join(sorted({P.items[x]['required'] for x in it['pending_proofs']}))
                    P.warnings.append('%s: done by the test and the commit; pending proof: %s' % (where, kinds))
                if it['pending_publication']:
                    P.warnings.append('%s: pending publication (a `published` task at "-": a release word)' % where)
        for mk in self.milestones:
            if mk['fit'] in ('may not fit', 'does not fit'):
                mk.setdefault('alerts', []).append(
                    '%s %s by the deadline %s: critical path %s days, deadline in %d days'
                    % (mk['id'], mk['fit'], mk['deadline'], span(mk['critical']['min'], mk['critical']['max']),
                       mk['days_to_deadline']))
            if mk['light'] == 'red':
                mk.setdefault('alerts', []).append(
                    '%s RED: coverage %s sprint - the code has caught up with the decisions; a decision round before '
                    'spending tokens (%d steps to decide, %s)'
                    % (mk['id'], num(mk['coverage']), mk['to_decide_steps'], days(*mk['to_decide_days'])))
        for name, P in self.projects.items():
            if not any(not P.items[s]['done'] for s in P.steps()):
                continue
            where = 'on an active milestone' if P.active_milestone else 'off milestones'
            if P.days_silent is None:
                P.alerts.append('%s: no front note and no "Updated" date (%s, limit %d days)' % (name, where, P.silent_limit))
            elif P.days_silent > P.silent_limit:
                via = 'last note' if P.note_source == 'note' else 'no front note; tree updated on'
                P.alerts.append('%s: silent for %d days (%s %s; %s, limit %d days)'
                                % (name, P.days_silent, via, P.last_note, where, P.silent_limit))

    @staticmethod
    def photo_rung(what):
        head = what.split(' - ')[0].strip().lower()
        m = re.match(r'^(?:rung\s*)?([1-6])\b', head)
        if m:
            return int(m.group(1))
        for d, label in RUNGS.items():
            if label in head:
                return d
        return None


# ---------------------------------------------------------------- open questions -> steps

def link_questions(projects):
    for name, P in projects.items():
        for q in P.questions:
            for ref in split_list(q['holds']):
                r, err = resolve(ref, name, projects)
                if err:
                    (P.errors if err[0] == 'error' else P.warnings).append(
                        '%s.md:%d: Holds of %s: %s' % (name, q['line'], q['id'], err[1]))
                    continue
                if q['gate'] not in GATES_THAT_HOLD:
                    continue           # local, suspicion and optimisation are records
                for sid in projects[r[0]].below(r[1]):
                    it = projects[r[0]].items[sid]
                    it.setdefault('questions', [])
                    if q not in it['questions']:
                        it['questions'].append(q)
                    q['steps'].append((r[0], sid))


# ---------------------------------------------------------------- readable output

def ref_of(node, origin=None):
    return node[1] if origin == node[0] else '%s:%s' % node


def summary_line(r):
    rungs = ' '.join('%d:%d' % (d, r['rungs'][d]) for d in RUNGS)
    s = ('%d/%d steps (%s) / rungs [%s] / to decide %d steps, %d tasks / stopped %d'
         % (r['done'], r['total'], pct(r['done'], r['total']), rungs, r['to_decide'], r['tasks_to_decide'], r['stopped']))
    if r['impeded']:
        s += ' (impeded %d)' % r['impeded']
    return s


def days_line(r):
    s = '%s left' % days(*r['days_left'])
    if r['days_left_stopped'][1]:
        s += ' (%s stopped)' % span(*r['days_left_stopped'])
    if r['without_estimate']:
        s += ' / %d step(s) without Estimate' % r['without_estimate']
    return s


def marks_of(it):
    m = []
    if it['to_decide']:
        m.append('to decide')
    if it['impeded']:
        m.append('impeded')
    if it['late']:
        m.append('late')
    return m


def describe_dep(d, count, short=False):
    it = count.projects[d['proj']].items[d['id']]
    if d['kind'] == 'task':
        step = count.projects[d['proj']].items[it['step']]
        base = 'met' if it['done'] else 'not met; step %s is at %s' % (it['step'], RUNGS[step['rung']])
        marks = marks_of(step)
    elif d['kind'] == 'step':
        base = 'met' if it['done'] else 'not met; at %s' % RUNGS[it['rung']]
        marks = marks_of(it)
    else:
        r = it['summary']
        base = '%d/%d steps done' % (r['done'], r['total']) + ('' if r['done'] == r['total'] else ' (not met)')
        marks = []
        if r['to_decide']:
            marks.append('%d to decide' % r['to_decide'])
        if r['stopped']:
            marks.append('%d stopped' % r['stopped'])
        if r['late']:
            marks.append('%d late' % r['late'])
    if short:
        base = base.replace('not met; ', '')
    if base == 'met' or not marks:
        return base
    return base + '; ' + ', '.join(marks)


def chain_of(name, sid, milestones_of):
    parts = sid.split('.')
    ids = [sid, '.'.join(parts[:2]), parts[0], name]
    ms = milestones_of.get((name, sid), [])
    return ' -> '.join(ids + ms) if ms else ' -> '.join(ids) + ' (no milestone)'


def print_project(name, P, count, out):
    out('=== %s - %s' % (name, P.charter.get('Result', '(no Result in the Charter)')))
    if P.errors:
        out('    FILE OFF THE FORMAT: %d error(s), listed at the end. Fix them and run again; the counts do not hold.'
            % len(P.errors))
        out('')
        return
    # 1. completion, per level
    r = P.summary
    out('1. Completion: %s / %s' % (summary_line(r), r['state']))
    for iid in P.order:
        a = P.items[iid]
        if a['kind'] == 'subject':
            out('   %s / %s: %s / %s' % (iid, a['name'], summary_line(a['summary']), a['summary']['state']))
        elif a['kind'] == 'stage':
            ra = a['summary']
            rungs = ' '.join('%s=%d' % (s.rsplit('.', 1)[1], P.items[s]['rung']) for s in P.below(iid))
            proc = 'Process ok' if a.get('process') else 'Process -'
            out('      %s / %s: %d/%d / %s / %s / %s / %s'
                % (iid, a['name'], ra['done'], ra['total'], rungs, ra['state'], proc, days_line(ra)))
    # 2. cross-project dependencies
    out('2. Cross-project dependencies:')
    found = False
    for sid in P.steps():
        for d in P.items[sid]['deps_res']:
            if d['proj'] == name:
                continue
            found = True
            out('   - %s depends on %s (%s) - %s' % (sid, d['ref'], d['kind'], describe_dep(d, count)))
    if not found:
        out('   (none)')
    # 3. decisions missing to close each step
    out('3. Decisions missing:')
    found = False
    for sid in P.steps():
        it = P.items[sid]
        if it['done'] or not (it['decisions_missing'] or it['questions'] or it['pending_around']):
            continue
        found = True
        held = ', held by a decision' if it['rung'] >= 4 else ''
        out('   - %s (%s%s):' % (sid, RUNGS[it['rung']], held))
        for q in it['questions']:
            frm = ' (from %s)' % q['project'] if q['project'] != name else ''
            out('       question %s%s [%s] - %s' % (q['id'], frm, q['gate'], q['question'][:90]))
        for t in it['decisions_missing']:
            out('       task %s (decision recorded) at "-" - %s' % (t, P.items[t]['name'][:80]))
        if it['pending_around']:
            out('       around: waiting on %s (to decide)' % ', '.join(ref_of(d, name) for d in it['pending_around']))
    if not found:
        out('   (none)')
    # 4. blockers
    out('4. Blockers:')
    found = False
    for sid in P.steps():
        it = P.items[sid]
        if it['done']:
            continue
        for c in it['impeded_by']:
            if c['where'] != (name, sid):
                continue        # the fold shows on the step that holds it
            found = True
            pr = c['progress']
            out('   - impediment on %s since %s: %s (resolves: %s)' % (pr['item'], pr['date_text'], pr['what'][:70], pr['resolves']))
            out('       holds: %s' % chain_of(name, sid, count.milestones_of))
        if it['waiting']:
            found = True
            who = ' / '.join('%s (%s)' % (d['ref'], describe_dep(d, count, short=True)) for d in it['waiting'])
            out('   - %s waiting: %s' % (sid, who))
            out('       holds: %s' % chain_of(name, sid, count.milestones_of))
    if not found:
        out('   (none)')
    # 5. where to resume
    out('5. Where to resume:')
    for eid in P.order:
        e = P.items[eid]
        if e['kind'] == 'stage' and e['summary']['state'] == 'in progress':
            rungs = ', '.join('%s %s' % (s, RUNGS[P.items[s]['rung']]) for s in P.below(eid))
            out('   - stage in progress %s / %s: %s' % (eid, e['name'], rungs))
    ready = [s for s in P.steps() if P.items[s]['ready']]
    if ready:
        for s in ready:
            it = P.items[s]
            action = {2: 'start with the design', 3: 'start the code'}.get(it['rung'], 'continue')
            out('   - ready to start: %s (%s, %s, estimate %s)'
                % (s, RUNGS[it['rung']], action, span(*it['est']) if it['est'] else '?'))
    else:
        out('   - no step ready to start')
    for s in P.steps():
        it = P.items[s]
        if it['late']:
            out('   - late: %s - estimated %s / open for %d days' % (s, span(*it['est']), it['days_open']))
    # 6. days left, velocity, forecast
    v = P.velocity
    vel = ('velocity %s (%.0f real days / %.0f estimated, %d step(s))' % (num(v['factor']), v['real'], v['estimated'], v['steps'])
           if v['factor'] else 'velocity not measured yet (no done step with start and end)')
    fc = ' / forecast %s to %s (sequential)' % P.forecast if P.forecast else ''
    out('6. %s / %s%s' % (days_line(P.summary), vel, fc))
    # 7. milestones of the open steps, outside milestones, last note
    ms = sorted({m for s in P.steps() if not P.items[s]['done'] for m in count.milestones_of.get((name, s), ())})
    if P.last_note and P.note_source == 'note':
        note = 'last note %s (%d days ago; limit %d)' % (P.last_note, P.days_silent, P.silent_limit)
    elif P.last_note:
        note = 'no front note; tree updated on %s (%d days ago; limit %d)' % (P.last_note, P.days_silent, P.silent_limit)
    else:
        note = 'no note and no "Updated" date (limit %d days)' % P.silent_limit
    outside = ('%d open step(s) outside milestones (sustaining)' % len(P.outside_milestones) if P.outside_milestones
               else 'no open step outside milestones')
    after = ' / %d only in an "after" window' % len(P.after_only) if P.after_only else ''
    out('7. Milestones of the open steps: %s / %s%s / %s' % (', '.join(ms) if ms else 'none', outside, after, note))
    out('')


def print_milestone(mk, count, out):
    r = mk['summary']
    deadline = mk['deadline'] or mk['fields'].get('Deadline', '?')
    if mk['after_window']:
        deadline = '%s, after %s' % (deadline, mk['after'])
    out('=== %s / %s (deadline %s - %s)' % (mk['id'], mk['name'], deadline, mk['fields'].get('Deadline source', '?')[:110]))
    out('   items: %s' % ', '.join(i['ref'] for i in mk['items']))
    out('   %s' % summary_line(r))
    st = ('stock: %d ready step(s) = %s / %d to decide = %s'
          % (mk['ready_steps'], days(*mk['ready_days']), mk['to_decide_steps'], days(*mk['to_decide_days'])))
    if mk['slice_today'] and mk['light']:
        st += (' / slice today %d%% -> consumption %s days/sprint (capacity %g / velocity %s) / coverage %s sprint(s) '
               '/ light %s' % (round(mk['slice_today'] * 100), num(mk['consumption']), count.capacity,
                               num(mk['velocity_factor']), num(mk['coverage']), mk['light'].upper()))
    elif mk['slice_today'] == 0:
        st += ' / slice today 0% (the work runs through another milestone until then) -> coverage - (no light)'
    else:
        st += ' / no slice -> coverage - (no light)'
    out('   ' + st)
    by = ' / '.join('%s %s' % (p, span(v[0], v[1])) + (' (%s stopped)' % span(v[2], v[3]) if v[3] else '')
                    for p, v in sorted(mk['days_left_by_project'].items()))
    out('   %s' % days_line(r) + (' - per project: %s' % by if by else ''))
    c = mk['critical']
    if c['chain']:
        outside = (' (includes a dependency outside the milestone: %s)' % ', '.join(ref_of(n) for n in c['outside'])
                   if c['outside'] else '')
        out('   critical path: %s - %s%s' % (days(c['min'], c['max']), ' -> '.join(ref_of(n) for n in c['chain']), outside))
    if mk['fit']:
        out('   deadline: %s (%d days to %s)' % (mk['fit'], mk['days_to_deadline'], mk['deadline']))
    elif mk['deadline'] is None:
        out('   deadline: to decide')
    out('')


# ---------------------------------------------------------------- JSON

def to_json(projects, milestones, today, errors, alerts, warnings, capacity, velocity, rule_from):
    def d(x):
        return x.isoformat() if isinstance(x, datetime.date) else x

    def nd(n):
        return '%s:%s' % n

    out = {'today': today.isoformat(), 'rungs': RUNGS, 'projects': {}, 'milestones': [],
           'capacity': capacity, 'portfolio_velocity': velocity, 'code_before_process_from': d(rule_from),
           'light': {'red': '< 1 sprint', 'amber': '1 to 2', 'green': '>= 2'}, 'silent_days': SILENT_DAYS,
           'errors': errors, 'alerts': alerts, 'warnings': warnings}
    for name, P in projects.items():
        items = {}
        for iid in P.order:
            it = P.items[iid]
            j = {'kind': it['kind'], 'name': it['name'], 'fields': it['fields'], 'depends_on': it['deps']}
            if it['kind'] == 'step' and 'rung' in it:
                j.update({
                    'tasks': [dict((k, P.items[t][k]) for k in ('id', 'name', 'required', 'proof', 'done'))
                              for t in it['tasks']],
                    'estimate': it['est'], 'rung': it['rung'], 'rung_name': RUNGS[it['rung']],
                    'proof_rung': it['proof_rung'], 'done': it['done'], 'to_decide': it['to_decide'],
                    'pending_proofs': it['pending_proofs'],
                    'tasks_to_decide': it['tasks_to_decide'], 'decisions_missing': it['decisions_missing'],
                    'questions': [{'id': q['id'], 'project': q['project'], 'gate': q['gate']} for q in it['questions']],
                    'pending_around': [nd(n) for n in it['pending_around']],
                    'impeded': it['impeded'],
                    'impeded_by': [{'where': nd(c['where']), 'item': c['progress']['item'],
                                    'since': c['progress']['date_text'], 'what': c['progress']['what'],
                                    'resolves': c['progress']['resolves'],
                                    'no_address': bool(c['progress'].get('no_address'))} for c in it['impeded_by']],
                    'stopped': it['stopped'], 'ready': it['ready'], 'waiting': bool(it['waiting']),
                    'dependencies': [{'ref': x['ref'], 'project': x['proj'], 'id': x['id'], 'kind': x['kind'],
                                      'inherited_from': x['owner'], 'met': x not in it['waiting']}
                                     for x in it['deps_res']],
                    'process_ok': it['process_ok'], 'start': d(it['start']), 'end': d(it['end']),
                    'days_open': it['days_open'], 'real_days': it['real_days'], 'late': it['late'],
                    'pending_publication': it['pending_publication'],
                    'photo': it['photo']['what'] if it['photo'] else None,
                })
            elif 'summary' in it:
                j['summary'] = it['summary']
                if it['kind'] == 'stage':
                    j['process'] = it.get('process')
            items[iid] = j
        questions = []
        for q in P.questions:
            jq = dict((k, v) for k, v in q.items() if k not in ('line', 'steps'))
            jq['steps'] = [nd(n) for n in q['steps']]
            questions.append(jq)
        out['projects'][name] = {
            'header': P.header, 'charter': P.charter, 'tree_version': P.tree_version, 'items': items,
            'summary': P.summary, 'velocity': P.velocity,
            'forecast': [d(P.forecast[0]), d(P.forecast[1])] if P.forecast else None,
            'progress': [dict((k, d(v)) for k, v in pr.items() if k != 'line') for pr in P.progress],
            'questions': questions, 'future': P.future, 'change_requests': P.changes,
            'last_note': d(P.last_note), 'note_source': P.note_source, 'days_silent': P.days_silent,
            'silent_limit': P.silent_limit, 'active_milestone': P.active_milestone,
            'outside_milestones': P.outside_milestones, 'after_only': P.after_only,
            'errors': P.errors, 'alerts': P.alerts, 'warnings': P.warnings,
        }
    for mk in milestones:
        out['milestones'].append({
            'id': mk['id'], 'name': mk['name'], 'fields': mk['fields'], 'deadline': d(mk['deadline']),
            'items': mk['items'], 'steps': [nd(n) for n in mk['steps']], 'summary': mk['summary'],
            'days_left_by_project': mk['days_left_by_project'],
            'critical_path': {'min': mk['critical']['min'], 'max': mk['critical']['max'],
                              'chain': [nd(n) for n in mk['critical']['chain']],
                              'outside': [nd(n) for n in mk['critical']['outside']]},
            'days_to_deadline': mk['days_to_deadline'], 'fit': mk['fit'],
            'after_window': mk['after_window'], 'after': mk['after'], 'active': mk['active'],
            'slice': [{'percent': p, 'until': d(a)} for p, a in mk['slice']], 'slice_today': mk['slice_today'],
            'ready_days': mk['ready_days'], 'to_decide_days': mk['to_decide_days'],
            'ready_steps': mk['ready_steps'], 'to_decide_steps': mk['to_decide_steps'],
            'stock': mk['stock'], 'consumption': mk['consumption'], 'coverage': mk['coverage'], 'light': mk['light'],
            'velocity_factor': mk['velocity_factor'], 'alerts': mk.get('alerts', []),
        })
    return out


# ---------------------------------------------------------------- main

def run_check(folder, today, capacity=CAPACITY, notes_path=None, session_words=None):
    """Read and count everything; returns (projects, milestones, count, errors, alerts, warnings, notes_used)."""
    projects = {}
    for fn in sorted(os.listdir(folder)):
        if not fn.endswith('.md') or fn == MILESTONES_FILE or fn.startswith('_'):
            continue
        if not os.path.isfile(os.path.join(folder, fn)):
            continue
        name = fn[:-3]
        projects[name] = read_project(os.path.join(folder, fn), name)

    general_warnings = []
    graph = build_graph(projects)
    cycles = find_cycles(graph)
    link_questions(projects)

    milestones, milestone_errors = [], []
    mpath = os.path.join(folder, MILESTONES_FILE)
    if os.path.exists(mpath):
        milestones, milestone_errors = read_milestones(mpath, projects)
    else:
        general_warnings.append('%s not found in this folder' % MILESTONES_FILE)

    notes = {}
    notes_used = False
    if notes_path and os.path.exists(notes_path):
        notes = read_notes(notes_path, projects)
        notes_used = True
    elif notes_path:
        general_warnings.append('notes file not found (%s): the silent-project alert uses each tree\'s "Updated" date'
                                % notes_path)
    else:
        general_warnings.append('no notes file given (--notes): the silent-project alert uses each tree\'s "Updated" date')

    photos = [pr['date'] for P in projects.values() for pr in P.progress if pr['type'] == 'photo' and pr['date']]
    rule_from = min(photos) if photos else None

    count = Count(projects, graph, milestones, today, capacity=capacity, notes=notes, rule_from=rule_from,
                  session_words=session_words)
    count.derive()

    for P in projects.values():
        P.errors = list(dict.fromkeys(P.errors))
        P.alerts = list(dict.fromkeys(P.alerts))
        P.warnings = list(dict.fromkeys(P.warnings))
    errors = [e for P in projects.values() for e in P.errors]
    errors += ['circular dependency: %s' % ' -> '.join('%s:%s' % n for n in c) for c in cycles[:10]]
    if len(cycles) > 10:
        errors.append('... and %d more cycle(s)' % (len(cycles) - 10))
    errors += milestone_errors
    alerts = [a for P in projects.values() for a in P.alerts] + [a for mk in milestones for a in mk.get('alerts', [])]
    warnings = [w for P in projects.values() for w in P.warnings] + general_warnings
    return projects, milestones, count, errors, alerts, warnings, notes_used


def main(argv=None):
    if hasattr(sys.stdout, 'reconfigure'):
        try:
            sys.stdout.reconfigure(encoding='utf-8')
        except (ValueError, OSError):
            pass
    ap = argparse.ArgumentParser(description='Check a portfolio work-tree data folder and derive the counts.')
    ap.add_argument('folder', help='the data folder: <project>.md files and milestones.md')
    ap.add_argument('--json', action='store_true', help='print everything as JSON instead of the readable report')
    ap.add_argument('--today', help='YYYY-MM-DD (default: the system date)')
    ap.add_argument('--capacity', type=float, default=CAPACITY,
                    help='estimated days of steps the portfolio finishes per sprint (default %g)' % CAPACITY)
    ap.add_argument('--notes', help="the fronts' notes file, for the silent-project alert")
    ap.add_argument('--events', help="the case's event log (a .jsonl file outside the kit): what changed in the trees "
                                     'since the measure before is appended to it (tree_events.py)')
    ap.add_argument('--session-words', default=SESSION_WORDS,
                    help='comma-separated words that say "another session resolves it" in an impediment\'s "Resolves" '
                         '(default "%s")' % SESSION_WORDS)
    args = ap.parse_args(argv)
    today = read_date(args.today) if args.today else datetime.date.today()
    if today is None:
        print('--today "%s" is not YYYY-MM-DD' % args.today)
        return 2
    if not os.path.isdir(args.folder):
        print('folder not found: %s' % args.folder)
        return 2
    if args.capacity <= 0:
        print('--capacity must be above 0')
        return 2

    projects, milestones, count, errors, alerts, warnings, notes_used = run_check(
        args.folder, today, args.capacity, args.notes, split_words(args.session_words))

    if args.events:
        here = os.path.dirname(os.path.abspath(__file__))
        if here not in sys.path:            # under `python -I` the script's folder is not on the path
            sys.path.insert(0, here)
        import tree_events
        plain = json.loads(json.dumps(to_json(projects, milestones, today, errors, alerts, warnings, args.capacity,
                                              count.portfolio_velocity, count.rule_from), default=str))
        _, note = tree_events.record(plain, args.events, data_dir=args.folder)
        print(note, file=sys.stderr if args.json else sys.stdout)

    if args.json:
        data = to_json(projects, milestones, today, errors, alerts, warnings, args.capacity,
                       count.portfolio_velocity, count.rule_from)
        print(json.dumps(data, ensure_ascii=False, indent=1, default=str))
        return 1 if errors else 0

    lines = []
    out = lines.append
    out('Tree check of %s - today %s' % (os.path.abspath(args.folder), today))
    out('')
    for name, P in projects.items():
        print_project(name, P, count, out)
    for mk in milestones:
        if not mk['after_window']:
            print_milestone(mk, count, out)
    if any(mk['after_window'] for mk in milestones):
        out('=== After the milestones (windows without cadence until the milestone they follow)')
        out('')
        for mk in milestones:
            if mk['after_window']:
                print_milestone(mk, count, out)
    vp = count.portfolio_velocity
    out('=== Capacity %g days of steps per sprint / portfolio velocity ' % args.capacity
        + ('%s (%d step(s) measured)' % (num(vp['factor']), vp['steps']) if vp['factor'] else 'not measured (factor 1)')
        + ' / light: red < 1 sprint, amber 1 to 2, green >= 2 / silent: %d days on an active milestone, %d off'
        % (SILENT_DAYS['active'], SILENT_DAYS['off'])
        + (' - notes %s' % os.path.basename(args.notes) if notes_used else ''))
    out('')
    if errors or alerts or warnings:
        out('=== Errors, alerts and warnings')
    for e in errors:
        out('ERROR   ' + e)
    for a in alerts:
        out('ALERT   ' + a)
    for w in warnings:
        out('WARNING ' + w)
    out('')
    out('%d error(s) / %d alert(s) / %d warning(s).' % (len(errors), len(alerts), len(warnings)))
    print('\n'.join(lines))
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
