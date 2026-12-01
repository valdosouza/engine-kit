#!/usr/bin/env python3
"""decision_queue.py - the decision queue of portfolio governance (engine-kit runtime, T135).

The decisions the owner can take NOW, in order, aligned with one another. Sister of the
execution queue (exec_queue.py): the same order, the same kind of lock, the same way of
copying the prompt.

The alignment comes from the checker: a step is "to decide" when it has a decision of its
own (a `decision recorded` task at "-", or an open question that holds it) or when it
depends on a step still to decide. Hence three groups:

  FREE            a decision of its own and nothing above it still to decide: in the queue
  WAITS ANOTHER   a decision of its own, but it depends on a step still to decide: it
                  enters the queue only after that one
  HEIR            no decision of its own: it only waits for the one above and is settled
                  with it (it asks for no session)

One decision session per project, because the answers go to the same tree: a row of the
queue is a PROJECT, with its free decisions in order inside one prompt.

  python decision_queue.py <data-dir> --out <governance-dir>                 generate the page
  python decision_queue.py <data-dir> --out <dir> --start <project> <stamp> <queue date>
  python decision_queue.py <data-dir> --out <dir> --check <project>          after each decision
  python decision_queue.py <data-dir> --out <dir> --release <project>

  --start    refuses a project already in decision; checks that the project's free decisions
             are the ones of the prompt (the stamp); writes the lock
             (<out>/panel/in-decision/<project>.json, created exclusively)
  --check    what is still free in the project, and how the steps of OTHER projects that
             depend on it stand now
  --release  removes the lock

Other options: --today, --capacity, --notes, --order, --rules, --session-words (board.py).
With --events FILE every --start, --check and --release appends one line to the case's event
log (decision.started, decision.checked, decision.released - runtime/events).

Writes <out>/panel/decision-queue.html. Exit codes: 0 done; 1 the free decisions changed or
none is free; 2 usage; 3 the project already has a decision session.

Python 3.8+, standard library only; runs under `python -I`.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import exec_queue  # noqa: E402
import queue_common as qc  # noqa: E402
from queue_common import esc  # noqa: E402

PAGE = 'decision-queue.html'
LOCKS = 'in-decision'


def locks_of(pf):
    return qc.Locks(os.path.join(pf.panel_dir, LOCKS))


def own(it):
    return bool(it.get('decisions_missing') or it.get('questions'))


def classify(pf):
    """(free decisions per project in order, the ones that wait another, the heirs, the questions by id)."""
    rows = pf.ordered(keep=lambda it: it.get('to_decide') and not it.get('done'))
    free, held, heirs = {}, [], []
    for x in rows:
        it = x['it']
        x['above'] = list(it.get('pending_around') or [])
        x['below'] = [r for r in x['cascade'] if pf.steps[r].get('to_decide')]        # who waits for this decision
        x['support'] = sorted({r for d in it.get('dependencies') or [] if d.get('met')
                               for r in pf.steps_below(d['project'], d['id'])})        # decided or done above it
        if not own(it):
            heirs.append(x)
        elif x['above']:
            held.append(x)
        else:
            free.setdefault(it['proj'], []).append(x)
    questions = {}
    for P in pf.d['projects'].values():
        for q in P.get('questions', []):
            questions[q['id']] = q
    return free, held, heirs, questions


def project_stamp(decisions):
    return qc.stamp_of([(x['ref'], x['stamp']) for x in decisions])


def decision_prompt(pf, proj, decisions, pos, stamp, questions):
    names = dict((t['id'], t['name']) for x in decisions for t in x['it'].get('tasks', []))
    lines = [
        'Decision session of project %s' % proj,
        'Position %d in the decision queue of %s (%s).' % (pos, pf.today, pf.page_path(PAGE)),
        'Stamp: %s' % stamp,
        'Project repository (from the charter): %s' % pf.repository(proj),
        'Project tree: %s' % pf.tree_file(proj),
        '',
        'FIRST, before reading any other file: mark the project as IN DECISION in the queue, so that I do not open',
        'two decision sessions on the same project. Run',
        '   ' + pf.command('--start', proj, stamp, pf.today),
        'It checks that the free decisions of the project are still the ones below, writes the lock and regenerates',
        'the queue page. If it answers ALREADY IN DECISION, CHANGED or NOTHING FREE, stop and show me the answer.',
        '',
        'Decisions to take, in this order (%d):' % len(decisions),
    ]
    for i, x in enumerate(decisions, 1):
        it = x['it']
        where = pf.milestone_text(x) + (', critical path' if x['critical'] else '')
        lines.append('%d. %s - %s (%s)' % (i, it['id'], it['name'], where))
        for tid in it.get('decisions_missing') or []:
            lines.append('   - decide %s: %s' % (tid, names.get(tid, '')))
        for q in it.get('questions') or []:
            qq = questions.get(q['id'], {})
            lines.append('   - question %s: %s (%s)' % (q['id'], qq.get('question', ''), qq.get('where', '')))
        if x['support']:
            lines.append('   - rests on what is already decided or done in: %s' % ', '.join(x['support'][:8]))
        if x['below']:
            lines.append('   - %d step(s) wait for this decision: %s%s'
                         % (len(x['below']), ', '.join(x['below'][:8]), ' ...' if len(x['below']) > 8 else ''))
    lines += [
        '',
        'So that the decisions stay aligned with one another:',
        '- Before each question, read in the tree and in the decision register what this decision rests on and what',
        '  will depend on it, in other projects too. Your recommendation must not contradict a recorded decision; if',
        '  it does, say which one and why, and I choose.',
        '- Follow the order above: a decision higher up may change one below.',
        '- Ask one question per message, in plain words, with the options and your recommendation. Read the source first.',
        '- Record each answer in its place (the decision in the project\'s register, the proof in the tree, the',
        '  `decision recorded` task fulfilled). A decision that belongs to another project is not recorded here: say',
        '  which project and stop at it.',
        '- After recording each decision, run',
        '   ' + pf.command('--check', proj),
        '  It shows what the decision unlocked and what, in other projects, depends on this one. Tell me in one line.',
        '',
        'At the end: close the front and release the lock:',
        '   ' + pf.command('--release', proj),
        'Commit only with my release word, and only the files of this session.',
    ]
    return pf.with_rules(lines)


def build(pf):
    free, held, heirs, questions = classify(pf)
    rows = []
    for pos, (proj, decisions) in enumerate(sorted(free.items(), key=lambda kv: kv[1][0]['key']), 1):
        st = project_stamp(decisions)
        rows.append({'pos': pos, 'proj': proj, 'decisions': decisions, 'stamp': st,
                     'prompt': decision_prompt(pf, proj, decisions, pos, st, questions)})
    return rows, held, heirs


def generate(pf):
    rows, held, heirs = build(pf)
    locks = locks_of(pf)
    taken = locks.all()
    alive = {x['proj'] for x in rows} | {x['it']['proj'] for x in held}
    for proj in list(taken):            # a project with no decision left, free or held: its session closed without --release
        if proj not in alive:
            locks.drop(proj)
            rec = taken.pop(proj)
            pf.event('decision.released', proj, None, rec.get('session'),
                     {'free_left': 0, 'pruned': True, 'minutes': qc.minutes_since(rec.get('since'))})
    coding = exec_queue.locks_of(pf).all()

    def items(decisions):
        out = []
        for x in decisions:
            marks = []
            if x['critical']:
                marks.append('<span class="chip bad">critical</span>')
            if x['below']:
                marks.append('<span class="chip warn">aligns %d</span>' % len(x['below']))
            out.append('<li><span class="ref">%s</span> %s %s</li>' % (esc(x['it']['id']), esc(x['it']['name']), ' '.join(marks)))
        return '<ol class="decs">%s</ol>' % ''.join(out)

    free_rows, deciding = [], []
    for x in rows:
        proj, first = x['proj'], x['decisions'][0]
        where = ('%s / %s' % (esc(first['milestone']), esc(first['deadline'] or 'to decide')) if first['milestone']
                 else 'no milestone')
        if proj in taken:
            deciding.append('<tr><td><span class="chip warn">in decision</span></td><td><b>%s</b></td><td>%s</td>'
                            '<td class="num">since %s</td></tr>' % (esc(proj), items(x['decisions']),
                                                                    esc(taken[proj].get('since', '?'))))
            continue
        code = '<span class="chip">a code session is open on the project</span>' if proj in coding else ''
        free_rows.append('<tr data-ref="%s" data-stamp="%s"><td><span class="pos num">%d</span></td><td class="act">%s</td>'
                         '<td><b>%s</b> %s<span class="mark"></span></td><td class="name">%s</td>'
                         '<td class="num sub">%s</td></tr>' % (esc(proj), x['stamp'], x['pos'], qc.copy_button(x['prompt']),
                                                               esc(proj), code, items(x['decisions']), where))
    n_decisions = sum(len(x['decisions']) for x in rows if x['proj'] not in taken)

    free_table = ('<div class="scroll"><table class="queue"><thead><tr><th>#</th><th></th><th>Project</th>'
                  '<th>Decisions, in this order</th><th>Milestone</th></tr></thead><tbody>%s</tbody></table></div>'
                  % ''.join(free_rows)) if free_rows else '<p class="none">No decision is free now.</p>'
    in_table = ('<div class="scroll"><table class="queue"><tbody>%s</tbody></table></div>' % ''.join(deciding)
                if deciding else '<p class="none">No session has marked a project in decision.</p>')

    def plain(xs, word):
        return ''.join('<tr><td>%s</td><td class="ref">%s</td><td>%s</td><td class="sub">%s %s</td></tr>'
                       % (esc(x['it']['proj']), esc(x['it']['id']), esc(x['it']['name']), word, esc(', '.join(x['above'])))
                       for x in xs)

    body = '\n'.join([
        '<p class="sub">Trees of <span class="num">%s</span> / page generated at <span class="num">%s</span>, it reloads '
        'itself every 20 s</p>' % (esc(pf.today), qc.now_text()),
        '<div class="counts"><span><b class="num">%d</b>project(s) with a free decision (%d decisions)</span>'
        '<span><b class="num">%d</b>in decision</span><span><b class="num">%d</b>wait another decision</span>'
        '<span><b class="num">%d</b>settle by themselves</span></div>'
        % (len(free_rows), n_decisions, len(deciding), len(held), len(heirs)),
        '<h2>May go into decision</h2>',
        '<p class="sub">One session per project, with its free decisions in order inside one prompt. The prompt tells the '
        'session to mark the project <b>in decision</b> first, to read what each decision rests on and what depends on it, '
        'and not to contradict a recorded decision. "aligns N" = steps that wait for this decision.</p>', free_table,
        '<h2>In decision</h2>', in_table,
        '<details class="more"><summary>Wait another decision first (%d)</summary><p class="sub">They have a decision of '
        'their own, but depend on a step still to decide. They enter the queue when it is decided.</p>'
        '<div class="scroll"><table><tbody>%s</tbody></table></div></details>' % (len(held), plain(held, 'after')),
        '<details class="more"><summary>Settle by themselves (%d)</summary><p class="sub">No decision of their own: they '
        'only wait for the decision above. They ask for no session.</p><div class="scroll"><table><tbody>%s</tbody>'
        '</table></div></details>' % (len(heirs), plain(heirs, 'settled with')),
        '<details class="more rule"><summary>How the order is made</summary><ol>'
        '<li>only a decision of its own (a <span class="ref">decision recorded</span> task at "-" or an open question) '
        'with nothing above it still to decide enters;</li>'
        '<li>the order is the execution queue\'s: the earliest milestone, the critical path, what unlocks most, the '
        'estimate, the order of the projects and of the tree;</li>'
        '<li>a project enters at the position of its most urgent decision; inside it, the same order.</li></ol>'
        '<p class="sub">The lock is one file per project in <span class="ref">panel/%s/</span>.</p></details>' % LOCKS])
    footer = 'Sources: the data folder through runtime/portfolio/check_tree.py, and the locks in panel/%s/.' % LOCKS
    path = pf.page_path(PAGE)
    qc.write(path, qc.page('Decision queue', PAGE, body, footer, 'decision_queue.py', pf.today, queue_key='decision-copied'))
    print('decision queue: %s (%d project(s) free with %d decisions, %d in decision, %d wait another, %d heirs)'
          % (path, len(free_rows), n_decisions, len(deciding), len(held), len(heirs)))
    return rows


def start(pf, proj, expected, since):
    locks = locks_of(pf)
    rec = locks.get(proj)
    if rec is not None:
        print('ALREADY IN DECISION: project %s has a decision session open since %s. Do not start: show this to the '
              'owner.' % (proj, rec.get('since')))
        return 3
    rows, _, _ = build(pf)
    x = next((r for r in rows if r['proj'] == proj), None)
    if x is None:
        print('NOTHING FREE: project %s has no free decision now (queue of %s). Stop and show this to the owner.'
              % (proj, since))
        return 1
    if x['stamp'] != expected:
        print('CHANGED: the stamp was %s and is now %s. The free decisions of the project today:' % (expected, x['stamp']))
        for dec in x['decisions']:
            print('  - %s - %s' % (dec['it']['id'], dec['it']['name']))
        print('Stop and show this to the owner before going on.')
        return 1
    rec = {'project': proj, 'stamp': expected, 'queue': since, 'since': qc.now_text(),
           'session': qc.session_id(proj, 'decisions')}
    if not locks.take(proj, rec):
        print('ALREADY IN DECISION: another session marked project %s just now. Do not start: show this to the owner.'
              % proj)
        return 3
    print('IN DECISION: %s marked since %s (%d decisions).' % (proj, rec['since'], len(x['decisions'])))
    pf.say_session(rec['session'])
    pf.event('decision.started', proj, None, rec['session'],
             {'stamp': expected, 'queue': since, 'position': x['pos'], 'decisions': len(x['decisions']),
              'waiting': len({r for dec in x['decisions'] for r in dec['below']}),
              'critical': any(dec['critical'] for dec in x['decisions'])})
    generate(pf)
    return 0


def check(pf, proj):
    """After each recorded decision: what is still free in the project and how what depends on it stands."""
    rows, _, _ = build(pf)
    x = next((r for r in rows if r['proj'] == proj), None)
    print('Free decisions in %s now: %s' % (proj, ', '.join(dec['it']['id'] for dec in x['decisions']) if x else 'none'))
    linked = []
    for ref, it in pf.steps.items():
        if it['proj'] == proj or it.get('done'):
            continue
        above = set(it.get('pending_around') or [])
        for dep in it.get('dependencies') or []:
            above.update(pf.steps_below(dep['project'], dep['id']))
        if not any(a.split(':')[0] == proj for a in above):
            continue
        if it.get('ready'):
            state = 'ready to code'
        elif it.get('to_decide') and own(it) and not it.get('pending_around'):
            state = 'a free decision'
        elif it.get('to_decide'):
            state = 'still waits for a decision'
        else:
            state = it.get('rung_name', '')
        linked.append('  - %s / %s / %s' % (ref, state, qc.short(it['name'], 90)))
    if linked:
        print('Steps of other projects that depend on %s (%d):' % (proj, len(linked)))
        print('\n'.join(linked))
    pf.event('decision.checked', proj, None, (locks_of(pf).get(proj) or {}).get('session'),
             {'free': len(x['decisions']) if x else 0, 'linked': len(linked)})
    generate(pf)
    return 0


def release(pf, proj):
    rec = locks_of(pf).get(proj) or {}
    if locks_of(pf).drop(proj):
        print('RELEASED: %s is no longer in decision.' % proj)
        rows, _, _ = build(pf)
        left = next((len(r['decisions']) for r in rows if r['proj'] == proj), 0)
        pf.event('decision.released', proj, None, rec.get('session'),
                 {'free_left': left, 'minutes': qc.minutes_since(rec.get('since'))})
    else:
        print('nothing to release: project %s was not in decision.' % proj)
    generate(pf)
    return 0


def main(argv=None):
    qc.reconfigure_stdout()
    ap = qc.base_parser('Generate the decision queue of a portfolio, or start, check and release a decision session.')
    ap.add_argument('--start', nargs=3, metavar=('PROJECT', 'STAMP', 'DATE'), help='<project> <stamp> <queue date>')
    ap.add_argument('--check', nargs=1, metavar='PROJECT', help='<project>')
    ap.add_argument('--release', nargs=1, metavar='PROJECT', help='<project>')
    args, today = qc.read_args(ap, argv)
    if args is None:
        return today
    if sum(1 for a in (args.start, args.check, args.release) if a) > 1:
        print('give one of --start, --check and --release')
        return 2
    pf = qc.Portfolio(args, today, __file__)
    if args.start:
        return start(pf, *args.start)
    if args.check:
        return check(pf, args.check[0])
    if args.release:
        return release(pf, args.release[0])
    generate(pf)
    return 1 if pf.d['errors'] else 0


if __name__ == '__main__':
    sys.exit(main())
