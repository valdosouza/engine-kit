#!/usr/bin/env python3
"""exec_queue.py - the execution queue of portfolio governance (engine-kit runtime, T134).

The steps READY TO CODE, in one precedence order across projects, each with the prompt that
opens its session - so that unattended sessions do not start coding in any order, and the
owner never opens the same step twice.

The order invents nothing; it reuses what governance already measures (queue_common.ordered):
  1. the milestone that pays for the step, the earliest deadline first; no milestone last;
  2. inside the milestone, the steps on its critical path;
  3. the step that unlocks most steps, directly and then in cascade;
  4. the smaller estimate, the owner's order of the projects, the order of the tree.
One code session per project: only the first step of each project is free; the others of
the same project wait their turn.

Every step carries a STAMP (its rung, tasks and dependencies). The session of the step
checks, before coding and after every finding, that the stamp and the turn did not change.

  python exec_queue.py <data-dir> --out <governance-dir>                    generate the page
  python exec_queue.py <data-dir> --out <dir> --start <project>:<step> <stamp> <queue date>
  python exec_queue.py <data-dir> --out <dir> --check <project>:<step> <stamp> <queue date>
  python exec_queue.py <data-dir> --out <dir> --release <project>:<step>

  --start    checks like --check and, when the step is stable, writes the project's lock
             (<out>/panel/in-execution/<project>.json, created exclusively) and regenerates
             the page; it refuses a project that already has a session
  --check    lists the progress lines recorded since the queue's date on the step and on
             its dependencies, and answers STABLE, CHANGED, OVERTAKEN or NOT READY
  --release  removes the lock (the session is closing, the step finished or not)

The lock of a step that is done, or gone from the tree, disappears at the next generation.
Other options: --today, --capacity, --notes, --order, --rules, --session-words (board.py).
With --events FILE every --start, --check and --release appends one line to the case's event
log (step.started, step.checked, step.released - runtime/events): counts and ids, no content.

Writes <out>/panel/exec-queue.html. Exit codes: 0 done (STABLE, IN EXECUTION, RELEASED,
generated); 1 the step changed, was overtaken, is not ready, or the lock is another step's;
2 usage or a step that is not in the tree; 3 the project already has a session.

Python 3.8+, standard library only; runs under `python -I`.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import queue_common as qc  # noqa: E402
from queue_common import esc  # noqa: E402

PAGE = 'exec-queue.html'
LOCKS = 'in-execution'


def locks_of(pf):
    return qc.Locks(os.path.join(pf.panel_dir, LOCKS))


def prune(pf, locks):
    """Drop the lock of a step already done or gone from the tree (its session closed without --release)."""
    for proj, rec in locks.all().items():
        it = pf.steps.get(rec.get('ref'))
        if it is None or it.get('done'):
            locks.drop(proj)
            pf.event('step.released', proj, str(rec.get('ref', '')).split(':', 1)[-1] or None, rec.get('session'),
                     {'done': bool(it and it.get('done')), 'pruned': True, 'minutes': qc.minutes_since(rec.get('since'))})


def kickstart_prompt(pf, x):
    it = x['it']
    proj = it['proj']
    open_ = [t for t in it.get('tasks', []) if not t.get('done')]
    done = [t for t in it.get('tasks', []) if t.get('done')]
    deps = [d['ref'] for d in it.get('dependencies') or []]
    lines = [
        'Step session: %s:%s - %s' % (proj, it['id'], it['name']),
        'Position %d in the execution queue of %s (%s).' % (x['pos'], pf.today, pf.page_path(PAGE)),
        'Stamp: %s' % x['stamp'],
        'Project repository (from the charter): %s' % pf.repository(proj),
        'Project tree: %s' % pf.tree_file(proj),
        'Milestone: %s%s' % (pf.milestone_text(x), ' / on the critical path' if x['critical'] else ''),
        'Unlocks: %d step(s) in cascade%s' % (len(x['cascade']),
                                             ' (%s directly)' % ', '.join(x['direct'][:6]) if x['direct'] else ''),
        'Estimate: %s' % qc.days_text(it.get('estimate')),
        '',
        'Tasks to fulfil (with the proof each one requires):',
    ] + ['- %s [%s]: %s' % (t['id'], t.get('required', ''), t['name']) for t in open_]
    if done:
        lines += ['', 'Already fulfilled (do not redo):'] + ['- %s: %s' % (t['id'], qc.short(t['name'], 160)) for t in done]
    if deps:
        lines += ['', 'Dependencies, all met when the queue was generated: ' + ', '.join(deps)]
    ref = '%s:%s' % (proj, it['id'])
    lines += [
        '',
        'FIRST, before reading any other file: mark the step as IN EXECUTION in the queue, so that I do not open',
        'this same step twice. Run',
        '   ' + pf.command('--start', ref, x['stamp'], pf.today),
        'It checks that the step is still stable, writes the project\'s lock and regenerates the queue page.',
        'If it answers ALREADY IN EXECUTION, CHANGED, OVERTAKEN or NOT READY, stop and show me the answer: do not start.',
        '',
        'Then:',
        '1. Go on only if the command answered IN EXECUTION.',
        '2. Open the execution card before any code: the step in the tree, its milestone, the rules by id, the',
        '   collision pre-flight and the independent reading of the card.',
        '3. One code session per project: write in no other repository.',
        '',
        'While you work:',
        '- Every finding goes to the project\'s tree as a progress line (finding, impediment) or a change request.',
        '- After recording a finding, run the same command with --check in place of --start. It lists the new',
        '  progress lines of the step and of its dependencies and says whether the step is STABLE. On CHANGED,',
        '  OVERTAKEN or NOT READY, stop and tell me what changed and why before going on.',
        '- A decision that is not in the tree is mine: ask one per message, with the options and your recommendation.',
        '',
        'At the end: close the front (the proofs in the tree, the checker at zero errors, the closing note) and',
        'release the lock:',
        '   ' + pf.command('--release', ref),
        'Commit only with my release word, and only the files of this session.',
    ]
    return pf.with_rules(lines)


def signs(x):
    out = []
    if x['critical']:
        out.append('<span class="chip bad">critical</span>')
    if x['cascade']:
        out.append('<span class="chip warn">unlocks %d</span>' % len(x['cascade']))
    return ' '.join(out)


def split(pf, rows, held):
    """(free rows, [(row, why it waits)])."""
    free, waiting = [], []
    for x in rows:
        proj = x['it']['proj']
        if proj in held:
            if held[proj].get('ref') != x['ref']:
                waiting.append((x, 'a session is open on the project (%s)' % str(held[proj].get('ref', '?')).split(':', 1)[-1]))
        elif x['free']:
            free.append(x)
        else:
            waiting.append((x, 'behind #%d on the project' % x['behind']))
    return free, waiting


def generate(pf):
    locks = locks_of(pf)
    prune(pf, locks)
    rows = pf.ordered()
    held = locks.all()
    free, waiting = split(pf, rows, held)

    running = []
    for proj, rec in held.items():
        it = pf.steps.get(rec.get('ref'), {})
        running.append('<tr><td><span class="chip warn">in execution</span></td><td><b>%s</b></td>'
                       '<td class="ref">%s</td><td class="name">%s</td><td class="num">since %s</td></tr>'
                       % (esc(proj), esc(it.get('id', rec.get('ref'))), esc(it.get('name', '')), esc(rec.get('since', '?'))))

    def free_row(x):
        it = x['it']
        return ('<tr data-ref="%s" data-stamp="%s"><td><span class="pos num">%d</span></td><td class="act">%s</td>'
                '<td><b>%s</b></td><td class="ref">%s</td><td class="name">%s<span class="mark"></span></td>'
                '<td class="num">%s</td><td>%s</td></tr>'
                % (esc(x['ref']), x['stamp'], x['pos'], qc.copy_button(kickstart_prompt(pf, x)), esc(it['proj']),
                   esc(it['id']), esc(it['name']), qc.days_text(it.get('estimate')), signs(x)))

    free_table = ('<div class="scroll"><table class="queue"><thead><tr><th>#</th><th></th><th>Project</th><th>Step</th>'
                  '<th>What it is</th><th>Estimate</th><th>Signs</th></tr></thead><tbody>%s</tbody></table></div>'
                  % ''.join(free_row(x) for x in free)) if free else '<p class="none">No step is free now.</p>'
    run_table = ('<div class="scroll"><table class="queue"><tbody>%s</tbody></table></div>' % ''.join(running)
                 if running else '<p class="none">No session has marked a step in execution.</p>')
    wait_rows = ''.join('<tr><td class="num sub">#%d</td><td>%s</td><td class="ref">%s</td><td>%s</td>'
                        '<td class="sub">%s</td></tr>' % (x['pos'], esc(x['it']['proj']), esc(x['it']['id']),
                                                          esc(x['it']['name']), esc(why)) for x, why in waiting)
    body = '\n'.join([
        '<p class="sub">Trees of <span class="num">%s</span> / page generated at <span class="num">%s</span>, it reloads '
        'itself every 20 s</p>' % (esc(pf.today), qc.now_text()),
        '<div class="counts"><span><b class="num">%d</b>free to start</span><span><b class="num">%d</b>in execution</span>'
        '<span><b class="num">%d</b>waiting their turn</span></div>' % (len(free), len(held), len(waiting)),
        '<h2>May go into execution</h2>',
        '<p class="sub">One per project. Copy the prompt and paste it into a new session: its first act marks the step '
        '<b>in execution</b> and the step leaves this list. After the copy the row stays marked until the session takes '
        'the lock.</p>', free_table,
        '<h2>In execution</h2>', run_table,
        '<details class="more"><summary>Waiting their turn (%d)</summary><div class="scroll"><table><tbody>%s</tbody>'
        '</table></div></details>' % (len(waiting), wait_rows),
        '<details class="more rule"><summary>How the order is made</summary><ol>'
        '<li>the milestone that pays for the step, the earliest deadline first; no milestone last;</li>'
        '<li>inside the milestone, the steps on its critical path;</li>'
        '<li>the step that unlocks most steps;</li>'
        '<li>the smaller estimate, the owner\'s order of the projects and the order of the tree.</li></ol>'
        '<p class="sub">One code session per project. The lock is one file per project in '
        '<span class="ref">panel/%s/</span>: <span class="ref">--start</span> refuses a project that already has a '
        'session; <span class="ref">--release</span> (or the step done) removes it.</p></details>' % LOCKS])
    footer = 'Sources: the data folder through runtime/portfolio/check_tree.py, and the locks in panel/%s/.' % LOCKS
    path = pf.page_path(PAGE)
    qc.write(path, qc.page('Execution queue', PAGE, body, footer, 'exec_queue.py', pf.today, queue_key='exec-copied'))
    print('execution queue: %s (%d free, %d in execution, %d waiting)' % (path, len(free), len(held), len(waiting)))
    return rows


def checked(pf, ref, answer, new, record, **more):
    """The `step.checked` event: the answer and how many progress lines are new, under the session that holds the lock."""
    if record:
        proj, item = ref.split(':', 1)
        rec = locks_of(pf).get(proj) or {}
        pf.event('step.checked', proj, item, rec.get('session') if rec.get('ref') == ref else None,
                 dict(answer=answer, new_progress=new, **more))


def check(pf, ref, expected, since, record=True):
    """The stability check a step's session runs before starting and after every finding."""
    if ref not in pf.steps:
        print('NOT FOUND: %s is not a step of any tree.' % ref)
        return 2
    new = qc.progress_since(pf, ref, since)
    if new:
        print('Progress lines since %s on the step and on its dependencies (%d):' % (since, len(new)))
        for line in new:
            print('  - ' + line)
    rows = pf.ordered()
    x = next((r for r in rows if r['ref'] == ref), None)
    it = pf.steps[ref]
    if x is None:
        why = 'done' if it.get('done') else 'rung "%s"' % it.get('rung_name')
        print('NOT READY: %s (%s). Stop and show this to the owner.' % (ref, why))
        checked(pf, ref, 'NOT READY', len(new), record)
        return 1
    ok = True
    if x['stamp'] != expected:
        ok = False
        print('CHANGED: the stamp was %s and is now %s - the rung, the tasks or the dependencies of the step changed '
              'since the queue was generated.' % (expected, x['stamp']))
    if not x['free']:
        ok = False
        print('OVERTAKEN: on project %s the turn is now position #%d (%s).'
              % (it['proj'], x['behind'], rows[x['behind'] - 1]['ref']))
    if ok:
        print('STABLE: %s is still ready and free at position %d, stamp %s.' % (ref, x['pos'], x['stamp']))
        checked(pf, ref, 'STABLE', len(new), record)
        return 0
    print('Stop and show the owner what changed before going on.')
    checked(pf, ref, 'CHANGED' if x['stamp'] != expected else 'OVERTAKEN', len(new), record, overtaken=not x['free'])
    return 1


def start(pf, ref, expected, since):
    """Check and, when stable, take the project's lock (created exclusively: two sessions never get one project)."""
    proj = ref.split(':')[0]
    locks = locks_of(pf)
    rec = locks.get(proj)
    if rec is not None:
        print('ALREADY IN EXECUTION: project %s has a session open on step %s since %s. Do not start: show this '
              'to the owner.' % (proj, rec.get('ref'), rec.get('since')))
        return 3
    code = check(pf, ref, expected, since, record=False)
    if code != 0:
        return code
    rec = {'ref': ref, 'stamp': expected, 'queue': since, 'since': qc.now_text(), 'session': qc.session_id(ref)}
    if not locks.take(proj, rec):
        print('ALREADY IN EXECUTION: another session marked project %s just now. Do not start: show this to the owner.'
              % proj)
        return 3
    print('IN EXECUTION: %s marked since %s.' % (ref, rec['since']))
    pf.say_session(rec['session'])
    x = next((r for r in pf.ordered() if r['ref'] == ref), None)
    if x:
        pf.event('step.started', proj, x['it']['id'], rec['session'],
                 {'stamp': expected, 'queue': since, 'position': x['pos'], 'estimate': x['it'].get('estimate'),
                  'milestone': x['milestone'], 'critical': x['critical'], 'unlocks': len(x['cascade'])})
    generate(pf)
    return 0


def release(pf, ref):
    """Drop the project's lock (the session is closing, the step finished or not) and regenerate the page."""
    proj = ref.split(':')[0]
    locks = locks_of(pf)
    rec = locks.get(proj)
    code = 0
    if rec is None:
        print('nothing to release: project %s had no step in execution.' % proj)
    elif rec.get('ref') != ref:
        print('NOT RELEASED: the lock of %s belongs to step %s, not to %s.' % (proj, rec.get('ref'), ref))
        return 1
    else:
        locks.drop(proj)
        print('RELEASED: %s is no longer in execution.' % ref)
        pf.event('step.released', proj, ref.split(':', 1)[1], rec.get('session'),
                 {'done': bool((pf.steps.get(ref) or {}).get('done')), 'minutes': qc.minutes_since(rec.get('since'))})
    generate(pf)
    return code


def main(argv=None):
    qc.reconfigure_stdout()
    ap = qc.base_parser('Generate the execution queue of a portfolio, or start, check and release a step.')
    ap.add_argument('--start', nargs=3, metavar=('STEP', 'STAMP', 'DATE'), help='<project>:<step> <stamp> <queue date>')
    ap.add_argument('--check', nargs=3, metavar=('STEP', 'STAMP', 'DATE'), help='<project>:<step> <stamp> <queue date>')
    ap.add_argument('--release', nargs=1, metavar='STEP', help='<project>:<step>')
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
        return check(pf, *args.check)
    if args.release:
        return release(pf, args.release[0])
    generate(pf)
    return 1 if pf.d['errors'] else 0


if __name__ == '__main__':
    sys.exit(main())
