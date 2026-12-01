#!/usr/bin/env python3
"""panel.py - the panel and the day queue of portfolio governance (engine-kit runtime, T122, T123).

Runs the work-tree checker (check_tree.py, in-process) over a portfolio's data folder and
generates, without anybody typing a number:

  <out>/DAY-QUEUE.md                    the day queue, in the order of rhythm.md section 4:
                                        blockers -> release words -> human proofs -> round
                                        questions -> alerts and sessions outside the rules
  <out>/panel/index.html                the panel: one self-contained page (no external
                                        resource), light and dark
  <out>/panel/decisions/<project>.md    the decision view per project, and INDEX.md
  --write-sprint-start FILE             the sprint turn's measure, for the next close

Usage:
  python panel.py <data-dir> --out <governance-dir> [--today YYYY-MM-DD] [--notes FILE]
                  [--usage FILE] [--sessions FILE] [--sprint FILE] [--sprint-start FILE]
                  [--write-sprint-start FILE] [--capacity N] [--owner-hours N]
                  [--minutes-per-decision N] [--owner WORDS] [--session-words WORDS]
                  [--pages [--order FILE] [--rules FILE] [--tabs FILE] [--events FILE]]
                  [--back-link HREF [--back-label TEXT]]

  --pages         also generate, beside the panel, the project board (board.py) and the
                  execution, decision and dependency queues, and put their doors on the panel
  --back-link     a link above the title, back to the entry page of the base (its map)

  --usage         the plan's usage (JSON), read from the plan just before generating
  --sessions      the open sessions (JSON), with the project folders that attach them
  --sprint        the current sprint file: its Sprint/Start/Turn fields and Batch table
  --sprint-start  the measure written at the sprint turn: planned vs done, decision production
  --owner         comma-separated words that mark an impediment's "Resolves" as the owner's
                  (default "owner,release word"); anything else waits on a third party

Exit codes: 0 generated; 1 generated, but the checker found format errors (they are on the
panel); 2 usage (bad date, missing folder or input, bad number).

Python 3.8+, standard library only; runs under `python -I`.
"""

import argparse
import datetime
import html
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import check_tree  # noqa: E402
import decision_view  # noqa: E402

OWNER_HOURS = 21.0              # the owner's decision hours per sprint (the first case: 3 h x 7 days)
MINUTES_PER_DECISION = 15.0     # minutes of the owner per question or blocker
OWNER_WORDS = 'owner,release word'
HUMAN_PROOFS = {'owner walk-through', 'customer check', 'external acceptance (staging)',
                'external acceptance (production)'}
SPRINT_START_FORMAT = 1
RE_MD_FIELD = re.compile(r'^\*\*(.+?)\*\*:\s*(.+?)\s*$')
RE_ITEM = re.compile(r'^[A-Z][A-Z0-9]{0,7}\.E\d+(\.P\d+)?$')
RE_TASK = re.compile(r'\.T\d+$')
GENERATED = '**Generated**: %s by runtime/portfolio/panel.py - do not edit'


# ---------------------------------------------------------------- small helpers

def read_date(text):
    return check_tree.read_date((text or '')[:10])


def span(lo, hi):
    if lo is None:
        return '-'
    return '%g' % lo if lo == hi else '%g-%g' % (lo, hi)


def days_text(lo, hi):
    if lo is None or (lo == 0 and hi == 0):
        return '0 days'
    return span(lo, hi) + (' day' if lo == hi == 1 else ' days')


def num(x, places=2):
    return '-' if x is None else '%.*f' % (places, x)


def esc(x):
    return html.escape(str(x if x is not None else '-'), quote=True)


def total(ranges):
    return (sum(r[0] for r in ranges if r), sum(r[1] for r in ranges if r))


def ms_key(m):
    return (m[0] != 'M', m)


def ms_text(ms):
    return ', '.join(ms) or 'no milestone'


def norm_folder(path):
    return (path or '').replace('\\', '/').rstrip('/').lower()


# ---------------------------------------------------------------- inputs

def measure(data_dir, today, capacity, notes, session_words=None):
    """The checker's --json, computed in-process, as plain JSON values."""
    words = check_tree.split_words(session_words) if session_words is not None else None
    projects, milestones, count, errors, alerts, warnings, _ = check_tree.run_check(data_dir, today, capacity, notes,
                                                                                   session_words=words)
    data = check_tree.to_json(projects, milestones, today, errors, alerts, warnings, capacity,
                              count.portfolio_velocity, count.rule_from)
    return json.loads(json.dumps(data, default=str))


def read_json(path):
    if not path:
        return None
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def read_notes(path, names):
    """The last note per project (date, session, subject, pending) and the last governance notes.
    Same line and same matching as the checker: "YYYY-MM-DD / <session> / <project and subject> / ..."."""
    last, gov = {}, []
    if not path or not os.path.isfile(path):
        return last, gov
    with open(path, encoding='utf-8') as f:
        for line in f.read().splitlines():
            line = line.strip()
            m = check_tree.RE_NOTE.match(line)
            if not m:
                continue
            date = read_date(m.group(1))
            if date is None:
                continue
            parts = line.split(' / ')
            field, rest = m.group(3), parts[3:]
            pending = next((p.split(':', 1)[1].strip() for p in rest if p.lower().startswith('pending:')), '')
            rec = {'date': date, 'session': m.group(2), 'subject': field, 'pending': pending[:320],
                   'text': ' / '.join(rest)[:220]}
            low = field.lower()
            if low.startswith('governance'):
                gov.append(rec)
            for name in names:
                key = name.lower()
                if key in low or key in low.replace(' ', '-'):
                    if name not in last or date >= last[name]['date']:
                        last[name] = rec
    return last, gov[-3:]


def read_sprint(path):
    """The sprint file: its **Field**: value header lines and the Batch section's table
    (| Milestone | Project | Step | Estimate | Note |)."""
    sp = {'path': path, 'fields': {}, 'batch': []}
    if not path:
        return sp
    with open(path, encoding='utf-8') as f:
        lines = f.read().splitlines()
    in_batch = False
    for line in lines:
        if line.startswith('## '):
            in_batch = 'batch' in line.lower()
            continue
        m = RE_MD_FIELD.match(line)
        if m and m.group(1) not in sp['fields']:
            sp['fields'][m.group(1)] = m.group(2)
        cs = check_tree.cells(line)
        if in_batch and cs and len(cs) >= 3 and re.match(r'^[MD]\d+$', cs[0]) and RE_ITEM.match(cs[2]):
            sp['batch'].append({'milestone': cs[0], 'project': cs[1], 'step': cs[2],
                                'estimate': cs[3] if len(cs) > 3 else '', 'note': cs[4] if len(cs) > 4 else ''})
    return sp


def sprint_start(data):
    """The sprint turn's measure, reduced to what the next close compares."""
    out = {'format': SPRINT_START_FORMAT, 'today': data['today'], 'capacity': data['capacity'],
           'portfolio_velocity': data['portfolio_velocity'], 'milestones': [], 'projects': {}}
    for mk in data['milestones']:
        out['milestones'].append(dict((k, mk[k]) for k in (
            'id', 'name', 'active', 'ready_steps', 'ready_days', 'to_decide_steps', 'to_decide_days',
            'stock', 'coverage', 'light')))
        out['milestones'][-1]['summary'] = {'done': mk['summary']['done'], 'total': mk['summary']['total']}
    for pn, P in data['projects'].items():
        steps = {}
        for sid, it in P['items'].items():
            if it['kind'] == 'step' and 'rung' in it:
                steps[sid] = dict((k, it[k]) for k in ('rung', 'done', 'ready', 'to_decide', 'impeded',
                                                       'estimate', 'start', 'end'))
        out['projects'][pn] = {'summary': {'done': P['summary']['done'], 'total': P['summary']['total']},
                               'last_note': P['last_note'], 'steps': steps}
    return out


# ---------------------------------------------------------------- the panel's counts

class Panel:
    def __init__(self, d, opts, notes=None, gov_notes=None, sprint=None, start=None, sessions=None, usage=None):
        self.d = d
        self.today = read_date(d['today'])
        self.opts = opts
        self.notes = notes or {}
        self.gov_notes = gov_notes or []
        self.sprint = sprint or {'path': None, 'fields': {}, 'batch': []}
        self.start = start
        self.sessions = sessions
        self.usage = usage or {}
        self.capacity = d['capacity']
        self.factor = (d.get('portfolio_velocity') or {}).get('factor') or 1.0
        self.owner_words = [w.strip().lower() for w in opts.owner.split(',') if w.strip()]
        self.steps = {}
        for pn, P in d['projects'].items():
            for sid, it in P['items'].items():
                if it['kind'] == 'step' and 'rung' in it:
                    it['proj'], it['id'], it['ref'] = pn, sid, '%s:%s' % (pn, sid)
                    self.steps[it['ref']] = it
        self.milestones = dict((mk['id'], mk) for mk in d['milestones'])
        self.milestones_of = {}
        for mk in d['milestones']:
            for ref in mk['steps']:
                self.milestones_of.setdefault(ref, []).append(mk['id'])
        self.active = {mk['id'] for mk in d['milestones'] if mk.get('active')}

        # a step in more than one milestone is paid by the slice of the earliest deadline
        def deadline_key(mid):
            mk = self.milestones[mid]
            return (mk.get('after_window', False), read_date(mk.get('deadline')) or datetime.date.max, mid)
        self.payer = dict((ref, min(ms, key=deadline_key)) for ref, ms in self.milestones_of.items())
        self._graph()
        f = self.sprint['fields']
        self.sprint_start = read_date(f.get('Start'))
        self.sprint_turn = read_date(f.get('Turn'))
        if not self.sprint_turn and (self.usage.get('weekly') or {}).get('renews_at'):
            self.sprint_turn = read_date(self.usage['weekly']['renews_at'])
        if not self.sprint_start and self.start:
            self.sprint_start = read_date(self.start.get('today'))
        if not self.sprint_start and self.sprint_turn:
            self.sprint_start = self.sprint_turn - datetime.timedelta(days=7)
        self.blockers = self._blockers()
        self.questions = self._questions()
        self.release = self._release_words()
        self.proofs = self._human_proofs()
        self.machine = dict((mk['id'], self._machine_stock(mk)) for mk in d['milestones'])
        self.fit = dict((mk['id'], self._fit(mk)) for mk in d['milestones'])
        self.session_alerts = self._sessions()
        self.sprint_state = self._sprint()

    # --- who waits for whom: dependencies (at any granularity) and the pending decisions around a step
    def steps_below(self, proj, iid):
        P = self.d['projects'].get(proj)
        if not P:
            return []
        if RE_TASK.search(iid):
            iid = iid.rsplit('.', 1)[0]
        it = P['items'].get(iid)
        if it is None:
            return []
        if it['kind'] == 'step':
            return ['%s:%s' % (proj, iid)]
        return ['%s:%s' % (proj, k) for k, v in P['items'].items() if v['kind'] == 'step' and k.startswith(iid + '.')]

    def _graph(self):
        self.dependents = {}
        for ref, it in self.steps.items():
            for dep in it.get('dependencies') or []:
                for target in self.steps_below(dep['project'], dep['id']):
                    if target != ref:
                        self.dependents.setdefault(target, set()).add(ref)
            for around in it.get('pending_around') or []:
                self.dependents.setdefault(around, set()).add(ref)

    def unlock(self, refs):
        """The open steps an answer unlocks: the ones held and, in cascade, every step waiting on them.
        Returns (refs, (min days, max days))."""
        seen, stack = set(), list(refs)
        while stack:
            r = stack.pop()
            if r in seen or r not in self.steps or self.steps[r]['done']:
                continue
            seen.add(r)
            stack.extend(self.dependents.get(r, ()))
        return seen, total([self.steps[r].get('estimate') for r in seen])

    def milestones_for(self, refs):
        return sorted({m for r in refs for m in self.milestones_of.get(r, ())}, key=ms_key)

    def owner_resolves(self, text):
        low = (text or '').lower()
        return any(re.search(r'\b%s\b' % re.escape(w), low) for w in self.owner_words)

    # --- blockers: open impediments, the owner's first
    def _blockers(self):
        out = []
        for pn, P in self.d['projects'].items():
            open_ = []
            for pr in P['progress']:
                if pr['type'] == 'impediment':
                    open_.append(pr)
                elif pr['type'] == 'resolved':        # closes the most recent impediment of the same item
                    for k in range(len(open_) - 1, -1, -1):
                        if open_[k]['item'] == pr['item']:
                            del open_[k]
                            break
            for pr in open_:
                held = [r for r in self.steps_below(pn, pr['item'] or '') if not self.steps[r]['done']]
                if not held:
                    continue
                refs, days = self.unlock(held)
                ref = held[0] if len(held) == 1 else '%s:%s' % (pn, pr['item'])
                ms = self.milestones_for(held) or self.milestones_for(refs)
                out.append({'proj': pn, 'ref': ref, 'item': pr['item'], 'since': read_date(pr['date']),
                            'what': pr['what'], 'resolves': pr['resolves'] or '-',
                            'owner': self.owner_resolves(pr['resolves']), 'days': days, 'steps': len(refs),
                            'milestones': ms, 'active': bool(set(self.milestones_for(refs)) & self.active)})
        out.sort(key=lambda b: (not b['active'], not b['owner'], -b['days'][1], b['since'] or self.today, b['ref']))
        return out

    def findings(self, since):
        out = []
        for pn, P in self.d['projects'].items():
            for pr in P['progress']:
                if pr['type'] in ('finding', 'gate') and since and (read_date(pr['date']) or self.today) >= since:
                    held = self.steps_below(pn, pr['item'] or '')
                    out.append({'proj': pn, 'ref': '%s:%s' % (pn, pr['item']), 'date': read_date(pr['date']),
                                'what': pr['what'], 'milestones': self.milestones_for(held)})
        return sorted(out, key=lambda a: a['date'] or self.today, reverse=True)

    # --- round questions: gate decision or structural, by the days they unlock per minute of the owner
    def _questions(self):
        found = []
        for pn, P in self.d['projects'].items():
            for q in P['questions']:
                if q.get('gate') not in check_tree.GATES_THAT_HOLD:
                    continue
                held = [r for r in (q.get('steps') or []) if r in self.steps and not self.steps[r]['done']]
                if not held:
                    continue
                found.append({'proj': pn, 'projects': [pn], 'id': q['id'], 'question': q['question'],
                              'where': q.get('where') or '-', 'gate': q['gate'], 'deadline': read_date(q.get('deadline')),
                              'held': held})
        # the same question recorded in two projects becomes one entry
        merged = {}
        for q in found:
            m = merged.get(q['id'])
            if not m:
                merged[q['id']] = q
                continue
            m['projects'].append(q['proj'])
            m['held'] = sorted(set(m['held']) | set(q['held']))
            if q['deadline'] and (not m['deadline'] or q['deadline'] < m['deadline']):
                m['deadline'] = q['deadline']
        out = []
        for q in merged.values():
            refs, days = self.unlock(q['held'])
            q['proj'] = ', '.join(q['projects'])
            q['unlocks'], q['days'] = sorted(refs), days
            q['per_minute'] = (days[0] + days[1]) / 2 / self.opts.minutes_per_decision
            q['milestones'] = self.milestones_for(refs)
            q['active'] = bool(set(q['milestones']) & self.active)
            out.append(q)
        out.sort(key=lambda q: (not q['active'], -q['per_minute'], -q['days'][1], q['deadline'] or datetime.date.max,
                                q['id']))
        return out

    # --- release words: `published` tasks at "-" on done steps
    def _release_words(self):
        out = []
        for ref, it in self.steps.items():
            if it.get('pending_publication'):
                tasks = [t for t in it['tasks'] if t['required'] == 'published' and not t['done']]
                ms = self.milestones_of.get(ref, [])
                out.append({'ref': ref, 'tasks': [t['name'] for t in tasks], 'milestones': ms,
                            'rest_proved': all(t['done'] for t in it['tasks'] if t['required'] != 'published'),
                            'active': bool(set(ms) & self.active)})
        out.sort(key=lambda v: (not v['rest_proved'], not v['active'], v['ref']))
        return out

    # --- proofs that need a human eye: ready steps whose code exists and only human proofs are missing,
    #     and done steps with a pending proof
    def owner_proof_only(self, it):
        missing = [t for t in it['tasks'] if not t['done'] and t['required'] != 'published']
        return bool(missing) and all(t['required'] in HUMAN_PROOFS for t in missing)

    def _human_proofs(self):
        out = []
        for ref, it in self.steps.items():
            ms = self.milestones_of.get(ref, [])
            if it['done']:
                ids = set(it.get('pending_proofs') or [])
                tasks = [t for t in it['tasks'] if t['id'] in ids]
                kind = 'pending'
            elif it['ready'] and (it['rung'] or 0) >= 4 and self.owner_proof_only(it):
                tasks = [t for t in it['tasks'] if not t['done'] and t['required'] != 'published']
                kind = 'open'
            else:
                continue
            if tasks:
                out.append({'ref': ref, 'kind': kind, 'proofs': sorted({t['required'] for t in tasks}),
                            'tasks': [t['name'] for t in tasks], 'milestones': ms, 'active': bool(set(ms) & self.active)})
        out.sort(key=lambda p: (not p['active'], p['kind'] != 'open', p['ref']))
        return out

    # --- the machine's stock: the ready steps that still have code or document work (the rest is the owner's proof)
    def _machine_stock(self, mk):
        refs = [r for r in mk['steps'] if r in self.steps and self.steps[r]['ready']
                and not self.owner_proof_only(self.steps[r])]
        days = total([self.steps[r].get('estimate') for r in refs])
        cov = ((days[0] + days[1]) / 2 / mk['consumption']) if mk.get('consumption') else None
        return {'refs': refs, 'steps': len(refs), 'days': days, 'coverage': cov,
                'proofs': mk['ready_steps'] - len(refs)}

    # --- does it fit, in both currencies
    def slice_on(self, mk, day):
        for seg in mk.get('slice') or []:
            until = read_date(seg.get('until'))
            if until is None or day <= until:
                return (seg['percent'] or 0) / 100
        return None

    def _fit(self, mk):
        deadline = read_date(mk.get('deadline'))
        left = tuple(mk['summary']['days_left'])
        out = {'deadline': deadline, 'left': left, 'tokens': None, 'capacity_days': None, 'hours': None,
               'hours_available': None, 'decisions': 0, 'left_own': left, 'by_others': (0, 0), 'payers': []}
        open_ = {r for r in mk['steps'] if r in self.steps and not self.steps[r]['done']}
        own = [r for r in open_ if self.payer.get(r) == mk['id']]
        out['left_own'] = total([self.steps[r].get('estimate') for r in own])
        out['by_others'] = (left[0] - out['left_own'][0], left[1] - out['left_own'][1])
        out['payers'] = sorted({self.payer[r] for r in open_ if self.payer.get(r) != mk['id']}, key=ms_key)
        qs = {q['id'] for q in self.questions if set(q['unlocks']) & open_}
        bl = [b for b in self.blockers if b['owner'] and set(self.steps_below(b['proj'], b['item'] or '')) & open_]
        out['decisions'] = len(qs) + len(bl)
        out['hours'] = out['decisions'] * self.opts.minutes_per_decision / 60
        if not deadline or deadline <= self.today:
            return out
        days_to = (deadline - self.today).days
        out['hours_available'] = self.opts.owner_hours * days_to / 7
        cap, any_slice = 0.0, False
        for n in range(days_to):
            f = self.slice_on(mk, self.today + datetime.timedelta(days=n))
            if f is not None:
                any_slice = True
                cap += f * self.capacity / 7 / self.factor
        if not any_slice:
            return out
        out['capacity_days'] = cap
        lo, hi = out['left_own']
        out['tokens'] = 'fits' if cap >= hi else ('may not fit' if cap >= lo else 'does not fit')
        return out

    # --- open sessions against "one code session per project, one session per subject"
    def attached(self, s):
        """The projects a session is attached to: its "projects" when given, else the project(s) whose
        folder the session runs in (the deepest folder that contains it)."""
        if s.get('projects') is not None:
            return list(s['projects'])
        folder = norm_folder(s.get('folder'))
        best, out = -1, []
        for proj, pf in ((self.sessions or {}).get('folders') or {}).items():
            pf = norm_folder(pf)
            if pf and (folder == pf or folder.startswith(pf + '/')):
                if len(pf) > best:
                    best, out = len(pf), [proj]
                elif len(pf) == best:
                    out.append(proj)
        return out

    def _sessions(self):
        self.sessions_of = {}
        if self.sessions is None:
            return []
        alerts = []
        folders = self.sessions.get('folders') or {}
        by_subject = {}
        for s in self.sessions.get('sessions') or []:
            title = s.get('title') or s.get('id') or '-'
            projs = self.attached(s)
            s['attached'] = projs
            for p in projs:
                self.sessions_of.setdefault(p, []).append(s)
            counted = [p for p in projs if p in self.d['projects']]
            if len(counted) > 1:
                alerts.append('%s: one session in %d projects (%s) - one code session per project'
                              % (title, len(counted), ', '.join(counted)))
            if s.get('projects') is not None:
                for p in counted:
                    pf = norm_folder(folders.get(p))
                    folder = norm_folder(s.get('folder'))
                    if pf and not (folder == pf or folder.startswith(pf + '/')):
                        alerts.append('%s: a session of %s outside its folder (%s; expected %s)'
                                      % (title, p, s.get('folder'), folders.get(p)))
            if s.get('subject'):
                key = s['subject'].strip().lower()
                by_subject.setdefault(key, (s['subject'].strip(), []))[1].append(title)
        for proj in sorted(self.sessions_of):
            if proj not in self.d['projects']:
                continue
            lst = self.sessions_of[proj]
            if len(lst) > 1:
                alerts.append('%s: %d sessions (%s) - one code session per project'
                              % (proj, len(lst), ', '.join(x.get('title') or x.get('id') or '-' for x in lst)))
        for _, (subj, titles) in sorted(by_subject.items()):
            if len(titles) > 1:
                alerts.append('subject %s: %d sessions (%s) - one session per subject'
                              % (subj, len(titles), ', '.join(titles)))
        return alerts

    # --- the sprint: batch planned vs done, what moved since the turn, decision production
    def step_state(self, it):
        ini = self.sprint_start
        if it['done']:
            return 'done' + (' on %s' % it['end'] if it.get('end') else '')
        if it['impeded']:
            return 'impeded'
        if it['to_decide']:
            return 'to decide (blocker)'
        if it.get('start') and ini and (read_date(it['start']) or self.today) >= ini:
            return 'in progress since %s' % it['start']
        if it.get('start'):
            return 'in progress (open for %s days)' % it.get('days_open')
        return 'not started'

    def _sprint(self):
        st = {'batch': [], 'delta': {}, 'ready_at_turn': [], 'opened': [], 'resolved': [], 'findings': [],
              'production': None, 'days_decided': None}
        ini = self.sprint_start
        for row in self.sprint['batch']:
            ref = '%s:%s' % (row['project'], row['step'])
            it = self.steps.get(ref)
            if it:
                st['batch'].append(dict(row, ref=ref, state=self.step_state(it), rung=it['rung_name']))
                continue
            below = [r for r in self.steps_below(row['project'], row['step'])]
            if below:
                done = sum(1 for r in below if self.steps[r]['done'])
                st['batch'].append(dict(row, ref=ref, state='%d/%d steps done' % (done, len(below)), rung=None))
            else:
                st['batch'].append(dict(row, ref=ref, state='not in the tree', rung=None))
        if ini:
            st['opened'] = [b for b in self.blockers if b['since'] and b['since'] >= ini]
            for pn, P in self.d['projects'].items():
                for pr in P['progress']:
                    if pr['type'] == 'resolved' and (read_date(pr['date']) or self.today) >= ini:
                        st['resolved'].append({'proj': pn, 'item': pr['item'], 'what': pr['what'],
                                               'date': read_date(pr['date'])})
            st['findings'] = self.findings(ini)
        if self.start:
            start_ms = dict((m['id'], m) for m in self.start.get('milestones', []))
            for mk in self.d['milestones']:
                m0 = start_ms.get(mk['id'])
                if not m0:
                    continue
                st['delta'][mk['id']] = {
                    'done': mk['summary']['done'] - (m0.get('summary') or {}).get('done', 0),
                    'ready': mk['ready_steps'] - m0.get('ready_steps', 0),
                    'to_decide': mk['to_decide_steps'] - m0.get('to_decide_steps', 0),
                    'days_decided': (sum(m0.get('to_decide_days') or [0, 0]) - sum(mk['to_decide_days'])) / 2,
                }
            decided = sum(max(0, v['days_decided']) for v in st['delta'].values())
            st['days_decided'] = decided
            st['production'] = decided / self.opts.owner_hours if self.opts.owner_hours else None
            for pn, P0 in (self.start.get('projects') or {}).items():
                for sid, s0 in (P0.get('steps') or {}).items():
                    if s0.get('ready') and not s0.get('done'):
                        ref = '%s:%s' % (pn, sid)
                        it = self.steps.get(ref)
                        st['ready_at_turn'].append({'ref': ref, 'state': self.step_state(it) if it else 'not in the tree',
                                                    'done': bool(it and it['done']),
                                                    'name': it['name'] if it else ''})
        return st

    # --- what comes next
    def next_step(self, mk):
        ready = [r for r in mk['steps'] if r in self.steps and self.steps[r]['ready']]
        if not ready:
            return None
        for r in (mk.get('critical_path') or {}).get('chain') or []:
            if r in ready:
                return r
        return max(ready, key=lambda r: (len(self.dependents.get(r, ())), -(self.steps[r].get('estimate') or [0, 0])[1]))

    def top_question(self, mk):
        open_ = {r for r in mk['steps'] if r in self.steps and not self.steps[r]['done']}
        for q in self.questions:
            if set(q['unlocks']) & open_:
                return q, total([self.steps[r].get('estimate') for r in q['unlocks'] if r in open_])
        return None, None

    def next_of_project(self, pn):
        ready = ['%s:%s' % (pn, k) for k, it in self.d['projects'][pn]['items'].items()
                 if it['kind'] == 'step' and it.get('ready')]
        if not ready:
            return None
        on_active = [r for r in ready if set(self.milestones_of.get(r, ())) & self.active]
        return (on_active or ready)[0]

    def sprint_day(self):
        if self.sprint_start and self.sprint_turn:
            return (self.today - self.sprint_start).days + 1, (self.sprint_turn - self.sprint_start).days
        return None, None

    def light_lines(self):
        """The stock trigger (red) and the amber lights, for the day queue."""
        red, amber = [], []
        for mk in self.d['milestones']:
            if mk.get('light') == 'red':
                red.append('Decision round - milestone %s: coverage %s sprint, below 1; no new front opens there '
                           'until it recovers; the other milestones go on' % (mk['id'], num(mk['coverage'])))
            elif mk.get('light') == 'amber':
                amber.append('%s AMBER: coverage %s sprint - machine and decision round in parallel; the questions '
                             'that unlock most days per minute come first' % (mk['id'], num(mk['coverage'])))
        return red, amber


# ---------------------------------------------------------------- HTML

CSS = """
:root{--bg:#f3f5f7;--fg:#182230;--muted:#5b6774;--line:#d3dae2;--card:#ffffff;--chip:#e6ebf0;--accent:#245c8a;
      --ok:#2b7a4b;--warn:#8a5606;--bad:#b42318;--ok-bg:#e3f3e9;--warn-bg:#fbefd9;--bad-bg:#fbe3e0;--null:#6b7582;
      --sans:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;--mono:ui-monospace,Consolas,"Courier New",monospace}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){--bg:#0f151c;--fg:#e4e9ef;--muted:#9aa6b3;--line:#283340;
      --card:#161e27;--chip:#1f2a36;--accent:#7fb6e0;--ok:#5fc48f;--warn:#e2b25a;--bad:#f17b70;--ok-bg:#15301f;--warn-bg:#33270e;
      --bad-bg:#3a1a17;--null:#8a96a3;color-scheme:dark}}
:root[data-theme="dark"]{--bg:#0f151c;--fg:#e4e9ef;--muted:#9aa6b3;--line:#283340;--card:#161e27;--chip:#1f2a36;--accent:#7fb6e0;
      --ok:#5fc48f;--warn:#e2b25a;--bad:#f17b70;--ok-bg:#15301f;--warn-bg:#33270e;--bad-bg:#3a1a17;--null:#8a96a3;color-scheme:dark}
body{background:var(--bg);color:var(--fg);font-family:var(--sans);font-size:15px;line-height:1.45;margin:0;padding:20px 16px 48px}
main{max-width:1180px;margin:0 auto}
h1{font-size:1.6rem;margin:0 0 4px}
h2{font-size:1.15rem;margin:36px 0 12px;padding-top:8px;border-top:1px solid var(--line)}
h3{font-size:1rem;margin:18px 0 8px}
.sub{color:var(--muted);font-size:.9rem}
.num{font-family:var(--mono);font-variant-numeric:tabular-nums}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:14px;margin-top:14px}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:14px 16px;min-width:0;display:flex;flex-direction:column;gap:8px}
.card header{display:flex;justify-content:space-between;gap:8px;align-items:baseline}
.card header .id{font-family:var(--mono);color:var(--muted);font-size:.85rem}
.card h3{margin:0;font-size:1.02rem}
.pct{display:flex;align-items:center;gap:10px}
.bar{flex:1;height:8px;background:var(--chip);border-radius:4px;overflow:hidden}
.bar i{display:block;height:100%;background:var(--accent)}
.chip{display:inline-block;padding:1px 8px;border-radius:10px;font-size:.78rem;font-weight:600;background:var(--chip);color:var(--fg);white-space:nowrap}
.chip.ok{background:var(--ok-bg);color:var(--ok)}.chip.warn{background:var(--warn-bg);color:var(--warn)}.chip.bad{background:var(--bad-bg);color:var(--bad)}
.chip.null{color:var(--null)}
dl{display:grid;grid-template-columns:auto 1fr;gap:3px 12px;margin:0;font-size:.9rem}
dt{color:var(--muted)}dd{margin:0;min-width:0;overflow-wrap:anywhere}
.scroll{overflow-x:auto;border:1px solid var(--line);border-radius:8px;background:var(--card)}
table{border-collapse:collapse;width:100%;font-size:.88rem}
th,td{padding:7px 10px;text-align:left;vertical-align:top;border-bottom:1px solid var(--line)}
th{color:var(--muted);font-weight:600;font-size:.78rem;text-transform:uppercase;letter-spacing:.04em;white-space:nowrap}
tr:last-child td{border-bottom:0}
td.r,th.r{text-align:right}
ol.queue{padding-left:1.3em;margin:6px 0}ol.queue li{margin:6px 0}
.ref{font-family:var(--mono);font-size:.85em;background:var(--chip);padding:0 5px;border-radius:4px;overflow-wrap:anywhere}
.list{margin:6px 0 0;padding-left:1.2em}.list li{margin:4px 0}
.alert{border-left:3px solid var(--bad);padding:6px 10px;background:var(--bad-bg);border-radius:0 6px 6px 0;margin:6px 0}
.notice{border-left:3px solid var(--warn);padding:6px 10px;background:var(--warn-bg);border-radius:0 6px 6px 0;margin:6px 0}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin:14px 0}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px 12px;min-width:0}
.kpi b{display:block;font-size:1.35rem;font-family:var(--mono);font-variant-numeric:tabular-nums}
.kpi span{color:var(--muted);font-size:.82rem}
footer{margin-top:40px;color:var(--muted);font-size:.82rem;border-top:1px solid var(--line);padding-top:12px}
details summary{cursor:pointer;color:var(--accent)}
a{color:var(--accent)}
.doors{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:14px;margin:18px 0 6px}
.door{display:flex;flex-direction:column;gap:4px;background:var(--card);border:1px solid var(--line);border-left:5px solid var(--accent);border-radius:10px;padding:16px 18px;color:var(--fg);text-decoration:none}
.door:hover{border-color:var(--accent)}.door b{font-size:1.3rem}.door .lab{color:var(--muted);font-size:.8rem;text-transform:uppercase;letter-spacing:.05em}
a.kpi{color:var(--fg);text-decoration:none;border-left-width:4px}a.kpi:hover{border-color:var(--accent)}
a.kpi.bad{border-left-color:var(--bad)}a.kpi.warn{border-left-color:var(--warn)}a.kpi.ok{border-left-color:var(--ok)}
details.mline,details.deep{background:var(--card);border:1px solid var(--line);border-radius:8px;margin:6px 0}
details.mline>summary,details.deep>summary{list-style-position:inside;padding:9px 14px;color:var(--fg)}
details.mline>summary{display:flex;flex-wrap:wrap;align-items:center;gap:6px 12px}
details.mline .card{border:0;border-top:1px solid var(--line);border-radius:0 0 8px 8px}
.mline .id{color:var(--muted);font-size:.85rem}.mline .name{font-weight:600;flex:1 1 220px}
.mline .when{min-width:110px}.mline .pct{flex:0 1 160px}
.dot{display:inline-block;width:11px;height:11px;border-radius:50%;background:var(--null)}
.dot.ok{background:var(--ok)}.dot.warn{background:var(--warn)}.dot.bad{background:var(--bad)}
.projs{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:10px}
.proj{display:flex;flex-direction:column;gap:6px;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px 12px;color:var(--fg);text-decoration:none}
a.proj:hover{border-color:var(--accent)}
details.deep .body{padding:0 14px 12px}
@media (max-width:560px){dl{grid-template-columns:1fr;gap:1px 0}dt{margin-top:8px;font-size:.76rem;text-transform:uppercase}.card header{flex-direction:column;align-items:flex-start;gap:2px}}
"""

LIGHT_CLASS = {'green': 'ok', 'amber': 'warn', 'red': 'bad'}


def chip_light(light, coverage):
    if light is None:
        return '<span class="chip null">no light</span>'
    return '<span class="chip %s">%s / coverage %s sprint</span>' % (LIGHT_CLASS[light], light.upper(), num(coverage))


def chip_fit(text):
    if not text:
        return '<span class="chip null">-</span>'
    cls = 'ok' if text == 'fits' else ('warn' if text == 'may not fit' else 'bad')
    return '<span class="chip %s">%s in tokens</span>' % (cls, esc(text))


def milestone_card(mk, p):
    r = mk['summary']
    pc = round(100 * r['done'] / r['total']) if r['total'] else 0
    fit = p.fit[mk['id']]
    mach = p.machine[mk['id']]
    nxt = p.next_step(mk)
    q, qd = p.top_question(mk)
    blocks = [b for b in p.blockers if mk['id'] in b['milestones']]
    deadline = read_date(mk.get('deadline'))
    to_deadline = '%d days' % mk['days_to_deadline'] if mk.get('days_to_deadline') is not None else 'to decide'
    title = mk['name'] + (' / after %s' % mk['after'] if mk.get('after_window') else '')
    cp = mk['critical_path']
    out = ['<article class="card" id="%s"><header><h3>%s</h3><span class="id">%s</span></header>'
           % (esc(mk['id']), esc(title), esc(mk['id']))]
    out.append('<div class="pct"><div class="bar"><i style="width:%d%%"></i></div><span class="num">%d/%d / %d%%</span></div>'
               % (pc, r['done'], r['total'], pc))
    out.append('<div>%s %s</div>' % (chip_light(mk.get('light'), mk.get('coverage')), chip_fit(fit['tokens'])))
    dl = [('Deadline', '%s (%s)' % (deadline.isoformat() if deadline else 'to decide', to_deadline)),
          ('Left', '%s of steps / %s stopped / critical path %s days -> %s by the deadline'
           % (days_text(*r['days_left']), days_text(*r['days_left_stopped']), span(cp['min'], cp['max']),
              mk.get('fit') or '-'))]
    if fit['capacity_days'] is not None:
        others = ('; %s run on the slice of %s' % (days_text(*fit['by_others']), ', '.join(fit['payers']))
                  if fit['by_others'][1] else '')
        dl.append(('Tokens', 'slice capacity until the deadline %s days of steps (slice x %g / velocity %s) against '
                             '%s of its own%s -> %s' % (num(fit['capacity_days'], 1), p.capacity, num(p.factor),
                                                        days_text(*fit['left_own']), others, fit['tokens'])))
    else:
        dl.append(('Tokens', 'no slice until the deadline -> no capacity count'))
    if fit['hours_available'] is not None:
        dl.append(("Owner's hours", '%d decision(s) x %g min = %s h, of %s h available until the deadline (shared '
                                    'with the other milestones)' % (fit['decisions'], p.opts.minutes_per_decision,
                                                                     num(fit['hours'], 1), num(fit['hours_available'], 0))))
    stock = ('%d ready step(s) = %s; for the machine %d = %s' % (mk['ready_steps'], days_text(*mk['ready_days']),
                                                               mach['steps'], days_text(*mach['days'])))
    if mach['coverage'] is not None:
        stock += ' (machine coverage %s)' % num(mach['coverage'])
    stock += ', owner proofs %d; %d to decide = %s' % (mach['proofs'], mk['to_decide_steps'],
                                                       days_text(*mk['to_decide_days']))
    if mk.get('slice_today'):
        stock += '; slice today %d%% -> consumption %s days/sprint' % (round(mk['slice_today'] * 100), num(mk['consumption']))
    dl.append(('Stock', esc(stock)))
    if blocks:
        dl.append(('Blockers', '%d open: %s' % (len(blocks), '; '.join(
            '%s (%s, unlocks %s)' % (esc(b['ref']), 'owner' if b['owner'] else 'third party', days_text(*b['days']))
            for b in blocks[:3]))))
    else:
        dl.append(('Blockers', 'no open impediment'))
    if q:
        dl.append(('Decision that unlocks most', '<b>%s</b> (%s): %s - unlocks %s in this milestone; answered in %s'
                   % (esc(q['id']), esc(q['proj']), esc(q['question'][:140]), days_text(*qd), esc(q['where'][:80]))))
    else:
        dl.append(('Decisions missing', 'no open question holds this milestone'))
    if nxt:
        it = p.steps[nxt]
        dl.append(('Next step', '<span class="ref">%s</span> %s (%s, %s)' % (
            esc(nxt), esc(it['name'][:110]), esc(it['rung_name']), days_text(*(it.get('estimate') or [0, 0])))))
    else:
        dl.append(('Next step', 'no ready step: the milestone waits for a decision'))
    out.append('<dl>' + ''.join('<dt>%s</dt><dd>%s</dd>' % (esc(k), v) for k, v in dl) + '</dl></article>')
    return '\n'.join(out)


def projects_table(p):
    order = sorted(p.d['projects'].items(), key=lambda kv: (not kv[1]['active_milestone'], kv[0]))
    heads = ['Project', 'Steps', 'To decide', 'Stopped (impeded)', 'Milestones of open steps', 'Outside milestones',
             'Last note', 'Open sessions', 'Next step']
    out = ['<div class="scroll"><table><thead><tr>' + ''.join('<th>%s</th>' % h for h in heads) + '</tr></thead><tbody>']
    for pn, P in order:
        r = P['summary']
        pc = round(100 * r['done'] / r['total']) if r['total'] else 0
        ms = sorted({m for sid, it in P['items'].items() if it['kind'] == 'step' and 'rung' in it and not it['done']
                     for m in p.milestones_of.get('%s:%s' % (pn, sid), ())}, key=ms_key)
        slices = ['%s %d%%' % (m, round(p.milestones[m]['slice_today'] * 100)) for m in ms if p.milestones[m].get('slice_today')]
        note = p.notes.get(pn)
        if note:
            nd = (p.today - note['date']).days
            cls = 'bad' if nd > P['silent_limit'] else ('warn' if nd > P['silent_limit'] - 2 else 'ok')
            note_html = '<span class="chip %s">%s / %d days ago</span><div class="sub">%s</div>' % (
                cls, note['date'].isoformat(), nd, esc(note['pending'][:160] or note['text'][:160]))
        elif P.get('last_note'):
            note_html = '<span class="chip warn">no front note; tree updated %s (%s days ago)</span>' % (
                esc(P['last_note']), esc(P['days_silent']))
        else:
            note_html = '<span class="chip bad">none</span>'
        ss = p.sessions_of.get(pn, [])
        if ss:
            sess_html = '<br>'.join('%s <span class="sub">(%s, %s)</span>' % (
                esc((s.get('title') or s.get('id') or '-')[:60]), esc(s.get('folder')), esc(s.get('last_activity')))
                for s in ss[:3])
        else:
            sess_html = '<span class="sub">none</span>'
        nxt = p.next_of_project(pn)
        nxt_html = ('<span class="ref">%s</span> %s' % (esc(nxt.split(':', 1)[1]), esc(p.steps[nxt]['name'][:90]))
                    if nxt else '<span class="sub">no ready step</span>')
        out.append('<tr><td><b>%s</b>%s</td>' % (esc(pn), '' if P['active_milestone'] else '<div class="sub">off active milestones</div>')
                   + '<td class="num">%d/%d / %d%%<div class="bar" style="margin-top:4px"><i style="width:%d%%"></i></div></td>'
                   % (r['done'], r['total'], pc, pc)
                   + '<td class="num">%d</td><td class="num">%d (%d)</td>' % (r['to_decide'], r['stopped'], r['impeded'])
                   + '<td>%s%s</td>' % (', '.join(ms) or '-', ('<div class="sub">slice: %s</div>' % ', '.join(slices)) if slices else '')
                   + '<td class="num">%d%s</td>' % (len(P['outside_milestones']),
                                                   (' / %d in a window' % len(P['after_only'])) if P['after_only'] else '')
                   + '<td>%s</td><td>%s</td><td>%s</td></tr>' % (note_html, sess_html, nxt_html))
    out.append('</tbody></table></div>')
    return '\n'.join(out)


def day_queue_html(p):
    out = []
    owner = [b for b in p.blockers if b['owner']]
    third = [b for b in p.blockers if not b['owner']]
    out.append('<h3>1. Blockers the owner resolves</h3>')
    if owner:
        out.append('<ol class="queue">' + ''.join(
            '<li>[%s] <span class="ref">%s</span> - since %s: %s <span class="sub">resolves: %s / unlocks up to %d step(s), %s</span></li>'
            % (esc(ms_text(b['milestones'])), esc(b['ref']), esc(b['since']), esc(b['what'][:200]), esc(b['resolves']),
               b['steps'], days_text(*b['days'])) for b in owner) + '</ol>')
    else:
        out.append('<p class="sub">none</p>')
    if third:
        out.append('<details><summary>%d impediment(s) waiting on third parties</summary><ol class="queue">%s</ol></details>' % (
            len(third), ''.join('<li>[%s] <span class="ref">%s</span> - %s <span class="sub">resolves: %s / %s</span></li>'
                                % (esc(ms_text(b['milestones'])), esc(b['ref']), esc(b['what'][:160]), esc(b['resolves']),
                                   days_text(*b['days'])) for b in third)))
    out.append('<h3>2. Release words pending</h3>')
    if p.release:
        out.append('<ol class="queue">' + ''.join(
            '<li><span class="ref">%s</span> [%s]: %s%s</li>' % (
                esc(v['ref']), esc(ms_text(v['milestones'])), esc('; '.join(v['tasks'])[:160]),
                '' if v['rest_proved'] else ' <span class="sub">(another proof of the step is still missing)</span>')
            for v in p.release) + '</ol>')
    else:
        out.append('<p class="sub">none</p>')
    out.append('<h3>3. Human proofs</h3>')
    if p.proofs:
        out.append('<ol class="queue">' + ''.join(
            '<li>[%s] <span class="ref">%s</span>%s - %s: %s</li>' % (
                esc(ms_text(x['milestones'])), esc(x['ref']),
                ' <span class="sub">(done; pending proof)</span>' if x['kind'] == 'pending' else '',
                esc(', '.join(x['proofs'])), esc('; '.join(x['tasks'])[:170])) for x in p.proofs) + '</ol>')
    else:
        out.append('<p class="sub">none</p>')
    red, amber = p.light_lines()
    active = [q for q in p.questions if q['active']]
    others = [q for q in p.questions if not q['active']]
    out.append('<h3>4. Round questions (active milestones), by days unlocked per minute</h3>')
    out.append(''.join('<div class="alert">%s</div>' % esc(x) for x in red))
    out.append("<p class=\"sub\">Each one is answered in its project's session; governance only orders them.</p>")
    if active:
        out.append('<ol class="queue">' + ''.join(
            '<li>[%s] <b>%s</b> (%s%s) - %s <span class="sub">unlocks up to %d step(s), %s (%s per minute) / where: %s</span></li>'
            % (esc(', '.join(q['milestones'])), esc(q['id']), esc(q['proj']),
               ', deadline %s' % q['deadline'] if q['deadline'] else '', esc(q['question'][:220]), len(q['unlocks']),
               days_text(*q['days']), num(q['per_minute']), esc(q['where'][:90])) for q in active) + '</ol>')
    else:
        out.append('<p class="sub">none</p>')
    if others:
        out.append('<details><summary>%d question(s) off active milestones</summary><ol class="queue">%s</ol></details>' % (
            len(others), ''.join('<li>[%s] <b>%s</b> (%s) - %s <span class="sub">%s</span></li>' % (
                esc(ms_text(q['milestones'])), esc(q['id']), esc(q['proj']), esc(q['question'][:160]),
                days_text(*q['days'])) for q in others)))
    out.append('<h3>5. Alerts</h3>')
    alerts = [a for a in p.d['alerts'] if ' late: ' not in a]
    late = [a for a in p.d['alerts'] if ' late: ' in a]
    out.append(''.join('<div class="alert">%s</div>' % esc(a) for a in alerts))
    out.append(''.join('<div class="notice">%s</div>' % esc(a) for a in amber))
    out.append('<details><summary>%d late step(s) (estimate passed)</summary><ul class="list">%s</ul></details>'
               % (len(late), ''.join('<li>%s</li>' % esc(a) for a in late)))
    out.append('<h3>6. Sessions outside the rules</h3>')
    if p.sessions is None:
        out.append('<p class="sub">no sessions file: not checked</p>')
    elif p.session_alerts:
        out.append(''.join('<div class="notice">%s</div>' % esc(a) for a in p.session_alerts))
    else:
        out.append('<p class="sub">none</p>')
    return '\n'.join(out)


def sprint_html(p):
    sp, st = p.sprint, p.sprint_state
    n, days = p.sprint_day()
    out = []
    head = 'Sprint %s' % esc(sp['fields'].get('Sprint', '-'))
    if n:
        head += ' / %s to %s / day %d of %d' % (p.sprint_start, p.sprint_turn, n, days)
    out.append('<p>%s. <span class="sub">The turn is the day the weekly limit of the plan renews.</span></p>' % head)
    u = p.usage
    kp = []
    weekly = u.get('weekly') or {}
    if weekly:
        kp.append('<div class="kpi"><b>%s%%</b><span>weekly limit used / renews %s</span></div>'
                  % (esc(weekly.get('used_pct')), esc((weekly.get('renews_at') or '-')[:16])))
        for model, pc in sorted((weekly.get('by_model') or {}).items()):
            kp.append('<div class="kpi"><b>%s%%</b><span>weekly limit used (%s)</span></div>' % (esc(pc), esc(model)))
    if u.get('extra'):
        ex = u['extra']
        kp.append('<div class="kpi"><b>%s %s</b><span>extra usage of %s %s (%s%%)</span></div>' % (
            num(ex.get('spent')), esc(ex.get('currency', '')), num(ex.get('limit')), esc(ex.get('currency', '')),
            esc(ex.get('pct'))))
    kp.append("<div class=\"kpi\"><b>%g h</b><span>owner's hours planned in the sprint, decisions only</span></div>"
              % p.opts.owner_hours)
    if st['production'] is not None:
        kp.append('<div class="kpi"><b>%s d</b><span>days of steps out of "to decide" since the turn = %s d per planned '
                  'hour</span></div>' % (num(st['days_decided'], 1), num(st['production'])))
    else:
        kp.append('<div class="kpi"><b>-</b><span>decision production: measured from the turn\'s measure '
                  '(--sprint-start)</span></div>')
    out.append('<div class="kpis">' + ''.join(kp) + '</div>')
    slices = [mk for mk in p.d['milestones'] if mk.get('slice')]
    if slices:
        out.append('<h3>Token slices</h3><div class="scroll"><table><thead><tr><th>Milestone</th><th>Slice</th>'
                   '<th class="r">Today</th><th class="r">Consumption</th></tr></thead><tbody>' + ''.join(
                       '<tr><td>%s</td><td class="num">%s</td><td class="num r">%s</td><td class="num r">%s</td></tr>' % (
                           esc(mk['id']), esc(' / '.join('%d%%%s' % (s['percent'], ' until %s' % s['until'] if s['until'] else '')
                                                         for s in mk['slice'])),
                           ('%d%%' % round(mk['slice_today'] * 100)) if mk.get('slice_today') else '-', num(mk.get('consumption')))
                       for mk in slices) + '</tbody></table></div>')
    out.append('<h3>Sprint batch: planned vs done</h3>')
    if st['batch']:
        out.append('<div class="scroll"><table><thead><tr><th>Milestone</th><th>Front</th><th>Step</th><th>Estimate</th>'
                   '<th>State today</th><th>Rung</th></tr></thead><tbody>' + ''.join(
                       '<tr><td>%s</td><td>%s</td><td><span class="ref">%s</span> %s</td><td class="num">%s</td><td>%s</td><td>%s</td></tr>'
                       % (esc(b['milestone']), esc(b['project']), esc(b['step']), esc((p.steps.get(b['ref']) or {}).get('name', '')[:80]),
                          esc(b['estimate']), esc(b['state']), esc(b['rung'] or '-')) for b in st['batch']) + '</tbody></table></div>')
    else:
        out.append('<p class="sub">no batch table in the sprint file (or no sprint file): the sprint still waits for the '
                   "owner's yes.</p>")
    if st['ready_at_turn']:
        done = sum(1 for x in st['ready_at_turn'] if x['done'])
        out.append('<h3>Ready at the turn: %d of %d done</h3><ul class="list">%s</ul>' % (
            done, len(st['ready_at_turn']), ''.join('<li><span class="ref">%s</span> %s - %s</li>' % (
                esc(x['ref']), esc(x['name'][:80]), esc(x['state'])) for x in st['ready_at_turn'])))
    if st['delta']:
        out.append('<h3>What moved since the turn (per milestone)</h3><div class="scroll"><table><thead><tr><th>Milestone</th>'
                   '<th class="r">Done</th><th class="r">Ready</th><th class="r">To decide</th><th class="r">Days decided</th>'
                   '</tr></thead><tbody>' + ''.join(
                       '<tr><td>%s</td><td class="num r">%+d</td><td class="num r">%+d</td><td class="num r">%+d</td><td class="num r">%s</td></tr>'
                       % (esc(m), v['done'], v['ready'], v['to_decide'], num(v['days_decided'], 1)) for m, v in st['delta'].items())
                   + '</tbody></table></div>')
    out.append('<p class="sub">Blockers opened in the sprint: %d / resolved: %d / findings recorded: %d.</p>'
               % (len(st['opened']), len(st['resolved']), len(st['findings'])))
    if st['findings']:
        out.append('<details><summary>findings of the sprint</summary><ul class="list">%s</ul></details>' % ''.join(
            '<li>%s <span class="ref">%s</span> [%s]: %s</li>' % (esc(a['date']), esc(a['ref']), esc(ms_text(a['milestones'])),
                                                                 esc(a['what'][:180])) for a in st['findings'][:20]))
    return '\n'.join(out)


def sections_h3(block):
    """Cut a block into sections at its <h3> headings: [(title, body)]."""
    parts = re.split(r'<h3>(.*?)</h3>', block)
    out = [('', parts[0])] if parts[0].strip() else []
    for i in range(1, len(parts), 2):
        out.append((parts[i], parts[i + 1]))
    return out


def deeper(ident, title, body, hint=''):
    return ('<details class="deep" id="%s"><summary><b>%s</b>%s</summary><div class="body">%s</div></details>'
            % (ident, title, (' <span class="sub">%s</span>' % hint) if hint else '', body))


def project_cards(p):
    """One card per project, grouped by the charter's Product; with --pages each one opens the board on that project."""
    groups, order = {}, []
    for pn in sorted(p.d['projects']):
        product = p.d['projects'][pn]['charter'].get('Product') or 'Other projects'
        if product not in groups:
            groups[product] = []
            order.append(product)
        groups[product].append(pn)
    pages = getattr(p.opts, 'pages', False)
    out = []
    for product in order:
        cards = []
        for pn in groups[product]:
            r = p.d['projects'][pn]['summary']
            pc = round(100 * r['done'] / r['total']) if r['total'] else 0
            chips = []
            if r['to_decide']:
                chips.append('<span class="chip warn">%d to decide</span>' % r['to_decide'])
            if r['stopped']:
                chips.append('<span class="chip bad">%d stopped</span>' % r['stopped'])
            if r['ready']:
                chips.append('<span class="chip ok">%d ready</span>' % r['ready'])
            inner = ('<b>%s</b><span class="pct"><span class="bar"><i style="width:%d%%"></i></span>'
                     '<span class="num sub">%d/%d</span></span><span>%s</span>'
                     % (esc(pn), pc, r['done'], r['total'], ' '.join(chips) or '<span class="sub">up to date</span>'))
            cards.append('<a class="proj" href="board.html#%s">%s</a>' % (esc(pn), inner) if pages
                         else '<div class="proj">%s</div>' % inner)
        out.append('<h3>%s</h3><div class="projs">%s</div>' % (esc(product), ''.join(cards)))
    return ''.join(out)


def panel_html(p):
    """The panel in three levels: at the DOOR, what waits for the owner and one line per milestone and per
    project (with --pages, also the doors to the board and the three queues); to GO DEEPER, each milestone and
    each section opens in place; a PROJECT opens on the board. Nothing left the page: it only changed level."""
    d = p.d
    tot = sum(P['summary']['total'] for P in d['projects'].values())
    done = sum(P['summary']['done'] for P in d['projects'].values())
    n, days = p.sprint_day()
    pages = getattr(p.opts, 'pages', False)
    back = getattr(p.opts, 'back_link', None)
    parts = ['<!doctype html>', '<html lang="en">', '<head>', '<meta charset="utf-8">',
             '<meta name="viewport" content="width=device-width, initial-scale=1">',
             '<!-- generated by runtime/portfolio/panel.py on %s - do not edit -->' % esc(d['today']),
             '<title>Portfolio panel</title>', '<style>%s</style>' % CSS, '</head>', '<body>', '<main>']
    if back:
        parts.append('<p class="sub"><a href="%s">&larr; %s</a></p>' % (esc(back), esc(getattr(p.opts, 'back_label', None) or 'Map')))
    parts.append('<h1>Portfolio panel</h1><p class="sub">Generated from the trees on %s%s / %d projects, %d/%d steps (%d%%)</p>' % (
        esc(d['today']), (' / sprint %s, day %d of %d' % (esc(p.sprint['fields'].get('Sprint', '-')), n, days)) if n else '',
        len(d['projects']), done, tot, round(100 * done / tot) if tot else 0))

    # level 1 - the doors
    if pages:
        to_decide = sum(P['summary']['to_decide'] for P in d['projects'].values())
        ready = [r for r, it in p.steps.items() if it.get('ready') and not it.get('done')]
        impeded = sum(P['summary']['impeded'] for P in d['projects'].values())
        parts.append(
            '<div class="doors">'
            '<a class="door" href="board.html"><span class="lab">Where each project stands</span><b>Project board</b>'
            '<span class="sub">%d project(s) as a tree / <b class="num">%d</b> step(s) waiting for a decision</span></a>'
            '<a class="door" href="exec-queue.html"><span class="lab">What to code, in which order</span><b>Execution queue</b>'
            '<span class="sub"><b class="num">%d</b> step(s) ready / <b class="num">%d</b> free now (one per project)</span></a>'
            '<a class="door" href="decision-queue.html"><span class="lab">What to decide, in which order</span>'
            '<b>Decision queue</b><span class="sub">the free decisions per project, aligned with one another</span></a>'
            '<a class="door" href="dependency-queue.html"><span class="lab">What to resolve first</span>'
            '<b>Dependency queue</b><span class="sub"><b class="num">%d</b> open impediment(s), as a chain / '
            '<b class="num">%d</b> step(s) held by them</span></a></div>'
            % (len(d['projects']), to_decide, len(ready), len({r.split(':')[0] for r in ready}), len(p.blockers), impeded))

    # level 1 - what waits for the owner (each number opens its section)
    n_block = sum(1 for b in p.blockers if b['owner'] and b['active'])
    n_quest = sum(1 for q in p.questions if q['active'])
    tiles = [(n_block, 'blockers on an active milestone the owner resolves', 'sec-1', 'bad' if n_block else 'ok'),
             (n_quest, 'open questions holding an active milestone', 'sec-4', 'warn' if n_quest else 'ok'),
             (len(p.release), 'release words pending', 'sec-2', 'warn' if p.release else 'ok'),
             (len(p.proofs), 'proofs that need a human eye', 'sec-3', 'warn' if p.proofs else 'ok')]
    parts.append('<h2>What waits for the owner</h2><div class="kpis">' + ''.join(
        '<a class="kpi %s" href="#%s"><b>%d</b><span>%s</span></a>' % (c, a, v, esc(t)) for v, t, a, c in tiles) + '</div>')

    # level 1 -> 2 - milestones: one line each; the whole card opens in place
    parts.append('<h2>Milestones - what is left, does it fit, what holds it</h2>')
    parts.append('<p class="sub">One line per milestone; open it for the whole card. Light = coverage of the decision '
                 'stock in sprints (red &lt; 1, amber 1 to 2, green from 2). "In tokens" = the slice\'s capacity until the '
                 'deadline against the days of steps left; "by the deadline" = the critical path against the days to the '
                 'deadline.</p>')
    for group in ([mk for mk in d['milestones'] if not mk.get('after_window')],
                  [mk for mk in d['milestones'] if mk.get('after_window')]):
        for mk in group:
            r = mk['summary']
            pc = round(100 * r['done'] / r['total']) if r['total'] else 0
            deadline = read_date(mk.get('deadline'))
            when = ('%s / %d days' % (deadline.isoformat(), mk['days_to_deadline'])
                    if deadline and mk.get('days_to_deadline') is not None else 'deadline to decide')
            fit = ('<span class="chip %s">%s by the deadline</span>'
                   % ('ok' if mk['fit'] == 'fits' else ('warn' if mk['fit'] == 'may not fit' else 'bad'), esc(mk['fit']))
                   if mk.get('fit') else '')
            parts.append('<details class="mline" id="m-%s"><summary><span class="dot %s" title="light: %s"></span>'
                         '<span class="id num">%s</span><span class="name">%s</span><span class="sub num when">%s</span>'
                         '<span class="pct"><span class="bar"><i style="width:%d%%"></i></span><span class="num sub">%d%%</span></span>'
                         '%s</summary>%s</details>'
                         % (esc(mk['id']), LIGHT_CLASS.get(mk.get('light'), 'null'), esc(mk.get('light') or 'none'),
                            esc(mk['id']), esc(mk['name']), esc(when), pc, pc, fit, milestone_card(mk, p)))

    # level 1 -> 3 - projects
    parts.append('<h2>Projects</h2>')
    if pages:
        parts.append('<p class="sub">A project opens the board on it: its subjects, its open steps and the prompt to '
                     'answer its decisions.</p>')
    parts.append(project_cards(p))

    # level 2 - to go deeper: every section closed until it is needed
    parts.append('<h2>To go deeper - day queue of %s</h2>' % esc(d['today']))
    parts.append('<p class="sub">What the owner\'s hours buy most, in this order (the same content is in DAY-QUEUE.md); '
                 'then the detail of the projects, the sprint and the measure.</p>')
    for i, (title, body) in enumerate(sections_h3(day_queue_html(p)), 1):
        parts.append(deeper('sec-%d' % i, title or 'Day queue', body, 'day queue'))
    notes = ''
    if p.gov_notes:
        notes = '<h3>Last governance notes</h3><ul class="list">%s</ul>' % ''.join(
            '<li>%s / %s: %s</li>' % (g['date'].isoformat(), esc(g['subject'][:90]), esc(g['pending'][:200] or g['text'][:200]))
            for g in reversed(p.gov_notes))
    parts.append(deeper('sec-projects', 'Projects table', projects_table(p) + notes,
                        'the fronts\' notes, the open sessions, the next step'))
    parts.append(deeper('sec-sprint', 'Sprint', sprint_html(p), 'the batch planned against done, the slices'))
    active = [mk for mk in d['milestones'] if mk.get('active')]
    lights = ' / '.join('%s %s' % (mk['id'], mk.get('light') or 'no light') for mk in active) or 'no active milestone'
    parts.append(deeper('sec-measure', 'How the measure is made',
                        '<p class="sub">Capacity %g days of steps per sprint / portfolio velocity %s / checker errors and '
                        'alerts %d / %d / %s</p>' % (p.capacity, num(p.factor), len(d['errors']), len(d['alerts']), esc(lights))))
    if d['errors']:
        parts.append('<details class="deep" id="sec-errors" open><summary><b>Format errors</b></summary><div class="body">%s'
                     '</div></details>' % ''.join('<div class="alert">%s</div>' % esc(e) for e in d['errors']))
    collected = sorted({x for x in ((p.usage or {}).get('collected_at'), (p.sessions or {}).get('collected_at')) if x})
    parts.append('<footer>Sources: the data folder through runtime/portfolio/check_tree.py, the fronts\' notes, the sprint '
                 'file, the plan\'s usage and the open sessions%s. Generated by runtime/portfolio/panel.py on %s - nobody '
                 'types a number here. A private page: republish it at the same address.</footer>'
                 % ((' (collected on %s)' % esc(', '.join(collected))) if collected else '', esc(d['today'])))
    parts += ['</main>', '</body>', '</html>']
    return '\n'.join(parts) + '\n'


# ---------------------------------------------------------------- the day queue in Markdown

def day_queue_md(p):
    d = p.d
    n, days = p.sprint_day()
    L = ['# Day queue - %s' % d['today'], '', GENERATED % d['today'], '']
    L.append((('Sprint %s, day %d of %d, turn on %s. ' % (p.sprint['fields'].get('Sprint', '-'), n, days, p.sprint_turn))
              if n else '') + 'Order: blockers -> release words -> human proofs -> round questions -> alerts and '
             'sessions outside the rules. At most five minutes of reading.')
    L.append('')
    lights = []
    for mk in d['milestones']:
        if mk.get('after_window'):
            continue
        s = '%s %s' % (mk['id'], (mk.get('light') or 'no light').upper())
        if mk.get('coverage') is not None:
            s += ' (%s)' % num(mk['coverage'])
        if p.fit[mk['id']]['tokens']:
            s += ', %s in tokens' % p.fit[mk['id']]['tokens']
        if mk.get('active'):
            s += ', machine %d step(s) = %s' % (p.machine[mk['id']]['steps'], days_text(*p.machine[mk['id']]['days']))
        lights.append(s)
    L.append('**Lights**: %s.' % (' / '.join(lights) or 'no milestone'))
    weekly = (p.usage or {}).get('weekly') or {}
    if weekly:
        line = '**Plan**: weekly %s%% used (renews %s)' % (weekly.get('used_pct', '-'), weekly.get('renews_at', '-'))
        ex = p.usage.get('extra')
        if ex:
            line += '; extra %s of %s %s' % (num(ex.get('spent')), num(ex.get('limit')), ex.get('currency', ''))
        L.append(line.rstrip() + '.')
    L.append('')
    L.append('## 1. Blockers the owner resolves')
    L.append('')
    owner = [b for b in p.blockers if b['owner']]
    for i, b in enumerate(owner, 1):
        L.append('%d. [%s] `%s` - since %s: %s / **resolves**: %s / unlocks up to %d step(s), %s'
                 % (i, ms_text(b['milestones']), b['ref'], b['since'], b['what'], b['resolves'], b['steps'],
                    days_text(*b['days'])))
    if not owner:
        L.append('- none')
    third = [b for b in p.blockers if not b['owner']]
    if third:
        L.append('')
        L.append('Waiting on third parties (%d):' % len(third))
        L.append('')
        for b in third:
            L.append('- [%s] `%s` - %s / resolves: %s / %s' % (ms_text(b['milestones']), b['ref'], b['what'][:160],
                                                             b['resolves'], days_text(*b['days'])))
    L.append('')
    L.append('## 2. Release words pending')
    L.append('')
    for v in p.release:
        L.append('- `%s` [%s]: %s%s' % (v['ref'], ms_text(v['milestones']), '; '.join(v['tasks']),
                                       '' if v['rest_proved'] else ' (another proof of the step is still missing)'))
    if not p.release:
        L.append('- none')
    L.append('')
    L.append('## 3. Human proofs')
    L.append('')
    for x in [x for x in p.proofs if x['active']]:
        L.append('- [%s] `%s`%s - %s: %s' % (ms_text(x['milestones']), x['ref'],
                                            ' (done; pending proof)' if x['kind'] == 'pending' else '',
                                            ', '.join(x['proofs']), '; '.join(x['tasks'])))
    off = [x for x in p.proofs if not x['active']]
    if off:
        L.append('- off active milestones (%d): %s' % (len(off), ', '.join(
            '`%s`%s' % (x['ref'], ' (pending proof)' if x['kind'] == 'pending' else '') for x in off)))
    if not p.proofs:
        L.append('- none')
    L.append('')
    L.append('## 4. Round questions (active milestones), by days unlocked per minute')
    L.append('')
    red, amber = p.light_lines()
    for x in red:
        L.append('**%s.**' % x)
        L.append('')
    L.append("Each one is answered in its project's session; governance only orders them and says where.")
    L.append('')
    active = [q for q in p.questions if q['active']]
    for i, q in enumerate(active, 1):
        extra = ', deadline %s' % q['deadline'] if q['deadline'] else ''
        L.append('%d. [%s] **%s** (%s%s) - %s / unlocks up to %d step(s), %s (%s per minute) / where: %s'
                 % (i, ', '.join(q['milestones']), q['id'], q['proj'], extra, q['question'], len(q['unlocks']),
                    days_text(*q['days']), num(q['per_minute']), q['where']))
    if not active:
        L.append('- none')
    others = [q for q in p.questions if not q['active']]
    if others:
        L.append('')
        L.append('Off active milestones (%d): %s' % (len(others), ' / '.join(
            '%s (%s, %s)' % (q['id'], q['proj'], days_text(*q['days'])) for q in others)))
    L.append('')
    L.append('## 5. Alerts')
    L.append('')
    for a in d['alerts']:
        if ' late: ' not in a:
            L.append('- %s' % a)
    for a in amber:
        L.append('- %s' % a)
    late = [a for a in d['alerts'] if ' late: ' in a]
    L.append('- %d late step(s) (estimate passed)%s' % (len(late), (': ' + ', '.join(a.split(' late: ')[0] for a in late))
                                                       if late else ''))
    L.append('')
    L.append('## 6. Sessions outside the rules')
    L.append('')
    if p.sessions is None:
        L.append('- no sessions file: not checked')
    for a in p.session_alerts:
        L.append('- %s' % a)
    if p.sessions is not None and not p.session_alerts:
        L.append('- none')
    L.append('')
    return '\n'.join(L)


# ---------------------------------------------------------------- main

def write(path, text):
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


def main(argv=None):
    if hasattr(sys.stdout, 'reconfigure'):
        try:
            sys.stdout.reconfigure(encoding='utf-8')
        except (ValueError, OSError):
            pass
    ap = argparse.ArgumentParser(description='Generate the day queue, the panel and the decision views of a portfolio.')
    ap.add_argument('folder', help='the data folder: <project>.md files and milestones.md')
    ap.add_argument('--out', required=True, help='the governance folder the outputs go to')
    ap.add_argument('--today', help='YYYY-MM-DD (default: the system date)')
    ap.add_argument('--notes', help="the fronts' notes file")
    ap.add_argument('--usage', help="the plan's usage (JSON)")
    ap.add_argument('--sessions', help='the open sessions and the project folders (JSON)')
    ap.add_argument('--sprint', help='the current sprint file (Markdown)')
    ap.add_argument('--sprint-start', help="the measure written at the sprint turn (JSON)")
    ap.add_argument('--write-sprint-start', help="write today's measure, reduced, as the turn's measure (JSON)")
    ap.add_argument('--capacity', type=float, default=check_tree.CAPACITY,
                    help='estimated days of steps the portfolio finishes per sprint (default %g)' % check_tree.CAPACITY)
    ap.add_argument('--owner-hours', type=float, default=OWNER_HOURS,
                    help="the owner's decision hours per sprint (default %g)" % OWNER_HOURS)
    ap.add_argument('--minutes-per-decision', type=float, default=MINUTES_PER_DECISION,
                    help='minutes of the owner per question or blocker (default %g)' % MINUTES_PER_DECISION)
    ap.add_argument('--owner', default=OWNER_WORDS,
                    help='comma-separated words that mark a "Resolves" as the owner\'s (default "%s")' % OWNER_WORDS)
    ap.add_argument('--pages', action='store_true',
                    help='also generate the project board and the execution, decision and dependency queues, and put '
                         'their doors on the panel')
    ap.add_argument('--back-link', help='a link shown above the title, back to the entry page of the base (its map)')
    ap.add_argument('--back-label', default='Map', help='the text of --back-link (default "Map")')
    ap.add_argument('--order', help="--pages: the owner's confirmed order of the projects (one project per line)")
    ap.add_argument('--rules', help="--pages: the case's own lines, appended to every copied prompt")
    ap.add_argument('--tabs', help="--pages: the dependency queue's tabs rule file")
    ap.add_argument('--events', help="--pages: the case's event log, carried by every copied command (runtime/events)")
    ap.add_argument('--session-words', default=check_tree.SESSION_WORDS,
                    help='comma-separated words that say "another session resolves it" in an impediment\'s "Resolves" '
                         '(default "%s")' % check_tree.SESSION_WORDS)
    args = ap.parse_args(argv)
    today = check_tree.read_date(args.today) if args.today else datetime.date.today()
    if today is None:
        print('--today "%s" is not YYYY-MM-DD' % args.today)
        return 2
    if not os.path.isdir(args.folder):
        print('folder not found: %s' % args.folder)
        return 2
    if args.capacity <= 0 or args.owner_hours <= 0 or args.minutes_per_decision <= 0:
        print('--capacity, --owner-hours and --minutes-per-decision must be above 0')
        return 2
    for opt in ('notes', 'usage', 'sessions', 'sprint', 'sprint_start', 'order', 'rules', 'tabs'):
        path = getattr(args, opt)
        if path and not os.path.isfile(path):
            print('--%s: file not found: %s' % (opt.replace('_', '-'), path))
            return 2
    try:
        usage, sessions, start = read_json(args.usage), read_json(args.sessions), read_json(args.sprint_start)
    except ValueError as exc:
        print('not valid JSON: %s' % exc)
        return 2

    d = measure(args.folder, today, args.capacity, args.notes, args.session_words)
    notes, gov = read_notes(args.notes, list(d['projects']))
    p = Panel(d, args, notes, gov, read_sprint(args.sprint), start, sessions, usage)

    queue = os.path.join(args.out, 'DAY-QUEUE.md')
    page = os.path.join(args.out, 'panel', 'index.html')
    write(queue, day_queue_md(p))
    write(page, panel_html(p))
    rows = decision_view.write_views(d, args.folder, os.path.join(args.out, 'panel', 'decisions'))
    if args.pages:
        import board
        import decision_queue
        import dependency_queue
        import exec_queue
        import queue_common
        pf = queue_common.Portfolio(args, today, board.__file__)
        for tool in (board, exec_queue, decision_queue, dependency_queue):
            tool.generate(pf.sibling(tool))
    if args.write_sprint_start:
        write(args.write_sprint_start, json.dumps(sprint_start(d), ensure_ascii=True, indent=1) + '\n')
        print('sprint-start measure: %s' % args.write_sprint_start)
    print('day queue: %s / panel: %s / decision views: %d project(s) + INDEX.md' % (queue, page, len(rows)))
    print('milestones: ' + (' / '.join('%s %d/%d %s tokens=%s deadline=%s' % (
        mk['id'], mk['summary']['done'], mk['summary']['total'], mk.get('light') or '-',
        p.fit[mk['id']]['tokens'] or '-', mk.get('fit') or '-') for mk in d['milestones'] if mk.get('active')) or 'none active'))
    print('owner blockers: %d / third parties: %d / questions on active milestones: %d / release words: %d / '
          'human proofs: %d / session alerts: %d / checker: %d error(s), %d alert(s)'
          % (sum(1 for b in p.blockers if b['owner']), sum(1 for b in p.blockers if not b['owner']),
             sum(1 for q in p.questions if q['active']), len(p.release), len(p.proofs), len(p.session_alerts),
             len(d['errors']), len(d['alerts'])))
    return 1 if d['errors'] else 0


if __name__ == '__main__':
    sys.exit(main())
