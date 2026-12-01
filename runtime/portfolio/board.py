#!/usr/bin/env python3
"""board.py - the project board of portfolio governance (engine-kit runtime, T133).

The picture of the moment, as a tree: product -> project -> subject -> open step. At every
level, three bars answer the three questions an owner asks of a portfolio:

  Decisions      how many steps are already decided (the rest wait for the owner)
  Code           how many steps are done, how many are in code, and the days left
  Dependencies   how many items of OTHER projects the open steps wait on are already met

Where a step waits for a decision, a button copies a short prompt that opens a session to
answer those decisions, one question at a time. Nothing is measured here: the checker
(check_tree.py, in-process) derives every number from the trees, and nobody types one.

Usage:
  python board.py <data-dir> --out <governance-dir> [--today YYYY-MM-DD] [--capacity N]
                  [--notes FILE] [--order FILE] [--rules FILE] [--session-words WORDS]
                  [--events FILE]

  --order   the owner's confirmed order of the projects (one project per line); the board
            groups the projects by the charter's Product and orders them by this file
  --rules   the case's own lines (language, skills to use, the commit rule), appended to
            every copied prompt

Writes <out>/panel/board.html. Exit codes: 0 generated; 1 generated, but the checker found
format errors; 2 usage.

Python 3.8+, standard library only; runs under `python -I`.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import queue_common as qc  # noqa: E402
from queue_common import esc  # noqa: E402

PAGE = 'board.html'


def count(steps, proj):
    """The three bars of a set of steps of project `proj`."""
    total = len(steps)
    open_ = [s for s in steps if not s['done']]
    decide = [s for s in open_ if s['to_decide']]
    in_code = [s for s in open_ if s['rung'] in (4, 5)]
    lo = sum((s.get('estimate') or [0, 0])[0] for s in open_)
    hi = sum((s.get('estimate') or [0, 0])[1] for s in open_)
    ext = {}
    for s in open_:
        for d in s['dependencies']:
            if d['project'] != proj:
                ext[d['ref']] = ext.get(d['ref'], True) and d['met']
    return {'total': total, 'done': total - len(open_), 'decide': len(decide), 'in_code': len(in_code),
            'left': (lo, hi), 'ext_total': len(ext), 'ext_open': sorted(r for r, ok in ext.items() if not ok),
            'stopped': sum(1 for s in open_ if s['stopped']), 'ready': sum(1 for s in open_ if s['ready'])}


def bar(label, done, total, note, cls, partial=0):
    if total == 0:
        return ('<div class="row"><span class="lab">%s</span><div class="bar empty"></div>'
                '<span class="note">nothing here</span></div>' % label)
    return ('<div class="row"><span class="lab">%s</span>'
            '<div class="bar" role="img" aria-label="%s: %d of %d"><i class="%s" style="width:%.1f%%"></i>'
            '<i class="part" style="width:%.1f%%"></i></div>'
            '<span class="note"><b class="num">%d/%d</b> %s</span></div>'
            % (label, label, done, total, cls, 100.0 * done / total, 100.0 * partial / total, done, total, note))


def three_bars(c):
    dec = bar('Decisions', c['total'] - c['decide'], c['total'],
              '/ %d step(s) to decide' % c['decide'] if c['decide'] else '/ everything decided', 'dec')
    cod = bar('Code', c['done'], c['total'],
              '/ %d in code / %s left' % (c['in_code'], qc.days_text(c['left'])) if c['total'] > c['done'] else '/ done',
              'cod', c['in_code'])
    met = c['ext_total'] - len(c['ext_open'])
    dep = bar('Dependencies', met, c['ext_total'],
              '/ %d of other projects still open' % len(c['ext_open']) if c['ext_open'] else '/ none open', 'dep')
    return '<div class="bars">%s%s%s</div>' % (dec, cod, dep)


def chips(c):
    out = []
    if c['decide']:
        out.append('<span class="chip warn">%d to decide</span>' % c['decide'])
    if c['stopped']:
        out.append('<span class="chip bad">%d stopped</span>' % c['stopped'])
    if c['ready']:
        out.append('<span class="chip ok">%d ready to code</span>' % c['ready'])
    if c['total'] and c['done'] == c['total']:
        out.append('<span class="chip ok">done</span>')
    return ' '.join(out)


def step_state(s):
    if s['to_decide']:
        missing = s['decisions_missing'] or s['tasks_to_decide'] or s['pending_around']
        return 'warn', 'decide: ' + ', '.join(missing[:4])
    if s['impeded']:
        return 'bad', 'impeded: ' + ', '.join(i.get('item') or '?' for i in s['impeded_by'][:3])
    waiting = [d['ref'] for d in s['dependencies'] if not d['met']]
    if waiting:
        return 'bad', 'waits: ' + ', '.join(waiting[:4])
    if s['ready']:
        return 'ok', 'ready to code'
    return '', s['rung_name']


def decision_prompt(pf, proj, steps, subject=None):
    """The short prompt that opens a session for the owner to answer the pending decisions."""
    decide = [s for s in steps if not s['done'] and s['to_decide']]
    if not decide:
        return ''
    P = pf.d['projects'][proj]
    names = dict((t['id'], t['name']) for s in steps for t in s.get('tasks', []))
    questions = dict((q['id'], q) for q in P.get('questions', []))
    lines = []
    for s in decide:
        lines.append('- %s - %s' % (s['id'], s['name']))
        for tid in s['decisions_missing'] or s['tasks_to_decide']:
            lines.append('  - %s: %s' % (tid, names.get(tid, '')))
        for q in s['questions']:
            qq = questions.get(q['id'], {})
            lines.append('  - question %s: %s (%s)' % (q['id'], qq.get('question', ''), qq.get('where', '')))
        for ref in s['pending_around']:
            lines.append('  - waits for a decision on %s' % ref)
    target = 'subject %s of project %s' % (subject, proj) if subject else 'project %s' % proj
    return pf.with_rules([
        'Decision session: %s.' % target,
        'Project repository (from the charter): %s' % pf.repository(proj),
        'Project tree: %s' % pf.tree_file(proj),
        '',
        'These %d step(s) wait for my decision:' % len(decide),
    ] + lines + [
        '',
        'I give the definitions; you go on within your responsibility and with your skills. Read the tree and the',
        'source of each item before asking. Ask one question per message, in plain words, with the options and your',
        'recommendation. If an item needs a responsibility or a skill you do not have, do not improvise: say what is',
        'missing and ask me for the definition. Record each answer in its place (the decision in the project\'s',
        'register, the proof in the tree). At the end, close the front; the closing regenerates this board.',
    ])


def subject_html(pf, sid, subj, steps, proj):
    c = count(steps, proj)
    rows = []
    for s in steps:
        if s['done']:
            continue
        cls, text = step_state(s)
        rows.append('<tr><td class="ref">%s</td><td>%s</td><td>%s</td><td><span class="chip %s">%s</span></td>'
                    '<td class="r num">%s</td></tr>' % (esc(s['id']), esc(s['name']), esc(s['rung_name']), cls,
                                                        esc(text), qc.days_text(s.get('estimate'))))
    table = ('<div class="scroll"><table><thead><tr><th>Step</th><th>Name</th><th>Rung</th><th>State</th>'
             '<th class="r">Estimate</th></tr></thead><tbody>%s</tbody></table></div>' % ''.join(rows)
             if rows else '<p class="sub">Every step done.</p>')
    return ('<details class="subject"><summary><span class="ref">%s</span> %s %s</summary>%s%s%s</details>'
            % (esc(sid), esc(subj['name']), chips(c), three_bars(c),
               qc.copy_button(decision_prompt(pf, proj, steps, sid), 'Copy the prompt to answer the decisions'), table))


def project_html(pf, proj):
    P = pf.d['projects'][proj]
    steps = [s for s in pf.steps.values() if s['proj'] == proj]
    steps.sort(key=lambda s: pf.tree_order[s['ref']])
    by_subject = {}
    for s in steps:
        by_subject.setdefault(s['id'].split('.')[0], []).append(s)
    c = count(steps, proj)
    open_, closed = [], []
    for sid, subj in P['items'].items():
        if subj['kind'] == 'subject' and by_subject.get(sid):
            block = subject_html(pf, sid, subj, by_subject[sid], proj)
            (open_ if any(not s['done'] for s in by_subject[sid]) else closed).append(block)
    rest = ('<details class="closed"><summary>%d subject(s) done</summary>%s</details>' % (len(closed), ''.join(closed))
            if closed else '')
    errors = ('<p class="sub"><span class="chip bad">%d format error(s)</span> the counts below may be incomplete</p>'
              % len(P['errors']) if P.get('errors') else '')
    return ('<details class="project" id="%s"><summary><b>%s</b> <span class="sub">%d/%d steps</span> %s</summary>'
            '<p class="sub">%s<br>Tree updated: %s</p>%s%s%s%s%s</details>'
            % (esc(proj), esc(proj), c['done'], c['total'], chips(c), esc(P['charter'].get('Result', '')),
               esc((P['header'].get('Updated') or '-')[:80]), errors, three_bars(c),
               qc.copy_button(decision_prompt(pf, proj, steps), 'Copy the prompt to answer the decisions'),
               ''.join(open_), rest)), c


def generate(pf):
    body, total = [], {'total': 0, 'done': 0, 'decide': 0}
    n = 0
    for product, projects in pf.groups():
        blocks = []
        for proj in projects:
            block, c = project_html(pf, proj)
            blocks.append(block)
            n += 1
            for k in total:
                total[k] += c[k]
        body.append('<h2>%s</h2>%s' % (esc(product), ''.join(blocks)))
    head = ('<p class="sub">The picture of the moment, generated from the trees on <span class="num">%s</span> / '
            '%d project(s) / <b class="num">%d/%d</b> steps done / <b class="num">%d</b> step(s) waiting for a decision</p>'
            '<div class="legend"><span><i style="background:var(--dec)"></i>Decisions: steps already decided</span>'
            '<span><i style="background:var(--cod)"></i>Code: steps done (pale = in code)</span>'
            '<span><i style="background:var(--dep)"></i>Dependencies: items of other projects already met</span></div>'
            % (esc(pf.today), n, total['done'], total['total'], total['decide']))
    footer = ('Sources: the data folder through runtime/portfolio/check_tree.py. To change the board, update the '
              'project\'s tree when the session closes and generate it again.')
    path = pf.page_path(PAGE)
    qc.write(path, qc.page('Project board', PAGE, head + ''.join(body), footer, 'board.py', pf.today))
    print('board: %s (%d project(s), %d/%d steps, %d to decide)' % (path, n, total['done'], total['total'], total['decide']))
    return path


def main(argv=None):
    qc.reconfigure_stdout()
    args, today = qc.read_args(qc.base_parser('Generate the project board of a portfolio.'), argv)
    if args is None:
        return today
    pf = qc.Portfolio(args, today, __file__)
    generate(pf)
    return 1 if pf.d['errors'] else 0


if __name__ == '__main__':
    sys.exit(main())
