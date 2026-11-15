#!/usr/bin/env python3
"""decision_view.py - the decision view per project of portfolio governance (engine-kit runtime, T123).

What the owner wants to know of each project: the steps with a decision TO TAKE (to answer)
and the steps with the decision TAKEN and waiting for code (to code). What is done - test and
commit confirmed - is hidden: the checker already counts it as done. Nobody types a number;
everything comes from the checker's measure (check_tree.py --json, or the same dict in-process).

How each OPEN step is classified (first that holds):
  1. decide - a decision is pending: the step is to decide, sits on rung 1, or has a
              `decision recorded` task without proof.
  2. code   - the decision is taken and a code proof is missing (commit, build, unit test,
              suite or gate).
  3. test   - every code proof is recorded but the step is not done: the test is still to be
              confirmed.
  4. proof  - no code at all: only a walk-through, an external acceptance, a customer check, a
              document or a publication is missing.

Used by panel.py, which writes <out>/panel/decisions/<project>.md and INDEX.md; it has no CLI
of its own. Python 3.8+, standard library only; runs under `python -I`.
"""

import os

from check_tree import cells, is_separator

CODE_PROOFS = {'commit', 'build', 'unit test', 'suite', 'gate'}
GROUPS = ('decide', 'code', 'test', 'proof')
GENERATED = '**Generated**: %s by runtime/portfolio/panel.py - do not edit'


def classify(step):
    missing = [t['required'] for t in step['tasks'] if not t['done']]
    proved = [t['required'] for t in step['tasks'] if t['done']]
    if step.get('to_decide') or step.get('rung') == 1 or 'decision recorded' in missing:
        return 'decide'
    if any(x in CODE_PROOFS for x in missing):
        return 'code'
    if any(x in CODE_PROOFS for x in proved):
        return 'test'
    return 'proof'


def days_text(est):
    if not est:
        return 'no estimate'
    lo, hi = est[0], est[1]
    if lo == hi:
        return '%g day%s' % (lo, '' if lo == 1 else 's')
    return '%g-%g days' % (lo, hi)


def state_for_code(step):
    if step.get('ready'):
        return 'ready to start'
    if step.get('impeded') and step.get('impeded_by'):
        i = step['impeded_by'][0]
        return 'impeded: %s - resolves: %s' % (i.get('what', ''), i.get('resolves', ''))
    waits = [d['ref'] for d in step.get('dependencies', []) if not d.get('met')]
    if waits:
        return 'waits for ' + ', '.join('`%s`' % r for r in waits)
    if step.get('stopped'):
        return 'stopped'
    return 'open'


def missing_proofs(step, ids=None):
    """The proof types still at "-" (all but `published`), or only those of the task ids given."""
    kinds = {t['required'] for t in step['tasks']
             if not t['done'] and t['required'] != 'published' and (ids is None or t['id'] in ids)}
    return ', '.join(sorted(kinds)) or '-'


def question_line(q, name, texts):
    owner = q.get('project', name)
    where = '' if owner == name else ' (of project %s)' % owner
    t = texts.get((owner, q['id']))
    if not t:
        return '**%s**%s' % (q['id'], where)
    deadline = ' - deadline %s' % t['deadline'] if t.get('deadline') and t['deadline'] != '-' else ''
    return '**%s**%s%s: %s' % (q['id'], where, deadline, t['question'])


def view(name, proj, texts, today):
    """The Markdown of one project's view and its counts."""
    items = proj['items']
    subjects = [(k, v) for k, v in items.items() if v['kind'] == 'subject']
    groups = dict((g, []) for g in GROUPS)
    done = 0
    pending = []                       # done steps with a pending proof
    for k, v in items.items():
        if v['kind'] != 'step' or 'rung' not in v:
            continue
        if v['done']:
            done += 1
            if v.get('pending_proofs'):
                pending.append((k, v))
            continue
        groups[classify(v)].append((k, v))
    total = done + sum(len(g) for g in groups.values())
    open_refs = {'%s:%s' % (name, k) for g in groups.values() for k, _ in g}
    loose = [q for q in proj.get('questions', []) if not any(r in open_refs for r in (q.get('steps') or []))]

    L = ['# %s - decisions to take and decisions to code' % name, '', GENERATED % today, '']
    L.append('From the tree, through the checker: the decisions to take, the decisions taken and waiting for code, '
             'the code waiting for its test, and the steps that wait only for a proof. Done steps (test and commit '
             'confirmed) are hidden.')
    L.append('')
    L.append('**In one line**: %d step(s) wait for a decision / %d have the decision taken and wait for code / '
             '%d have the code and wait for the test to be confirmed / %d have no code and wait only for a proof / '
             '%d done / %d in all.' % (len(groups['decide']), len(groups['code']), len(groups['test']),
                                       len(groups['proof']), done, total))
    L.append('')

    def by_subject(group, line, empty):
        if not groups[group]:
            L.append(empty)
            L.append('')
        for a, av in subjects:
            ps = [(k, v) for k, v in groups[group] if k.split('.')[0] == a]
            if not ps:
                continue
            L.append('### %s / %s' % (a, av['name']))
            L.append('')
            for k, v in ps:
                line(k, v)
            L.append('')

    def decide_line(k, v):
        L.append('- `%s` %s' % (k, v['name']))
        for q in v.get('questions', []):
            L.append('  - ' + question_line(q, name, texts))
        for t in v['tasks']:
            if t['required'] == 'decision recorded' and not t['done']:
                L.append('  - decision missing (`%s`): %s' % (t['id'], t['name']))
        if v.get('pending_around'):
            L.append('  - waits for a decision around it: ' + ', '.join('`%s`' % x for x in v['pending_around']))

    L.append('## 1. Decisions to take')
    L.append('')
    by_subject('decide', decide_line, 'No step waits for a decision.')
    if loose:
        L.append('### Open questions that hold no open step')
        L.append('')
        for q in loose:
            L.append('- **%s** (%s): %s' % (q['id'], q.get('gate', '-'), q['question']))
        L.append('')

    L.append('## 2. Decision taken, waiting for code')
    L.append('')
    by_subject('code', lambda k, v: L.append('- `%s` %s - %s - %s' % (k, v['name'], days_text(v.get('estimate')),
                                                                     state_for_code(v))),
               'No step with its decision taken waits for code.')

    L.append('## 3. Code written, test to confirm')
    L.append('')
    by_subject('test', lambda k, v: L.append('- `%s` %s - missing: %s' % (k, v['name'], missing_proofs(v))),
               'No step with its code waits for the test to be confirmed.')

    L.append('## 4. No code, proof only')
    L.append('')
    by_subject('proof', lambda k, v: L.append('- `%s` %s - missing: %s - %s' % (k, v['name'], missing_proofs(v),
                                                                               state_for_code(v))),
               'No step without code waits for a proof.')

    L.append('## 5. Outside the lists (so the count closes)')
    L.append('')
    L.append('- **Done** (test and commit confirmed, or every proof): %d' % done)
    L.append('- **Done with a pending proof** (%d; it never holds the step): %s'
             % (len(pending), '; '.join('`%s` (%s)' % (k, missing_proofs(v, v['pending_proofs'])) for k, v in pending)
                or '-'))
    L.append('')
    count = dict((g, len(groups[g])) for g in GROUPS)
    count.update({'done': done, 'total': total, 'loose': len(loose), 'pending': len(pending)})
    return '\n'.join(L), count


def read_registered(path):
    """The first table of `_registered.md` whose first column is "Project": the projects
    registered but not started (no tree, outside the counts)."""
    if not path or not os.path.isfile(path):
        return []
    with open(path, encoding='utf-8') as f:
        lines = f.read().splitlines()
    rows, head = [], None
    for line in lines:
        cs = cells(line)
        if cs is None:
            if head is not None and rows:
                break
            continue
        if head is None:
            if cs and cs[0] == 'Project':
                head = cs
            continue
        if not is_separator(cs):
            rows.append(dict(zip(head, cs)))
    return rows


def index(rows, today, registered=()):
    """The index: one line per project, most decisions to take first; then the registered-only projects."""
    L = ['# Decisions per project - index', '', GENERATED % today, '']
    L.append('One line per project, most decisions to take first. Done steps (test and commit confirmed) are not '
             'listed in the views.')
    L.append('')
    L.append('| Project | Wait for a decision | Decision taken, wait for code | Code written, test to confirm '
             '| No code, proof only | Done | Total | Questions holding no open step |')
    L.append('|---|---|---|---|---|---|---|---|')
    keys = ('decide', 'code', 'test', 'proof', 'done', 'total', 'loose')
    total = dict((k, 0) for k in keys)
    for pn, c in sorted(rows, key=lambda x: (-x[1]['decide'], -x[1]['code'], x[0])):
        L.append('| [%s](%s.md) | ' % (pn, pn) + ' | '.join(str(c[k]) for k in keys) + ' |')
        for k in keys:
            total[k] += c[k]
    L.append('| **Portfolio** | ' + ' | '.join('**%d**' % total[k] for k in keys) + ' |')
    L.append('')
    if registered:
        L.append('## Registered, no tree yet')
        L.append('')
        L.append('%d project(s) registered in the data folder\'s `_registered.md`. They have no tree yet, so they '
                 'stay outside the counts above; their pending items are raised when work on each one starts.'
                 % len(registered))
        L.append('')
        cols = list(registered[0].keys())
        L.append('| ' + ' | '.join(cols) + ' |')
        L.append('|' + '---|' * len(cols))
        for r in registered:
            L.append('| ' + ' | '.join(r.get(c, '') for c in cols) + ' |')
        L.append('')
    return '\n'.join(L)


def write_views(data, data_dir, out_dir):
    """Write one view per project and the index into `out_dir`; returns [(project, counts)]."""
    texts = {}
    for pn, p in data['projects'].items():
        for q in p.get('questions', []):
            texts[(pn, q['id'])] = q
    os.makedirs(out_dir, exist_ok=True)
    rows = []
    for pn, p in data['projects'].items():
        text, count = view(pn, p, texts, data['today'])
        with open(os.path.join(out_dir, pn + '.md'), 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)
        rows.append((pn, count))
    registered = read_registered(os.path.join(data_dir, '_registered.md'))
    with open(os.path.join(out_dir, 'INDEX.md'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(index(rows, data['today'], registered))
    return rows
