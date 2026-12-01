#!/usr/bin/env python3
"""dependency_queue.py - the dependency queue of portfolio governance (engine-kit runtime, T136).

What is holding steps and has to be resolved first, as a chain, each with its prompt. Sister
of the execution queue (exec_queue.py) and of the decision queue (decision_queue.py): the
same order, the same kind of lock, the same way of copying the prompt.

A DEPENDENCY here is an open impediment of a tree (a progress line `impediment` with no
`resolved`): the checker already folds each one over the steps that wait for it. The chain
comes from the impediment's own "Resolves": when it cites a step, a task or a stage that is
not delivered yet, the dependency goes through that item. Hence:

  FREE              nothing of a tree comes before it: in the queue, with the prompt of the
                    session that resolves it
  RESOLVED BY CODE  what resolves it is a step ready to code: the prompt is the execution
                    queue's
  WAITS ANOTHER     the step that resolves it is held by another dependency: only after it
  NO ADDRESS        its "Resolves" says another session resolves it and cites no item: the
                    prompt opens a session only to give it an address

Every row has ONE type in the "Next step" column, tested from the firmest evidence (the
tree) to the loosest (the text): waits another, code another step, no address, decision
first, waits a step, check and close, the owner's decision, the owner's action, a third
party, to classify.

TABS: each dependency falls in one tab by the rule of `<data-dir>/_dependency-tabs.md` (or
--tabs FILE): a pinned item, else the first tab one of whose words is in "What" or
"Resolves", else the tab of the dependency it waits for, else the tab without words. The
numbering follows the tabs, so the day-to-day tab comes first and what waits for a third
party or for a later decision stays in its own tab. Without the file there is one tab.

  python dependency_queue.py <data-dir> --out <governance-dir>              generate the page
  python dependency_queue.py <data-dir> --out <dir> --start <project>:<item> <stamp> <queue date>
  python dependency_queue.py <data-dir> --out <dir> --check <project>:<item> <stamp>
  python dependency_queue.py <data-dir> --out <dir> --release <project>:<item>

The lock is <out>/panel/in-resolution/<project>__<item>.json, created exclusively, one per
item with an impediment; it disappears at the next generation once the item has no open
impediment. Other options: --owner WORDS (who "the owner" is in a "Resolves"), --today,
--capacity, --notes, --order, --rules, --session-words (board.py). With --events FILE every
--start, --check and --release appends one line to the case's event log (impediment.taken,
impediment.checked, impediment.released - runtime/events); impediment.resolved itself is
read off the tree, like every fact of the work (tree_events.py).

Writes <out>/panel/dependency-queue.html. Exit codes: 0 done (OPEN, IN RESOLUTION,
RESOLVED on --check, RELEASED, generated); 1 the dependency changed, waits for another, or
is already resolved on --start; 2 usage; 3 the dependency already has a session.

Python 3.8+, standard library only; runs under `python -I`.
"""

import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import check_tree  # noqa: E402
import exec_queue  # noqa: E402
import queue_common as qc  # noqa: E402
from queue_common import esc  # noqa: E402

PAGE = 'dependency-queue.html'
LOCKS = 'in-resolution'
ONE_TAB = [{'id': 'all', 'name': 'All', 'words': [], 'when': ''}]
RE_DECISION = re.compile(r'\bdecid|\bdecis', re.I)

# key -> (label, chip class, what it means); the order is the order in which `kind_of` tests
KINDS = [
    ('waits', ('Waits another', 'warn', 'it only moves after the dependency shown')),
    ('code', ('Code another step', 'ok', 'what resolves it is a ready step: the prompt is the execution queue\'s')),
    ('no-address', ('No address', 'bad', 'it says another session resolves it and cites no step: name the step, or create it')),
    ('decide', ('Decision first', 'warn', 'the step that resolves it is still to decide: go to the decision queue')),
    ('step', ('Waits a step', '', 'the step that resolves it is not ready to code yet')),
    ('close', ('Check and close', 'ok', 'the cited item is already delivered: check it and record the resolved line')),
    ('decision', ('Your decision', 'warn', 'the session of the prompt shows the case and asks you')),
    ('action', ('Your action', 'warn', 'the session of the prompt says what you have to do, with the command ready')),
    ('third', ('Third party', '', 'only check at the source whether it has delivered')),
    ('read', ('To classify', '', 'the session of the prompt reads it and says whose each part is')),
]
KIND = dict(KINDS)


def locks_of(pf):
    return qc.Locks(os.path.join(pf.panel_dir, LOCKS))


# ---------------------------------------------------------------- tabs

def read_tabs(path):
    """(tabs in the file's order, {'<project>:<item>': tab id}); one tab when there is no file."""
    tabs, pinned, table = [], {}, None
    try:
        with open(path, encoding='utf-8') as f:
            lines = f.read().splitlines()
    except (OSError, TypeError):
        return ONE_TAB, {}
    for ln in lines:
        if not ln.startswith('|'):
            table = None
            continue
        c = [x.strip() for x in ln.strip().strip('|').split('|')]
        if c[0] in ('Tab', 'Item'):
            table = c[0]
        elif set(c[0]) <= set('-: ') or len(c) < 2:
            continue
        elif table == 'Tab' and len(c) >= 4:
            words = [w.strip() for w in c[2].split(';') if w.strip() and w.strip() != '-']
            tabs.append({'id': c[0], 'name': c[1], 'words': words, 'when': c[3]})
        elif table == 'Item':
            pinned[c[0].strip('`')] = c[1]
    return (tabs or ONE_TAB), pinned


def assign_tabs(deps, tabs, pinned, source):
    """Write on each dependency `tab` (the id) and `tab_why` (why it fell there; empty in the default tab)."""
    ids = {t['id'] for t in tabs}
    default = next((t['id'] for t in tabs if not t['words']), tabs[0]['id'])
    for d in deps.values():
        target = '%s:%s' % (d['proj'], d['item'])
        text = '%s %s' % (d['what'], d['resolves'])
        d['tab'], d['tab_why'] = default, ''
        if pinned.get(target) in ids:
            d['tab'], d['tab_why'] = pinned[target], 'pinned in %s' % source
            continue
        for t in tabs:
            word = next((w for w in t['words'] if re.search(r'(?<!\w)' + re.escape(w) + r'(?!\w)', text, re.I)), None)
            if word:
                d['tab'], d['tab_why'] = t['id'], 'the word "%s"' % word
                break
    for d in sorted(deps.values(), key=lambda d: d['level']):   # whoever waits for a dependency set apart goes with it
        if d['tab'] == default and not d['tab_why']:
            a = next((deps[k] for k in d['before'] if deps[k]['tab'] != default), None)
            if a:
                d['tab'], d['tab_why'] = a['tab'], 'waits for %s:%s' % (a['proj'], a['item'])
    return default


# ---------------------------------------------------------------- the chain

def open_deps(pf, it):
    out = []
    for dep in it.get('dependencies') or []:
        if not dep.get('met'):
            for r in pf.open_steps_of(dep['project'], dep['id']) or []:
                if r not in out:
                    out.append(r)
    return out


def kind_of(pf, d, in_third_party_tab):
    """The type of a dependency: the first test that holds, from the firmest (the tree) to the loosest (the text)."""
    if d['before']:
        return 'waits'
    if d['code']:
        return 'code'
    if d['no_address']:
        return 'no-address'
    if d['stuck']:
        return 'decide' if any(pf.steps[r].get('to_decide') for r in d['stuck']) else 'step'
    if d['cited'] and len(d['delivered']) == len(d['cited']):
        return 'close'
    if pf.owner_resolves(d['resolves']):
        return 'decision' if RE_DECISION.search(d['resolves']) else 'action'
    return 'third' if in_third_party_tab else 'read'


def build(pf):
    """The ordered list of dependencies (open impediments), with the chain between them."""
    deps = {}
    for ref, it in pf.steps.items():
        if it.get('done'):
            continue
        causes = it.get('impeded_by') or []
        for c in causes:
            where = c['where']
            proj = where.split(':')[0]
            key = (proj, c['item'], c['what'])
            d = deps.setdefault(key, {'key': key, 'proj': proj, 'item': c['item'], 'what': c['what'],
                                      'resolves': c.get('resolves') or '-', 'since': c.get('since') or '',
                                      'no_address': bool(c.get('no_address')), 'where': [], 'holds': [], 'alone': []})
            if where not in d['where']:
                d['where'].append(where)
            if ref not in d['where'] and ref not in d['holds']:
                d['holds'].append(ref)
                if len(causes) == 1:
                    d['alone'].append(ref)

    def keys_of(it):
        return {(c['where'].split(':')[0], c['item'], c['what']) for c in it.get('impeded_by') or []}

    def ready_above(ref, seen):
        """The steps ready to code that `ref` depends on, going up through its open dependencies."""
        if ref in seen:
            return []
        seen.add(ref)
        it = pf.steps[ref]
        if it.get('ready'):
            return [ref]
        out = []
        for r in open_deps(pf, it):
            out += [x for x in ready_above(r, seen) if x not in out]
        return out

    for d in deps.values():
        d['cited'], d['delivered'], d['before'], d['code'], d['stuck'] = [], [], [], [], []
        for m in check_tree.RE_REF_IN_TEXT.finditer(d['resolves']):
            proj, iid = m.group(1) or d['proj'], m.group(2)
            open_ = pf.open_steps_of(proj, iid)
            if open_ is None:
                continue
            target = '%s:%s' % (proj, iid)
            open_ = [r for r in open_ if r not in d['where']]
            if target in d['cited'] or '%s:%s' % (proj, qc.step_of(iid)) in d['where']:
                continue
            d['cited'].append(target)
            if not open_:
                d['delivered'].append(target)
            for r in open_:
                others = [k for k in keys_of(pf.steps[r]) if k != d['key'] and k in deps]
                if others:
                    d['before'] += [k for k in others if k not in d['before']]
                else:
                    above = ready_above(r, set())
                    d['code'] += [x for x in above if x not in d['code']]
                    if not above and r not in d['stuck']:     # cited, open, nothing ready above it: a decision or a wait
                        d['stuck'].append(r)

    level = {}

    def level_of(k, path=()):
        if k in level:
            return level[k]
        if k in path:                                         # a cycle: it does not propagate
            return 1
        n = 1 + max([level_of(a, path + (k,)) for a in deps[k]['before']] or [0])
        level[k] = n
        return n

    places = {w for d in deps.values() for w in d['where']}
    order = dict((x['ref'], x) for x in pf.ordered(keep=lambda it: it['ref'] in places))
    rows = []
    for k, d in deps.items():
        xs = sorted((order[w] for w in d['where'] if w in order), key=lambda x: x['key'])
        x = xs[0] if xs else None
        d['level'] = level_of(k)
        d['ord'] = (d['level'], x['key'] if x else (qc.NO_MILESTONE,), d['proj'], d['item'])
        d['milestone'], d['milestone_name'], d['deadline'] = ((x['milestone'], x['milestone_name'], x['deadline'])
                                                             if x else (None, '', None))
        d['critical'] = any(y['critical'] for y in xs)
        d['name'] = (pf.steps[d['where'][0]]['name'] if len(d['where']) == 1
                     else '%d steps of %s' % (len(d['where']), d['item']))
        rows.append(d)
    tabs, pinned = read_tabs(pf.tabs_path)
    default = assign_tabs(deps, tabs, pinned, os.path.basename(pf.tabs_path))
    for d in rows:
        d['kind'] = kind_of(pf, d, d['tab'] != default)
    tab_order = dict((t['id'], i) for i, t in enumerate(tabs))
    rows.sort(key=lambda d: (tab_order[d['tab']],) + d['ord'])
    pos = {}
    for i, d in enumerate(rows, 1):
        d['pos'] = pos[d['key']] = i
    for d in rows:
        d['before_pos'] = sorted(pos[k] for k in d['before'])
        d['opens'] = sorted(o['pos'] for o in rows if d['key'] in o['before'])
        d['stamp'] = qc.stamp_of([d['proj'], d['item'], d['what'], d['resolves'],
                                  sorted(list(k) for k in d['before']), sorted(d['code'])])
    return rows, tabs


def dependency_prompt(pf, d, rows):
    by_pos = dict((x['pos'], x) for x in rows)
    target = '%s:%s' % (d['proj'], d['item'])
    label, _, meaning = KIND[d['kind']]
    holds = 'Holds %d step(s) besides its own' % len(d['holds'])
    if d['holds']:
        holds += ': %s%s' % (', '.join(d['holds'][:8]), ' ...' if len(d['holds']) > 8 else '')
    if d['alone']:
        holds += ' / %d of them wait only for this one' % len(d['alone'])
    lines = [
        'Session to resolve the dependency %s - %s' % (target, d['name']),
        'Position %d in the dependency queue of %s (%s).' % (d['pos'], pf.today, pf.page_path(PAGE)),
        'Stamp: %s' % d['stamp'],
        'Project repository (from the charter): %s' % pf.repository(d['proj']),
        'Project tree: %s' % pf.tree_file(d['proj']),
        'Milestone: %s%s' % (pf.milestone_text(d), ' / on the critical path' if d['critical'] else ''),
        '',
        'What holds it (impediment recorded on %s on item %s):' % (d['since'] or '?', d['item']),
        d['what'],
        '',
        'Who resolves it, by the tree: %s' % d['resolves'],
        'Next step, by the queue: %s (%s).' % (label, meaning),
        holds,
    ]
    if d['delivered']:
        lines.append('Already delivered in the tree, of what "Resolves" cites: %s. Check whether the impediment still holds.'
                     % ', '.join(d['delivered']))
    if d['opens']:
        lines.append('It opens the way for other dependencies of the queue: '
                     + ', '.join('#%d %s:%s' % (n, by_pos[n]['proj'], by_pos[n]['item']) for n in d['opens']))
    if d['kind'] == 'no-address':
        lines += [
            '',
            'THIS DEPENDENCY HAS NO ADDRESS: the tree says another session resolves it and does not say which step.',
            'The job of this session is to give it the address, not to resolve it: find in the other project\'s tree the',
            'step or the task that resolves it and write it in the impediment\'s "Resolves", as <project>:<ITEM>. If no',
            'such step exists there, propose to me the change request that creates it, and wait for my word.',
        ]
    lines += [
        '',
        'FIRST, before reading any other file: mark the dependency as IN RESOLUTION in the queue, so that I do not',
        'open two sessions on the same dependency. Run',
        '   ' + pf.command('--start', target, d['stamp'], pf.today),
        'It checks that the dependency is still open and free, writes the lock and regenerates the queue page.',
        'If it answers ALREADY IN RESOLUTION, RESOLVED, CHANGED or WAITS ANOTHER, stop and show me the answer.',
        '',
        'Then:',
        '1. Read the whole impediment in the tree and the sources it cites. Do not presume: where the source does not',
        '   say, write "not found".',
        '2. Tell me in plain words what is missing to resolve it and whose each part is: mine (an action, a decision or',
        '   the release word), this session\'s, or a third party\'s. Ask me for one thing per message, with the command',
        '   ready when it is for me to run.',
        '3. What belongs to another project is not done here (one code session per project): say which project and',
        '   what to ask of it, and stop at that part. But leave the address written: the impediment\'s "Resolves" cites',
        '   the item of the other project\'s tree (<project>:<ITEM>); if the item does not exist, propose the change',
        '   request that creates it. Without the item the queue shows the dependency as free and nobody codes what is',
        '   missing.',
        '4. If it waits for a third party, only check at the source whether it has delivered, and tell me what you found.',
        '',
        'When it is resolved: record the `resolved` progress line on the same item of the tree, with the proof, and run',
        '   ' + pf.command('--check', target, d['stamp']),
        'It shows what it unlocked. Tell me in one line.',
        '',
        'At the end, resolved or not: close the front and release the lock:',
        '   ' + pf.command('--release', target),
        'Commit only with my release word, and only the files of this session.',
    ]
    return pf.with_rules(lines)


# ---------------------------------------------------------------- the page

CSS_TABS = """
.tabs{display:flex;flex-wrap:wrap;gap:6px;margin:16px 0 0;border-bottom:1px solid var(--line)}
.tabs button{font:inherit;color:var(--muted);background:none;border:1px solid transparent;border-bottom:none;border-radius:8px 8px 0 0;padding:7px 14px;margin-bottom:-1px;cursor:pointer}
.tabs button.on{color:var(--fg);font-weight:700;background:var(--card);border-color:var(--line)}
.tabs button b{margin-left:6px;color:var(--accent)}
section.tab>p.when{margin:12px 0 0}
table.queue td{vertical-align:top}table.queue td.name{min-width:300px}table.queue td.next{min-width:150px}
"""

JS_TABS = """
(function () {
  var KEY = 'dependency-tab';
  function open(id) {
    document.querySelectorAll('.tabs button').forEach(function (b) { b.classList.toggle('on', b.getAttribute('data-tab') === id); });
    document.querySelectorAll('section.tab').forEach(function (s) { s.hidden = s.id !== 'tab-' + id; });
    try { localStorage.setItem(KEY, id); } catch (e) {}
  }
  document.addEventListener('click', function (ev) {
    var b = ev.target.closest('.tabs button');
    if (b) { open(b.getAttribute('data-tab')); return; }
    var a = ev.target.closest('a[href^="#d"]');   // "after #N": N may be in another tab
    var t = a && document.getElementById(a.getAttribute('href').slice(1));
    var s = t && t.closest('section.tab');
    if (s) open(s.id.slice(4));
  });
  var first = null; try { first = localStorage.getItem(KEY); } catch (e) {}
  var b0 = document.querySelector('.tabs button');
  if (b0) open(first && document.getElementById('tab-' + first) ? first : b0.getAttribute('data-tab'));
})();
"""

GROUPS = (
    ('free', 'Resolve first',
     '<p class="sub">Nothing of a tree comes before them. Copy the prompt and paste it into a new session: it checks that '
     'the dependency is still open, marks it <b>in resolution</b>, says what is missing and whose it is, and records the '
     '<b>resolved</b> line. "opens N" = dependencies of the queue that only move after this one.</p>'),
    ('resolving', 'In resolution', ''),
    ('coding', 'Resolved by coding a step',
     '<p class="sub">What resolves each one is a step that is already ready to code. The prompt is the execution queue\'s '
     '(one per project, with its lock).</p>'),
    ('waiting', 'Wait another dependency first',
     '<p class="sub">The step that resolves each one is held by another dependency of the queue. Resolve first the one '
     'under "after".</p>'),
    ('no-address', 'No address',
     '<p class="sub">The tree says another session resolves it and does not say which step. While it stays so, the queue '
     'cannot tell what comes first, and the work of the other project may not even have a step. The prompt opens a '
     'session only to give the address: cite the item that resolves it, or propose the missing step.</p>'))


def generate(pf):
    rows, tabs = build(pf)
    ready = dict((x['ref'], x) for x in pf.ordered())
    coding = exec_queue.locks_of(pf).all()
    locks = locks_of(pf)
    open_targets = {'%s:%s' % (d['proj'], d['item']) for d in rows}
    taken = locks.all()
    for target in list(taken):      # an item with no open impediment: resolved, or its session closed without --release
        if target not in open_targets:
            locks.drop(target)
            rec = taken.pop(target)
            pf.event('impediment.released', target.split(':', 1)[0], target.split(':', 1)[-1], rec.get('session'),
                     {'resolved': True, 'pruned': True, 'minutes': qc.minutes_since(rec.get('since'))})
    tab_name = dict((t['id'], t['name']) for t in tabs)
    tab_of = dict((d['pos'], d['tab']) for d in rows)
    groups = dict((t['id'], dict((g[0], []) for g in GROUPS)) for t in tabs)

    def refs(ns, tab):
        return ', '.join('<a href="#d%d">#%d</a>%s' % (n, n, '' if tab_of[n] == tab else ' (%s)' % esc(tab_name[tab_of[n]]))
                         for n in ns)

    def next_cell(d):
        label, chip, meaning = KIND[d['kind']]
        if d['kind'] == 'waits':
            detail = 'after %s' % refs(d['before_pos'], d['tab'])
        elif d['kind'] == 'code':
            xs = sorted((ready[r] for r in d['code'] if r in ready), key=lambda x: x['pos'])
            detail = ('<br>'.join('<span class="ref">%s</span> / <a href="%s">execution queue</a> #%d'
                                  % (esc(x['ref']), exec_queue.PAGE, x['pos']) for x in xs[:3])
                      or ', '.join('<span class="ref">%s</span>' % esc(r) for r in d['code'][:3]))
        elif d['kind'] in ('decide', 'step'):
            detail = ', '.join('<span class="ref">%s</span>' % esc(r) for r in d['stuck'][:3])
            detail += (' / <a href="decision-queue.html">decision queue</a>' if d['kind'] == 'decide' else ' is not ready yet')
        elif d['kind'] == 'close':
            detail = 'already delivered: ' + ', '.join('<span class="ref">%s</span>' % esc(r) for r in d['delivered'][:3])
        else:
            detail = esc(meaning)
        return '<td class="next"><span class="chip %s">%s</span><div class="sub">%s</div></td>' % (chip, esc(label), detail)

    def cells(d):
        marks = []
        if d['critical']:
            marks.append('<span class="chip bad">critical</span>')
        if d['opens']:
            marks.append('<span class="chip warn">opens %d</span>' % len(d['opens']))
        if d['delivered']:
            marks.append('<span class="chip ok">cited item delivered</span>')
        chain = '<div class="sub">opens the way for %s</div>' % refs(d['opens'], d['tab']) if d['opens'] else ''
        if d['tab_why']:
            chain += '<div class="sub">in this tab by: %s</div>' % esc(d['tab_why'])
        where = ('%s / %s' % (esc(d['milestone']), esc(d['deadline'] or 'to decide')) if d['milestone'] else 'no milestone')
        return ('%s<td><b>%s</b><div class="ref">%s</div><span class="mark"></span></td>'
                '<td class="name"><b>%s</b><div title="%s">%s</div>%s</td><td>%s</td>'
                '<td class="num">%d<div class="sub">%s</div></td><td>%s</td>'
                % (next_cell(d), esc(d['proj']), esc(d['item']), esc(qc.short(d['name'], 90)), esc(d['what']),
                   esc(qc.short(d['what'], 230)), chain, esc(qc.short(d['resolves'], 120)), len(d['holds']), where,
                   ' '.join(marks)))

    for d in rows:
        g = groups[d['tab']]
        pos = '<td id="d%d"><span class="pos num">%d</span></td>' % (d['pos'], d['pos'])
        target = '%s:%s' % (d['proj'], d['item'])
        rec = taken.get(target)
        if rec:
            g['resolving'].append('<tr>%s<td><span class="chip warn">in resolution</span><div class="sub">since %s</div></td>'
                                  '%s</tr>' % (pos, esc(rec.get('since', '?')), cells(d)))
            continue
        if d['before']:
            g['waiting'].append('<tr>%s<td class="sub">after %s</td>%s</tr>' % (pos, refs(d['before_pos'], d['tab']), cells(d)))
            continue
        if d['code']:
            xs = sorted((ready[r] for r in d['code'] if r in ready), key=lambda x: x['pos'])
            free = next((x for x in xs if x['free'] and x['it']['proj'] not in coding), None)
            if free:
                act = ('%s<div class="sub">code %s<br>execution queue #%d</div>'
                       % (qc.copy_button(exec_queue.kickstart_prompt(pf.sibling(exec_queue), free)), esc(free['ref']), free['pos']))
                attrs = ' data-ref="%s" data-stamp="%s"' % (esc(free['ref']), free['stamp'])
            else:
                why = []
                for x in xs[:3]:
                    proj = x['it']['proj']
                    why.append('%s: %s' % (esc(x['ref']), 'the project is in execution (%s)'
                                           % esc(str(coding[proj].get('ref', '?')).split(':', 1)[-1]) if proj in coding
                                           else 'behind #%s in the execution queue' % x['behind']))
                act, attrs = '<div class="sub">waits its turn: %s</div>' % '<br>'.join(why), ''
            g['coding'].append('<tr%s>%s<td class="act">%s</td>%s</tr>' % (attrs, pos, act, cells(d)))
            continue
        note = '<div class="sub">a code session is open on the project</div>' if d['proj'] in coding else ''
        g['no-address' if d['kind'] == 'no-address' else 'free'].append(
            '<tr data-ref="%s" data-stamp="%s">%s<td class="act">%s%s</td>%s</tr>'
            % (esc(target), d['stamp'], pos, qc.copy_button(dependency_prompt(pf, d, rows)), note, cells(d)))

    head = ('<thead><tr><th>#</th><th></th><th>Next step</th><th>Where</th><th>What holds it</th><th>Who resolves</th>'
            '<th>Steps it holds</th><th>Signs</th></tr></thead>')

    def table(trs):
        return ('<div class="scroll"><table class="queue">%s<tbody>%s</tbody></table></div>' % (head, ''.join(trs))
                if trs else '<p class="none">No free dependency in this tab.</p>')

    buttons, sections, summary = [], [], []
    for t in tabs:
        g = groups[t['id']]
        total = sum(len(v) for v in g.values())
        held = len({r for d in rows if d['tab'] == t['id'] for r in d['holds'] + d['where']})
        buttons.append('<button type="button" data-tab="%s">%s<b class="num">%d</b></button>' % (esc(t['id']), esc(t['name']), total))
        summary.append('%s %d' % (t['name'], total))
        inner = ''.join('<h2>%s</h2>%s%s' % (title, text, table(g[key])) for key, title, text in GROUPS if g[key] or key == 'free')
        sections.append(
            '<section class="tab" id="tab-%s"><p class="sub when">%s</p><div class="counts">'
            '<span><b class="num">%d</b>free to resolve</span><span><b class="num">%d</b>in resolution</span>'
            '<span><b class="num">%d</b>resolved by code</span><span><b class="num">%d</b>wait another</span>'
            '<span><b class="num">%d</b>no address</span><span><b class="num">%d</b>steps held by them</span></div>%s</section>'
            % (esc(t['id']), esc(t['when']), len(g['free']), len(g['resolving']), len(g['coding']), len(g['waiting']),
               len(g['no-address']), held, inner))
    held_all = len({r for d in rows for r in d['holds'] + d['where']})
    body = '\n'.join([
        '<p class="sub">Trees of <span class="num">%s</span> / page generated at <span class="num">%s</span>, it reloads '
        'itself every 20 s</p>' % (esc(pf.today), qc.now_text()),
        '<div class="tabs">%s</div>' % ''.join(buttons), ''.join(sections),
        '<details class="more rule"><summary>How the list is made</summary><ol>'
        '<li>each row is an open impediment of a tree (a progress line <span class="ref">impediment</span> with no '
        '<span class="ref">resolved</span>); "steps it holds" are the ones the checker marks as impeded by it;</li>'
        '<li>the chain comes from the impediment\'s "Resolves": if it cites a step, a task or a stage not delivered yet and '
        'that step is held by another impediment, this one waits for that one; if the step is ready, it is resolved by '
        'coding;</li>'
        '<li>the "Next step" column gives one type to each row, tested in this order: %s;</li>'
        '<li>the order is: whoever waits for nobody first, then the execution queue\'s (the earliest milestone, the '
        'critical path, what unlocks most, the estimate, the order of the projects and of the tree);</li>'
        '<li>the tab of each row comes from <span class="ref">%s</span>: a pinned item, then a word of the tab in "what '
        'holds it" or in "who resolves", then the tab of the dependency it waits for; the rest stays in the tab without '
        'words. The numbering follows the tabs.</li></ol>'
        '<p class="sub">The lock is one file per item in <span class="ref">panel/%s/</span>: <span class="ref">--start</span> '
        'refuses a dependency that already has a session; <span class="ref">--release</span> (or the '
        '<span class="ref">resolved</span> line in the tree) removes it.</p></details>'
        % (esc('; '.join('%s (%s)' % (v[0], v[2]) for _, v in KINDS)), esc(os.path.basename(pf.tabs_path)), LOCKS)])
    footer = 'Sources: the data folder through runtime/portfolio/check_tree.py, and the locks in panel/%s/.' % LOCKS
    path = pf.page_path(PAGE)
    qc.write(path, qc.page('Dependency queue', PAGE, body, footer, 'dependency_queue.py', pf.today, css=CSS_TABS,
                           js=JS_TABS, queue_key='dependency-copied'))
    print('dependency queue: %s (%s; %d step(s) held)' % (path, ', '.join(summary) or 'no dependency', held_all))
    return rows


def check(pf, target, expected, must_be_open=False):
    """Before starting and after the `resolved` line: is the dependency still open? What did it hold, and how is it now?"""
    rows, _ = build(pf)
    proj, item = target.split(':', 1)
    mine = [d for d in rows if d['proj'] == proj and d['item'] == item]
    d = next((x for x in mine if x['stamp'] == expected), None)
    rec = locks_of(pf).get(target) or {}
    record = not must_be_open
    chain = set()
    if not mine:
        base = {r for r, it in pf.steps.items()
                if it['proj'] == proj and (it['id'] == qc.step_of(item) or it['id'].startswith(item + '.'))}
        chain = set(base)
        for r in base:
            chain |= pf.unlocks(r)
        if record:                      # before the generation, which drops the lock of a resolved item
            pf.event('impediment.checked', proj, item, rec.get('session'),
                     {'answer': 'RESOLVED', 'days_open': qc.days_between(rec.get('opened'), pf.today),
                      'minutes': qc.minutes_since(rec.get('since')),
                      'ready_now': sum(1 for r in chain if pf.steps[r].get('ready') and not pf.steps[r].get('done'))})
    generate(pf)
    if not mine:
        print('RESOLVED: %s has no open impediment in the tree any more.' % target)
        for r in sorted(chain)[:40]:
            it = pf.steps[r]
            if it.get('done'):
                continue
            if it.get('ready'):
                state = 'ready to code'
            elif it.get('impeded'):
                state = 'still impeded by ' + ', '.join(sorted({c['where'] for c in it['impeded_by']}))
            elif it.get('to_decide'):
                state = 'waits for a decision'
            else:
                state = 'waits for a step above'
            print('  - %s / %s' % (r, state))
        if must_be_open:
            print('There is nothing to resolve: stop and show this to the owner.')
        return 1 if must_be_open else 0
    if d is None:
        print('CHANGED: the stamp was %s. The open impediments on %s today:' % (expected, target))
        for x in mine:
            print('  - #%d stamp %s / resolves: %s / %s' % (x['pos'], x['stamp'], x['resolves'], qc.short(x['what'], 160)))
        print('Stop and show this to the owner before going on.')
        if record:
            pf.event('impediment.checked', proj, item, rec.get('session'), {'answer': 'CHANGED'})
        return 1
    if d['before']:
        by_key = dict((x['key'], x) for x in rows)
        print('WAITS ANOTHER: %s is only resolved after: %s. Stop and show this to the owner.'
              % (target, ', '.join('#%d %s:%s' % (by_key[k]['pos'], k[0], k[1]) for k in d['before'])))
        if record:
            pf.event('impediment.checked', proj, item, rec.get('session'), {'answer': 'WAITS ANOTHER'})
        return 1
    print('OPEN: %s is still open and free, position %d, stamp %s, holding %d step(s).'
          % (target, d['pos'], d['stamp'], len(d['holds'])))
    if record:
        pf.event('impediment.checked', proj, item, rec.get('session'), {'answer': 'OPEN', 'holds': len(d['holds'])})
    return 0


def start(pf, target, expected, since):
    """Check and, when the dependency is still open and free, take the lock (one session per dependency)."""
    locks = locks_of(pf)
    rec = locks.get(target)
    if rec is not None:
        print('ALREADY IN RESOLUTION: the dependency %s has a session open since %s. Do not start: show this to the '
              'owner.' % (target, rec.get('since')))
        return 3
    code = check(pf, target, expected, must_be_open=True)
    if code:
        return code
    proj, item = target.split(':', 1)
    d = next((x for x in build(pf)[0] if x['proj'] == proj and x['item'] == item and x['stamp'] == expected), None) or {}
    rec = {'dependency': target, 'stamp': expected, 'queue': since, 'since': qc.now_text(),
           'session': qc.session_id(target, 'dependency'), 'opened': d.get('since') or None}
    if not locks.take(target, rec):
        print('ALREADY IN RESOLUTION: another session marked the dependency %s just now. Do not start: show this to '
              'the owner.' % target)
        return 3
    print('IN RESOLUTION: %s marked since %s.' % (target, rec['since']))
    pf.say_session(rec['session'])
    pf.event('impediment.taken', proj, item, rec['session'],
             {'stamp': expected, 'queue': since, 'position': d.get('pos'), 'kind': d.get('kind'), 'tab': d.get('tab'),
              'days_open': qc.days_between(d.get('since'), pf.today), 'holds': len(d.get('holds') or []),
              'critical': d.get('critical')})
    generate(pf)
    return 0


def release(pf, target):
    rec = locks_of(pf).get(target) or {}
    if locks_of(pf).drop(target):
        print('RELEASED: %s is no longer in resolution.' % target)
        proj, item = target.split(':', 1)
        still = any(d['proj'] == proj and d['item'] == item for d in build(pf)[0])
        pf.event('impediment.released', proj, item, rec.get('session'),
                 {'resolved': not still, 'minutes': qc.minutes_since(rec.get('since'))})
    else:
        print('nothing to release: the dependency %s was not in resolution.' % target)
    generate(pf)
    return 0


def main(argv=None):
    qc.reconfigure_stdout()
    ap = qc.base_parser('Generate the dependency queue of a portfolio, or start, check and release a dependency.')
    ap.add_argument('--start', nargs=3, metavar=('ITEM', 'STAMP', 'DATE'), help='<project>:<item> <stamp> <queue date>')
    ap.add_argument('--check', nargs=2, metavar=('ITEM', 'STAMP'), help='<project>:<item> <stamp>')
    ap.add_argument('--release', nargs=1, metavar='ITEM', help='<project>:<item>')
    args, today = qc.read_args(ap, argv)
    if args is None:
        return today
    if sum(1 for a in (args.start, args.check, args.release) if a) > 1:
        print('give one of --start, --check and --release')
        return 2
    for value in (args.start, args.check, args.release):
        if value and ':' not in value[0]:
            print('the item is written <project>:<item>, got "%s"' % value[0])
            return 2
    pf = qc.Portfolio(args, today, __file__)
    if args.start:
        return start(pf, *args.start)
    if args.check:
        return check(pf, *args.check)
    if args.release:
        return release(pf, args.release[0])
    generate(pf)
    return 1 if pf.d['errors'] else 0


if __name__ == '__main__':
    sys.exit(main())
