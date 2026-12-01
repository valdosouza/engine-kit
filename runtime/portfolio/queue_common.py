#!/usr/bin/env python3
"""queue_common.py - what the project board and the three work queues share (engine-kit runtime).

The board (board.py, T133) and the queues (exec_queue.py T134, decision_queue.py T135,
dependency_queue.py T136) are pages generated from the same measure the checker derives
(check_tree.py, in-process). This module holds what they share and nothing else:

  - the portfolio loaded once: the measure, every step by `<project>:<step>`, who waits for whom;
  - ONE precedence order for work across projects (`Portfolio.ordered`);
  - the stamp of a step: a fingerprint of its structure, so a session can tell that the step it
    was handed is still the step in the tree;
  - the session locks: one small JSON file per key, created exclusively, so two sessions cannot
    take the same project, decision round or dependency;
  - the page skeleton: one self-contained HTML page per tool (no external resource), light and
    dark, with a button that copies the prompt that opens the session.

Nothing here measures or decides: every number comes from the trees through the checker.

Python 3.8+, standard library only; runs under `python -I`. No CLI of its own.
"""

import argparse
import copy
import datetime
import hashlib
import html
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import check_tree  # noqa: E402

EVENTS_DIR = os.path.join(os.path.dirname(HERE), 'events')
if EVENTS_DIR not in sys.path:
    sys.path.insert(0, EVENTS_DIR)

import events as event_log  # noqa: E402

session_id = event_log.session_id
minutes_since = event_log.minutes_since
days_between = event_log.days_between

OWNER_WORDS = 'owner,release word'
TABS_FILE = '_dependency-tabs.md'
PAGES =[('index.html', 'Panel'), ('board.html', 'Project board'), ('exec-queue.html', 'Execution queue'),
         ('decision-queue.html', 'Decision queue'), ('dependency-queue.html', 'Dependency queue')]
NO_MILESTONE = (True, True, '9999-12-31', 'zz')     # sorts after every milestone
RE_TASK = re.compile(r'\.T\d+$')


def esc(x):
    return html.escape(str(x if x is not None else '-'), quote=True)


def step_of(item_id):
    """ORD.E2.P3.T1 -> ORD.E2.P3 (a stage or a subject id comes back unchanged)."""
    parts = item_id.split('.')
    return '.'.join(parts[:3]) if len(parts) >= 3 else item_id


def days_text(est):
    if not est:
        return '-'
    lo, hi = est
    return '%g d' % lo if lo == hi else '%g-%g d' % (lo, hi)


def short(text, n):
    text = ' '.join((text or '').split())
    return text if len(text) <= n else text[:n - 3].rstrip() + '...'


def now_text():
    return datetime.datetime.now().strftime('%Y-%m-%d %H:%M')


def quote_arg(text):
    text = str(text)
    return '"%s"' % text if re.search(r'\s', text) else text


# ---------------------------------------------------------------- the command line every tool shares

def base_parser(description):
    ap = argparse.ArgumentParser(description=description)
    ap.add_argument('folder', help='the data folder: <project>.md files and milestones.md')
    ap.add_argument('--out', required=True, help='the governance folder; the pages go to <out>/panel/')
    ap.add_argument('--today', help='YYYY-MM-DD (default: the system date)')
    ap.add_argument('--capacity', type=float, default=check_tree.CAPACITY,
                    help='estimated days of steps the portfolio finishes per sprint (default %g)' % check_tree.CAPACITY)
    ap.add_argument('--notes', help="the fronts' notes file (the checker's silent-project alert)")
    ap.add_argument('--order', help="the owner's confirmed order of the projects: a text file, one project per line")
    ap.add_argument('--rules', help="a text file with the case's own lines, appended to every copied prompt")
    ap.add_argument('--session-words', default=check_tree.SESSION_WORDS,
                    help='comma-separated words that say "another session resolves it" in an impediment\'s '
                         '"Resolves" (default "%s")' % check_tree.SESSION_WORDS)
    # the two below only change the dependency queue; every tool accepts them, so one copied command line
    # (and the pages one tool regenerates for another) carries the same options everywhere
    ap.add_argument('--owner', default=OWNER_WORDS,
                    help='comma-separated words that mark a "Resolves" as the owner\'s (default "%s")' % OWNER_WORDS)
    ap.add_argument('--tabs', help='the dependency queue\'s tabs rule file (default: <data-dir>/%s; without it, one tab)'
                                   % TABS_FILE)
    ap.add_argument('--events', help='the case\'s event log (a .jsonl file outside the kit): --start, --check and '
                                     '--release append one line each (runtime/events); without it nothing is recorded')
    return ap


def read_args(ap, argv):
    """Parse and check; returns (args, today) or (None, exit code)."""
    args = ap.parse_args(argv)
    today = check_tree.read_date(args.today) if args.today else datetime.date.today()
    if today is None:
        print('--today "%s" is not YYYY-MM-DD' % args.today)
        return None, 2
    if not os.path.isdir(args.folder):
        print('folder not found: %s' % args.folder)
        return None, 2
    if args.capacity <= 0:
        print('--capacity must be above 0')
        return None, 2
    for opt in ('notes', 'order', 'rules', 'tabs'):
        path = getattr(args, opt, None)
        if path and not os.path.isfile(path):
            print('--%s: file not found: %s' % (opt, path))
            return None, 2
    return args, today


def reconfigure_stdout():
    if hasattr(sys.stdout, 'reconfigure'):
        try:
            sys.stdout.reconfigure(encoding='utf-8')
        except (ValueError, OSError):
            pass


def write(path, text):
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


# ---------------------------------------------------------------- the portfolio, loaded once

def measure(data_dir, today, capacity, notes, session_words=None):
    """The checker's --json, computed in-process, as plain JSON values."""
    words = check_tree.split_words(session_words) if session_words is not None else None
    projects, milestones, count, errors, alerts, warnings, _ = check_tree.run_check(
        data_dir, today, capacity, notes, session_words=words)
    data = check_tree.to_json(projects, milestones, today, errors, alerts, warnings, capacity,
                              count.portfolio_velocity, count.rule_from)
    return json.loads(json.dumps(data, default=str))


def read_order(path, names):
    """The owner's confirmed order: one project per line; list marks, backticks and `#` comments are ignored."""
    out = []
    if not path:
        return out
    with open(path, encoding='utf-8') as f:
        for line in f:
            name = re.sub(r'^\s*(?:[-*]|\d+[.)])\s*', '', line.split('#')[0]).strip().strip('`').strip()
            if name in names and name not in out:
                out.append(name)
    return out


class Portfolio:
    def __init__(self, args, today, script):
        self.args = args
        self.script = os.path.abspath(script)
        self.data_dir = os.path.abspath(args.folder)
        self.out = os.path.abspath(args.out)
        self.panel_dir = os.path.join(self.out, 'panel')
        self.d = measure(self.data_dir, today, args.capacity, args.notes, args.session_words)
        self.events_path = os.path.abspath(args.events) if getattr(args, 'events', None) else None
        if self.events_path:            # every measure taken with --events records what changed in the trees
            import tree_events
            _, note = tree_events.record(self.d, self.events_path, session_for=self.session_for, data_dir=self.data_dir)
            if 'not compared' in note:
                print(note)
        self.today = self.d['today']
        self.steps, self.tree_order = {}, {}
        for pn, P in self.d['projects'].items():
            for i, (sid, it) in enumerate(P['items'].items()):
                if it['kind'] == 'step' and 'rung' in it:
                    it['proj'], it['id'], it['ref'] = pn, sid, '%s:%s' % (pn, sid)
                    self.steps[it['ref']] = it
                    self.tree_order[it['ref']] = i
        self.project_order = read_order(args.order, self.d['projects'])
        self.rules = ''
        if args.rules:
            with open(args.rules, encoding='utf-8') as f:
                self.rules = f.read().strip()
        self.owner_words = [w.strip().lower() for w in (getattr(args, 'owner', None) or OWNER_WORDS).split(',')
                            if w.strip()]
        self.tabs_path = getattr(args, 'tabs', None) or os.path.join(self.data_dir, TABS_FILE)
        self.milestones = dict((mk['id'], mk) for mk in self.d['milestones'])
        self.milestones_of = {}
        for mk in self.d['milestones']:
            for ref in mk['steps']:
                self.milestones_of.setdefault(ref, []).append(mk['id'])
        self.payer = dict((ref, min(ms, key=self.milestone_key)) for ref, ms in self.milestones_of.items())
        self.dependents = {}
        for ref, it in self.steps.items():
            for dep in it.get('dependencies') or []:
                for target in self.steps_below(dep['project'], dep['id']):
                    if target != ref:
                        self.dependents.setdefault(target, set()).add(ref)
            for around in it.get('pending_around') or []:
                self.dependents.setdefault(around, set()).add(ref)

    # --- reading the tree
    def milestone_key(self, mid):
        mk = self.milestones[mid]
        return (not mk.get('active'), bool(mk.get('after_window')), mk.get('deadline') or '9999-12-31', mid)

    def steps_below(self, proj, iid):
        """The steps an item stands for: itself, the step of a task, or every step of a stage or subject."""
        P = self.d['projects'].get(proj)
        if not P:
            return []
        if RE_TASK.search(iid):
            iid = iid.rsplit('.', 1)[0]
        it = P['items'].get(iid)
        if it is None:
            return []
        if it['kind'] == 'step':
            return ['%s:%s' % (proj, iid)] if '%s:%s' % (proj, iid) in self.steps else []
        return [r for r, s in self.steps.items() if s['proj'] == proj and s['id'].startswith(iid + '.')]

    def open_steps_of(self, proj, iid):
        """The steps still open behind a cited item; None when the item is not in that project's tree."""
        P = self.d['projects'].get(proj)
        if not P:
            return None
        if RE_TASK.search(iid):
            it = self.steps.get('%s:%s' % (proj, step_of(iid)))
            task = next((t for t in (it or {}).get('tasks', []) if t['id'] == iid), None)
            if it is None or task is None:
                return None
            return [] if (task.get('done') or it.get('done')) else [it['ref']]
        if iid not in P['items']:
            return None
        return [r for r in self.steps_below(proj, iid) if not self.steps[r].get('done')]

    def unlocks(self, ref):
        """The open steps that wait on `ref`, in cascade."""
        seen, stack = set(), list(self.dependents.get(ref, ()))
        while stack:
            r = stack.pop()
            if r in seen or r not in self.steps or self.steps[r].get('done'):
                continue
            seen.add(r)
            stack.extend(self.dependents.get(r, ()))
        return seen

    def owner_resolves(self, text):
        low = (text or '').lower()
        return any(re.search(r'\b%s\b' % re.escape(w), low) for w in self.owner_words)

    def repository(self, proj):
        return self.d['projects'][proj]['charter'].get('Repository') or '(not in the charter)'

    def tree_file(self, proj):
        return os.path.join(self.data_dir, proj + '.md')

    def project_key(self, proj):
        order = self.project_order
        return (order.index(proj) if proj in order else len(order), proj)

    def groups(self):
        """[(product, [projects])]: the charter's Product groups the projects; the owner's order comes first."""
        out, seen = [], {}
        for proj in sorted(self.d['projects'], key=self.project_key):
            product = self.d['projects'][proj]['charter'].get('Product') or 'Other projects'
            if product not in seen:
                seen[product] = []
                out.append((product, seen[product]))
            seen[product].append(proj)
        return out

    # --- the one precedence order (the execution queue's; the other queues reuse it)
    def ordered(self, keep=None):
        """The steps `keep` accepts (default: ready and open), in one order across projects:
        1. the milestone that pays for the step - the earliest deadline first, no milestone last;
        2. inside it, the steps on its critical path;
        3. the step that unlocks most steps directly, then in cascade;
        4. the smaller estimate, the owner's order of the projects, the order of the tree.
        One code session per project: only the first step of each project is `free`."""
        if keep is None:
            def keep(it):
                return it.get('ready') and not it.get('done')
        rows = []
        for ref, it in self.steps.items():
            if not keep(it):
                continue
            mid = self.payer.get(ref)
            mk = self.milestones.get(mid) if mid else None
            chain = ((mk or {}).get('critical_path') or {}).get('chain') or []
            direct = sorted(r for r in self.dependents.get(ref, ()) if r in self.steps and not self.steps[r].get('done'))
            cascade = sorted(self.unlocks(ref))
            est = it.get('estimate') or [0, 0]
            key = (self.milestone_key(mid) if mid else NO_MILESTONE, ref not in chain, -len(direct), -len(cascade),
                   est[1], self.project_key(it['proj']), self.tree_order[ref])
            rows.append({'ref': ref, 'it': it, 'milestone': mid, 'milestone_name': (mk or {}).get('name', ''),
                         'deadline': (mk or {}).get('deadline'), 'critical': ref in chain, 'direct': direct,
                         'cascade': cascade, 'key': key, 'stamp': stamp(it)})
        rows.sort(key=lambda x: x['key'])
        first = {}
        for pos, x in enumerate(rows, 1):
            x['pos'] = pos
            proj = x['it']['proj']
            if proj not in first:
                first[proj] = pos
                x['free'], x['behind'] = True, None
            else:
                x['free'], x['behind'] = False, first[proj]
        return rows

    def milestone_text(self, x):
        if not x.get('milestone'):
            return 'no milestone'
        return '%s - %s (deadline %s)' % (x['milestone'], x.get('milestone_name') or '', x.get('deadline') or 'to decide')

    # --- what a copied prompt carries
    def command(self, *extra):
        """The command line a session runs: this tool, the same data and output folders, the same options."""
        parts = ['python', '-I', quote_arg(self.script), quote_arg(self.data_dir), '--out', quote_arg(self.out)]
        for opt in ('order', 'rules', 'tabs', 'events'):
            value = getattr(self.args, opt, None)
            if value:
                parts += ['--' + opt, quote_arg(os.path.abspath(value))]
        if getattr(self.args, 'owner', None) and self.args.owner != OWNER_WORDS:
            parts += ['--owner', quote_arg(self.args.owner)]
        if self.args.session_words != check_tree.SESSION_WORDS:
            parts += ['--session-words', quote_arg(self.args.session_words)]
        return ' '.join(parts + [quote_arg(e) for e in extra])

    def sibling(self, module):
        """The same loaded portfolio seen from another tool: the commands it copies run that tool."""
        other = copy.copy(self)
        other.script = os.path.abspath(module.__file__)
        return other

    def page_path(self, name):
        return os.path.join(self.panel_dir, name)

    def session_for(self, proj, item, kind):
        """The session a fact read off the trees belongs to: the one that holds the lock on that work, if any."""
        if item and kind.startswith('impediment'):
            rec = Locks(os.path.join(self.panel_dir, 'in-resolution')).get('%s:%s' % (proj, item))
            if rec and rec.get('session'):
                return rec['session']
        rec = Locks(os.path.join(self.panel_dir, 'in-execution')).get(proj) or {}
        if item and rec.get('ref') == '%s:%s' % (proj, step_of(item)):
            return rec.get('session')
        return None

    def say_session(self, session):
        """With --events, print the id a queue's --start minted: the session passes it as --session to the
        lines it records itself (a card read, a go, a gate, an answer)."""
        if self.events_path and session:
            print('Session: %s (--session, for what this session records in the event log)' % session)

    def event(self, kind, proj, item=None, session=None, data=None):
        """One line in the case's event log (--events), written by the tool that measured it. Counts and ids
        only; without --events nothing happens, and a log that cannot be written never fails the tool."""
        if not self.events_path:
            return False
        try:
            source = os.path.relpath(self.tree_file(proj), os.path.dirname(self.data_dir))
        except ValueError:
            source = None
        return event_log.try_emit(self.events_path, kind, session=session, project=proj, item=item,
                                  tool=os.path.splitext(os.path.basename(self.script))[0], data=data, source=source)

    def with_rules(self, lines):
        if self.rules:
            lines = list(lines) + ['', self.rules]
        return '\n'.join(lines)


def stamp(it):
    """The fingerprint of a step's STRUCTURE: it changes when the rung, the tasks (text, required proof,
    fulfilled or not) or the dependencies change after the page was generated. A finding recorded on the
    step is not part of it: the check lists new progress lines apart, and the session says what they change."""
    base = {'rung': it.get('rung'), 'ready': it.get('ready'),
            'tasks': [(t['id'], t['name'], t.get('required'), t.get('done')) for t in it.get('tasks', [])],
            'deps': sorted((d.get('ref'), d.get('met')) for d in it.get('dependencies') or [])}
    return hashlib.sha256(json.dumps(base, ensure_ascii=True, sort_keys=True).encode('utf-8')).hexdigest()[:10]


def stamp_of(values):
    return hashlib.sha256(json.dumps(values, ensure_ascii=True).encode('utf-8')).hexdigest()[:10]


def progress_since(pf, ref, since):
    """The progress lines recorded since the queue's date on a step and on the steps it depends on."""
    it = pf.steps[ref]
    targets = {ref}
    for dep in it.get('dependencies') or []:
        targets.update(pf.steps_below(dep['project'], dep['id']))
    out = []
    for pn, P in pf.d['projects'].items():
        for pr in P.get('progress', []):
            if '%s:%s' % (pn, step_of(pr.get('item') or '')) in targets and (pr.get('date') or '') >= since:
                out.append('%s / %s:%s / %s: %s' % (pr.get('date_text'), pn, pr.get('item'), pr.get('type'),
                                                    short(pr.get('what'), 180)))
    return out


# ---------------------------------------------------------------- session locks

class Locks:
    """One JSON file per key under one folder. `take` creates the file exclusively: the second session
    that asks for the same key is refused, whatever the timing."""

    def __init__(self, folder):
        self.folder = folder

    def file(self, key):
        return os.path.join(self.folder, key.replace(':', '__') + '.json')

    def all(self):
        out = {}
        if os.path.isdir(self.folder):
            for fn in sorted(os.listdir(self.folder)):
                if not fn.endswith('.json'):
                    continue
                try:
                    with open(os.path.join(self.folder, fn), encoding='utf-8') as f:
                        out[fn[:-5].replace('__', ':', 1)] = json.load(f)
                except (OSError, ValueError):
                    continue
        return out

    def get(self, key):
        try:
            with open(self.file(key), encoding='utf-8') as f:
                return json.load(f)
        except (OSError, ValueError):
            return None

    def take(self, key, record):
        os.makedirs(self.folder, exist_ok=True)
        try:
            with open(self.file(key), 'x', encoding='utf-8', newline='\n') as f:
                json.dump(record, f, ensure_ascii=True)
        except FileExistsError:
            return False
        return True

    def drop(self, key):
        try:
            os.remove(self.file(key))
        except OSError:
            return False
        return True


# ---------------------------------------------------------------- the page

CSS = """
:root{--bg:#f3f5f7;--fg:#182230;--muted:#5b6774;--line:#d3dae2;--card:#fff;--chip:#e6ebf0;--accent:#245c8a;
 --dec:#a86a08;--cod:#2b7a4b;--dep:#245c8a;--ok:#2b7a4b;--warn:#8a5606;--bad:#b42318;--ok-bg:#e3f3e9;--warn-bg:#fbefd9;--bad-bg:#fbe3e0;
 --sans:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;--mono:ui-monospace,Consolas,"Courier New",monospace}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){--bg:#0f151c;--fg:#e4e9ef;--muted:#9aa6b3;--line:#283340;--card:#161e27;
 --chip:#1f2a36;--accent:#7fb6e0;--dec:#e2b25a;--cod:#5fc48f;--dep:#7fb6e0;--ok:#5fc48f;--warn:#e2b25a;--bad:#f17b70;--ok-bg:#15301f;--warn-bg:#33270e;--bad-bg:#3a1a17;color-scheme:dark}}
:root[data-theme="dark"]{--bg:#0f151c;--fg:#e4e9ef;--muted:#9aa6b3;--line:#283340;--card:#161e27;--chip:#1f2a36;--accent:#7fb6e0;
 --dec:#e2b25a;--cod:#5fc48f;--dep:#7fb6e0;--ok:#5fc48f;--warn:#e2b25a;--bad:#f17b70;--ok-bg:#15301f;--warn-bg:#33270e;--bad-bg:#3a1a17;color-scheme:dark}
body{background:var(--bg);color:var(--fg);font-family:var(--sans);font-size:15px;line-height:1.45;margin:0;padding:20px 16px 48px}
main{max-width:1180px;margin:0 auto}
h1{font-size:1.6rem;margin:0 0 4px}h2{font-size:1.15rem;margin:32px 0 10px;padding-top:8px;border-top:1px solid var(--line)}
a{color:var(--accent)}
.sub{color:var(--muted);font-size:.88rem}.num{font-family:var(--mono);font-variant-numeric:tabular-nums}
.ref{font-family:var(--mono);font-size:.82em;background:var(--chip);padding:0 5px;border-radius:4px;overflow-wrap:anywhere}
.top{display:flex;flex-wrap:wrap;gap:4px 16px;align-items:baseline;justify-content:space-between}
details{background:var(--card);border:1px solid var(--line);border-radius:8px;margin:8px 0;padding:8px 12px}
details details{background:transparent}
summary{cursor:pointer;list-style-position:inside;padding:2px 0}
details.project>summary b{font-size:1.05rem}
.bars{display:grid;gap:6px;margin:10px 0}
.row{display:grid;grid-template-columns:110px minmax(80px,1fr) minmax(0,1.4fr);gap:10px;align-items:center;font-size:.86rem}
.lab{color:var(--muted)}.note{color:var(--muted);min-width:0}.note b{color:var(--fg)}
.bar{height:10px;background:var(--chip);border-radius:5px;overflow:hidden;display:flex}
.bar i{display:block;height:100%}.bar i.dec{background:var(--dec)}.bar i.cod{background:var(--cod)}.bar i.dep{background:var(--dep)}
.bar i.part{background:var(--cod);opacity:.35}.bar.empty{opacity:.4}
.chip{display:inline-block;padding:1px 8px;border-radius:10px;font-size:.76rem;font-weight:600;background:var(--chip);white-space:nowrap}
.chip.ok{background:var(--ok-bg);color:var(--ok)}.chip.warn{background:var(--warn-bg);color:var(--warn)}.chip.bad{background:var(--bad-bg);color:var(--bad)}
td .chip{white-space:normal}
.scroll{overflow-x:auto;border:1px solid var(--line);border-radius:6px;margin:8px 0;background:var(--card)}
table{border-collapse:collapse;width:100%;font-size:.84rem}
th,td{padding:6px 9px;text-align:left;vertical-align:top;border-bottom:1px solid var(--line)}
th{color:var(--muted);font-weight:600;font-size:.74rem;text-transform:uppercase;letter-spacing:.04em}
td.r,th.r{text-align:right;white-space:nowrap}
td.ref{white-space:nowrap;background:none;font-size:.78rem}
.legend{display:flex;flex-wrap:wrap;gap:14px;font-size:.84rem;color:var(--muted);margin:10px 0}
.legend i{display:inline-block;width:12px;height:12px;border-radius:3px;vertical-align:-2px;margin-right:5px}
button.copy{font:inherit;font-size:.84rem;font-weight:600;color:var(--warn);background:var(--warn-bg);border:1px solid var(--warn);border-radius:6px;padding:5px 12px;margin:2px 0 8px;cursor:pointer}
button.copy:hover{filter:brightness(.97)}button.copy.ok{color:var(--ok);background:var(--ok-bg);border-color:var(--ok)}
.pos{display:inline-block;min-width:2.1em;text-align:center;font-weight:700;background:var(--accent);color:var(--card);border-radius:6px;padding:0 6px}
.counts{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0 4px}
.counts span{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:6px 12px;font-size:.88rem}
.counts b{font-size:1.15rem;margin-right:6px}
table.queue td{vertical-align:middle}table.queue td.name{min-width:220px}table.queue td.act{white-space:nowrap}
table.queue button.copy{margin:0}
tr.copied td{background:var(--warn-bg)}
.mark{display:none;color:var(--warn);font-size:.8rem;font-weight:600}tr.copied .mark{display:block}
.none{color:var(--muted);font-style:italic;padding:6px 0}
details.more{margin-top:18px}details.more summary{font-weight:600}
.rule ol{margin:6px 0 0;padding-left:20px}
ol.decs{margin:0;padding-left:18px}ol.decs li{margin:2px 0}
footer{margin-top:36px;color:var(--muted);font-size:.8rem;border-top:1px solid var(--line);padding-top:10px}
@media (max-width:600px){.row{grid-template-columns:1fr;gap:2px}.row .bar{order:2}.row .note{order:3}}
"""

# The button copies the prompt; a page opened from disk may not have the clipboard permission, so it falls
# back to execCommand. A link to #id opens every <details> around that id.
JS_COPY = """
document.addEventListener('click', async function (ev) {
  var b = ev.target.closest('button.copy');
  if (!b) return;
  ev.preventDefault();
  var text = b.getAttribute('data-prompt'), label = b.textContent;
  try { await navigator.clipboard.writeText(text); }
  catch (err) {
    var t = document.createElement('textarea'); t.value = text; document.body.appendChild(t);
    t.select(); document.execCommand('copy'); t.remove();
  }
  b.classList.add('ok'); b.textContent = 'Copied: paste it into a new session';
  setTimeout(function () { b.classList.remove('ok'); b.textContent = label; }, 2500);
});
function openHash() {
  var id = decodeURIComponent(location.hash.slice(1)); if (!id) return;
  var el = document.getElementById(id); if (!el) return;
  for (var n = el; n; n = n.parentElement) { if (n.tagName === 'DETAILS') n.open = true; }
  el.scrollIntoView({block: 'start'});
}
window.addEventListener('hashchange', openHash); openHash();
"""

# A queue page: the row whose prompt was copied stays marked (in this browser) until the session takes the
# lock and the row leaves the list; the page reloads itself while it is visible, because sessions regenerate it.
JS_QUEUE = """
(function () {
  var KEY = '__KEY__';
  function read() { try { return JSON.parse(localStorage.getItem(KEY) || '{}'); } catch (e) { return {}; } }
  function save(o) { try { localStorage.setItem(KEY, JSON.stringify(o)); } catch (e) {} }
  function key(tr) { return tr.getAttribute('data-ref') + '|' + tr.getAttribute('data-stamp'); }
  function mark() {
    var c = read();
    document.querySelectorAll('tr[data-ref]').forEach(function (tr) {
      var a = tr.querySelector('.mark');
      if (c[key(tr)]) {
        tr.classList.add('copied');
        if (a) a.textContent = 'Prompt copied at ' + c[key(tr)] + ': waiting for the session to take the lock. Do not paste it again.';
      }
    });
  }
  document.addEventListener('click', function (ev) {
    var b = ev.target.closest('tr[data-ref] button.copy'); if (!b) return;
    var tr = b.closest('tr'), c = read(), d = new Date();
    c[key(tr)] = d.toISOString().slice(0, 10) + ' ' + d.toTimeString().slice(0, 5);
    save(c); mark();
  });
  var alive = {}; document.querySelectorAll('tr[data-ref]').forEach(function (tr) { alive[key(tr)] = 1; });
  var c = read(); Object.keys(c).forEach(function (k) { if (!alive[k]) delete c[k]; }); save(c);
  mark();
  setInterval(function () { if (document.visibilityState === 'visible') location.reload(); }, 20000);
})();
"""


def nav(current):
    return ' / '.join('<a href="%s">%s</a>' % (href, esc(label)) for href, label in PAGES if href != current)


def copy_button(prompt, label='Copy the prompt'):
    if not prompt:
        return ''
    return '<button type="button" class="copy" data-prompt="%s">%s</button>' % (esc(prompt), esc(label))


def page(title, current, body, footer, tool, today, css='', js='', queue_key=None):
    """One self-contained page: no external font, script or link."""
    script = JS_COPY + (JS_QUEUE.replace('__KEY__', queue_key) if queue_key else '') + js
    return '\n'.join([
        '<!doctype html>', '<html lang="en">', '<head>', '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        '<!-- generated by runtime/portfolio/%s on %s - do not edit -->' % (tool, esc(today)),
        '<title>%s</title>' % esc(title), '<style>%s%s</style>' % (CSS, css), '</head>', '<body>', '<main>',
        '<div class="top"><h1>%s</h1><p class="sub">%s</p></div>' % (esc(title), nav(current)),
        body,
        '<footer>%s Generated by runtime/portfolio/%s - nobody types a number here.</footer>' % (footer, tool),
        '<script>%s</script>' % script, '</main>', '</body>', '</html>']) + '\n'
