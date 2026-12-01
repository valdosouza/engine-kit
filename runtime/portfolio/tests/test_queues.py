"""board.py and the three queues (exec_queue.py, decision_queue.py, dependency_queue.py), with what they
share (queue_common.py) and what the checker and the panel gained for them: the one precedence order, one
free step per project, the stamp, the exclusive session locks with start, check and release, the three
groups of the decision queue, the chain, the types and the tabs of the dependency queue, the impediment
without an address, the doors of the panel, and the example."""

import contextlib
import html
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

from helpers import EXAMPLE, TODAY, TOOL, Scratch, milestone, milestones, project, stage, step, subject

import board  # noqa: E402  (helpers put the tool folder on sys.path)
import decision_queue  # noqa: E402
import dependency_queue  # noqa: E402
import exec_queue  # noqa: E402
import panel  # noqa: E402
import queue_common as qc  # noqa: E402


def run_tool(tool, argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        try:
            code = tool.main(argv)
        except SystemExit as exc:
            code = exc.code
    return code, buf.getvalue()


class Tools(Scratch):
    def setUp(self):
        super().setUp()
        self.out = os.path.join(self.tmp, 'gov')

    def run_(self, tool, *extra):
        return run_tool(tool, [self.data, '--out', self.out, '--today', TODAY] + list(extra))

    def portfolio(self, tool=board, *extra):
        args, today = qc.read_args(qc.base_parser('test'), [self.data, '--out', self.out, '--today', TODAY] + list(extra))
        return qc.Portfolio(args, today, tool.__file__)

    def page(self, name):
        with open(os.path.join(self.out, 'panel', name), encoding='utf-8') as f:
            return f.read()

    def prompts(self, name):
        return [html.unescape(p) for p in re.findall(r'data-prompt="([^"]*)"', self.page(name))]

    def lock(self, folder, key):
        return os.path.join(self.out, 'panel', folder, key.replace(':', '__') + '.json')


def flow_tree():
    """alpha: P1 ready and unlocking two steps, P2 waiting on it, P3 ready; beta: P1 ready, P2 waiting on alpha."""
    alpha = (subject('A') + stage('A.E1', 'docs/a.md')
             + step('A.E1.P1', [('commit', '-')], est='2')
             + step('A.E1.P2', [('commit', '-')], est='1', deps='A.E1.P1')
             + step('A.E1.P3', [('commit', '-')], est='1'))
    beta = (subject('B') + stage('B.E1', 'docs/b.md')
            + step('B.E1.P1', [('commit', '-')], est='3')
            + step('B.E1.P2', [('commit', '-')], est='1', deps='alpha:A.E1.P1'))
    return alpha, beta


class Order(Tools):
    def setUp(self):
        super().setUp()
        self.alpha, self.beta = flow_tree()
        self.add('alpha', self.alpha)
        self.add('beta', self.beta)
        self.write('milestones.md', milestones(milestone('M1', ['alpha:A.E1'], deadline='2026-04-10'),
                                               milestone('M2', ['beta:B.E1'], deadline='2026-05-10')))

    def test_one_order_and_one_free_step_per_project(self):
        rows = self.portfolio().ordered()
        self.assertEqual([x['ref'] for x in rows], ['alpha:A.E1.P1', 'alpha:A.E1.P3', 'beta:B.E1.P1'])
        self.assertEqual([x['free'] for x in rows], [True, False, True])
        self.assertEqual(rows[1]['behind'], 1)
        self.assertTrue(rows[0]['critical'])
        self.assertEqual(rows[0]['cascade'], ['alpha:A.E1.P2', 'beta:B.E1.P2'])

    def test_the_earlier_deadline_comes_first(self):
        self.write('milestones.md', milestones(milestone('M1', ['alpha:A.E1'], deadline='2026-06-10'),
                                               milestone('M2', ['beta:B.E1'], deadline='2026-05-10')))
        self.assertEqual(self.portfolio().ordered()[0]['ref'], 'beta:B.E1.P1')

    def test_a_step_outside_every_milestone_comes_last(self):
        self.add('gamma', subject('G') + stage('G.E1') + step('G.E1.P1', [('commit', '-')], est='1'))
        self.assertEqual(self.portfolio().ordered()[-1]['ref'], 'gamma:G.E1.P1')

    def test_the_stamp_follows_the_structure_not_the_findings(self):
        before = self.portfolio().steps['alpha:A.E1.P1']
        self.add('alpha', self.alpha, progress=[('2026-03-19', 'A.E1.P1', 'finding', 'a note', '-')])
        with_finding = self.portfolio().steps['alpha:A.E1.P1']
        self.assertEqual(qc.stamp(before), qc.stamp(with_finding))
        self.add('alpha', self.alpha.replace('| A.E1.P1.T1 | something checkable | commit | - |',
                                             '| A.E1.P1.T1 | something else | commit | - |'))
        self.assertNotEqual(qc.stamp(before), qc.stamp(self.portfolio().steps['alpha:A.E1.P1']))

    def test_the_owners_order_file(self):
        order = self.write('order.txt', '# confirmed by the owner\n- `beta`\n1. alpha\nnobody\n', folder=self.tmp)
        pf = self.portfolio(board, '--order', order)
        self.assertEqual(pf.project_order, ['beta', 'alpha'])
        self.assertEqual(pf.groups(), [('x', ['beta', 'alpha'])])

    def test_locks_are_exclusive(self):
        locks = qc.Locks(os.path.join(self.tmp, 'locks'))
        self.assertTrue(locks.take('alpha:A.E1.P1', {'since': 'now'}))
        self.assertFalse(locks.take('alpha:A.E1.P1', {'since': 'later'}))
        self.assertEqual(locks.all(), {'alpha:A.E1.P1': {'since': 'now'}})
        self.assertTrue(locks.drop('alpha:A.E1.P1'))
        self.assertFalse(locks.drop('alpha:A.E1.P1'))


class Board(Tools):
    def setUp(self):
        super().setUp()
        tree = (subject('A') + stage('A.E1', 'docs/a.md')
                + step('A.E1.P1', [('commit', 'c1'), ('unit test', 't1')], est=None)
                + step('A.E1.P2', [('commit', 'c2'), ('unit test', '-')], est='2')
                + step('A.E1.P3', [('decision recorded', '-'), ('commit', '-')], est='3')
                + subject('Z') + stage('Z.E1', 'docs/z.md')
                + step('Z.E1.P1', [('commit', 'c9'), ('unit test', 't9')], est=None))
        self.add('alpha', tree, questions=[('A-Q1', 'Which plan?', 'prompts/a.md', 'A.E1.P3', '-', 'decision')])
        self.write('beta.md', project('beta', subject('B') + stage('B.E1', 'docs/b.md')
                                      + step('B.E1.P1', [('commit', '-')], est='1', deps='alpha:A.E1.P2'))
                   .replace('- **Product**: x', '- **Product**: Second product'))

    def test_three_bars_and_groups(self):
        code, log = self.run_(board)
        self.assertEqual(code, 0, log)
        self.assertIn('2 project(s), 2/5 steps, 1 to decide', log)
        page = self.page('board.html')
        self.assertIn('aria-label="Decisions: 3 of 4"', page)        # alpha: one of four steps to decide
        self.assertIn('aria-label="Code: 2 of 4"', page)
        self.assertIn('aria-label="Dependencies: 0 of 1"', page)     # beta waits on an item of alpha
        self.assertLess(page.index('<h2>x</h2>'), page.index('<h2>Second product</h2>'))
        self.assertIn('1 subject(s) done', page)                     # the finished subject folds at the end

    def test_the_decision_prompt_only_where_a_decision_waits(self):
        self.run_(board)
        prompts = self.prompts('board.html')
        self.assertEqual(len(prompts), 2)                            # the project alpha and its subject A
        self.assertIn('Decision session: project alpha.', prompts[0])
        self.assertIn('- A.E1.P3 - Step A.E1.P3', prompts[0])
        self.assertIn('question A-Q1: Which plan? (prompts/a.md)', prompts[0])
        self.assertIn('do not improvise', prompts[0])
        self.assertIn('Decision session: subject A of project alpha.', prompts[1])

    def test_the_cases_rules_end_every_prompt(self):
        rules = self.write('rules.txt', 'Answer in the language of the house.\n', folder=self.tmp)
        self.run_(board, '--rules', rules)
        self.assertTrue(all(p.endswith('Answer in the language of the house.') for p in self.prompts('board.html')))

    def test_self_contained_and_ascii(self):
        self.run_(board)
        page = self.page('board.html')
        self.assertTrue(page.startswith('<!doctype html>'))
        self.assertNotRegex(page, r'(?i)https?://|<link|src=|@import|url\(')
        self.assertIn('@media (prefers-color-scheme: dark)', page)
        page.encode('ascii')

    def test_usage_errors_exit_2(self):
        self.assertEqual(run_tool(board, [os.path.join(self.tmp, 'nope'), '--out', self.out])[0], 2)
        self.assertEqual(self.run_(board, '--order', os.path.join(self.tmp, 'none.txt'))[0], 2)
        self.assertEqual(run_tool(board, [self.data, '--out', self.out, '--today', '2026-13-01'])[0], 2)


class ExecQueue(Tools):
    def setUp(self):
        super().setUp()
        self.alpha, self.beta = flow_tree()
        self.add('alpha', self.alpha, progress=[('2026-03-18', 'A.E1.P1', 'finding', 'the endpoint needs a flag', '-')])
        self.add('beta', self.beta)
        self.write('milestones.md', milestones(milestone('M1', ['alpha:A.E1'], deadline='2026-04-10')))
        self.stamps = dict((x['ref'], x['stamp']) for x in self.portfolio().ordered())

    def test_the_page_lists_the_free_steps_with_their_prompt(self):
        code, log = self.run_(exec_queue)
        self.assertEqual(code, 0, log)
        self.assertIn('2 free, 0 in execution, 1 waiting', log)
        prompt = self.prompts('exec-queue.html')[0]
        self.assertIn('Step session: alpha:A.E1.P1 - Step A.E1.P1', prompt)
        self.assertIn('Stamp: %s' % self.stamps['alpha:A.E1.P1'], prompt)
        self.assertIn('--start alpha:A.E1.P1 %s %s' % (self.stamps['alpha:A.E1.P1'], TODAY), prompt)
        self.assertIn('--release alpha:A.E1.P1', prompt)
        self.assertIn('exec_queue.py', prompt)
        self.assertIn('Unlocks: 2 step(s) in cascade', prompt)
        self.assertIn('behind #1 on the project', self.page('exec-queue.html'))

    def test_start_takes_the_projects_lock_once(self):
        code, log = self.run_(exec_queue, '--start', 'alpha:A.E1.P1', self.stamps['alpha:A.E1.P1'], TODAY)
        self.assertEqual(code, 0, log)
        self.assertIn('IN EXECUTION: alpha:A.E1.P1', log)
        with open(self.lock('in-execution', 'alpha'), encoding='utf-8') as f:
            self.assertEqual(json.load(f)['ref'], 'alpha:A.E1.P1')
        self.assertIn('in execution</span>', self.page('exec-queue.html'))
        code, log = self.run_(exec_queue, '--start', 'alpha:A.E1.P1', self.stamps['alpha:A.E1.P1'], TODAY)
        self.assertEqual(code, 3, log)
        self.assertIn('ALREADY IN EXECUTION', log)
        code, log = self.run_(exec_queue, '--start', 'beta:B.E1.P1', self.stamps['beta:B.E1.P1'], TODAY)
        self.assertEqual(code, 0, log)                               # another project is another session

    def test_start_refuses_a_changed_an_overtaken_or_an_unready_step(self):
        code, log = self.run_(exec_queue, '--start', 'alpha:A.E1.P1', '0000000000', TODAY)
        self.assertEqual(code, 1, log)
        self.assertIn('CHANGED', log)
        code, log = self.run_(exec_queue, '--start', 'alpha:A.E1.P3', self.stamps['alpha:A.E1.P3'], TODAY)
        self.assertEqual(code, 1, log)
        self.assertIn('OVERTAKEN: on project alpha the turn is now position #1 (alpha:A.E1.P1)', log)
        code, log = self.run_(exec_queue, '--start', 'alpha:A.E1.P2', 'x', TODAY)
        self.assertEqual(code, 1, log)
        self.assertIn('NOT READY', log)
        code, log = self.run_(exec_queue, '--start', 'alpha:A.E9.P9', 'x', TODAY)
        self.assertEqual(code, 2, log)
        self.assertFalse(os.path.exists(self.lock('in-execution', 'alpha')))

    def test_check_lists_the_progress_since_the_queue(self):
        code, log = self.run_(exec_queue, '--check', 'alpha:A.E1.P1', self.stamps['alpha:A.E1.P1'], '2026-03-18')
        self.assertEqual(code, 0, log)
        self.assertIn('alpha:A.E1.P1 / finding: the endpoint needs a flag', log)
        self.assertIn('STABLE', log)
        code, log = self.run_(exec_queue, '--check', 'alpha:A.E1.P1', self.stamps['alpha:A.E1.P1'], '2026-03-19')
        self.assertNotIn('finding', log)

    def test_release_only_by_the_step_that_holds_the_lock(self):
        self.run_(exec_queue, '--start', 'alpha:A.E1.P1', self.stamps['alpha:A.E1.P1'], TODAY)
        code, log = self.run_(exec_queue, '--release', 'alpha:A.E1.P3')
        self.assertEqual(code, 1, log)
        self.assertIn('NOT RELEASED', log)
        code, log = self.run_(exec_queue, '--release', 'alpha:A.E1.P1')
        self.assertEqual(code, 0, log)
        self.assertFalse(os.path.exists(self.lock('in-execution', 'alpha')))
        self.assertIn('nothing to release', self.run_(exec_queue, '--release', 'alpha:A.E1.P1')[1])

    def test_the_lock_of_a_done_step_disappears(self):
        self.run_(exec_queue, '--start', 'alpha:A.E1.P1', self.stamps['alpha:A.E1.P1'], TODAY)
        self.add('alpha', self.alpha.replace('| A.E1.P1.T1 | something checkable | commit | - |',
                                             '| A.E1.P1.T1 | something checkable | commit | c1 |'))
        self.run_(exec_queue)
        self.assertFalse(os.path.exists(self.lock('in-execution', 'alpha')))

    def test_one_action_at_a_time(self):
        self.assertEqual(self.run_(exec_queue, '--check', 'a:A.E1.P1', 'x', TODAY, '--release', 'a:A.E1.P1')[0], 2)


class DecisionQueue(Tools):
    def setUp(self):
        super().setUp()
        self.alpha = (subject('A') + stage('A.E1', 'docs/a.md')
                      + step('A.E1.P1', [('decision recorded', '-'), ('commit', '-')], est='2')
                      + step('A.E1.P2', [('decision recorded', '-'), ('commit', '-')], est='1', deps='A.E1.P1')
                      + step('A.E1.P3', [('commit', '-')], est='1', deps='A.E1.P1'))
        self.add('alpha', self.alpha)
        self.add('beta', subject('B') + stage('B.E1', 'docs/b.md')
                 + step('B.E1.P1', [('commit', '-')], est='1', deps='alpha:A.E1.P1')
                 + step('B.E1.P2', [('commit', '-')], est='2'),
                 questions=[('B-Q1', 'Which carrier?', 'prompts/b.md', 'B.E1.P2', '-', 'decision')])
        self.add('gamma', subject('G') + stage('G.E1', 'docs/g.md') + step('G.E1.P1', [('commit', '-')], est='1'))

    def stamp_of(self, proj):
        rows, _, _ = decision_queue.build(self.portfolio(decision_queue))
        return next(r['stamp'] for r in rows if r['proj'] == proj)

    def test_free_waiting_and_heirs(self):
        free, held, heirs, _ = decision_queue.classify(self.portfolio(decision_queue))
        self.assertEqual(dict((p, [x['it']['id'] for x in xs]) for p, xs in free.items()),
                         {'alpha': ['A.E1.P1'], 'beta': ['B.E1.P2']})
        self.assertEqual([x['ref'] for x in held], ['alpha:A.E1.P2'])
        self.assertEqual(sorted(x['ref'] for x in heirs), ['alpha:A.E1.P3', 'beta:B.E1.P1'])
        self.assertEqual(free['alpha'][0]['below'], ['alpha:A.E1.P2', 'alpha:A.E1.P3', 'beta:B.E1.P1'])

    def test_one_row_per_project_with_its_prompt(self):
        code, log = self.run_(decision_queue)
        self.assertEqual(code, 0, log)
        self.assertIn('2 project(s) free with 2 decisions, 0 in decision, 1 wait another, 2 heirs', log)
        prompts = self.prompts('decision-queue.html')
        self.assertEqual(len(prompts), 2)
        alpha = next(p for p in prompts if p.startswith('Decision session of project alpha'))
        self.assertIn('1. A.E1.P1 - Step A.E1.P1 (no milestone)', alpha)
        self.assertIn('decide A.E1.P1.T1', alpha)
        self.assertIn('3 step(s) wait for this decision', alpha)
        self.assertIn('must not contradict a recorded decision', alpha)
        beta = next(p for p in prompts if p.startswith('Decision session of project beta'))
        self.assertIn('question B-Q1: Which carrier? (prompts/b.md)', beta)

    def test_start_check_and_release(self):
        stamp = self.stamp_of('alpha')
        code, log = self.run_(decision_queue, '--start', 'alpha', stamp, TODAY)
        self.assertEqual(code, 0, log)
        self.assertIn('IN DECISION: alpha', log)
        self.assertEqual(self.run_(decision_queue, '--start', 'alpha', stamp, TODAY)[0], 3)
        self.assertIn('in decision</span>', self.page('decision-queue.html'))
        code, log = self.run_(decision_queue, '--check', 'alpha')
        self.assertEqual(code, 0, log)
        self.assertIn('Free decisions in alpha now: A.E1.P1', log)
        self.assertIn('beta:B.E1.P1 / still waits for a decision', log)
        code, log = self.run_(decision_queue, '--release', 'alpha')
        self.assertIn('RELEASED', log)
        self.assertFalse(os.path.exists(self.lock('in-decision', 'alpha')))

    def test_start_refuses_changed_decisions_and_a_project_without_one(self):
        stamp = self.stamp_of('alpha')
        self.add('alpha', self.alpha.replace('| A.E1.P1.T1 | something checkable | decision recorded | - |',
                                             '| A.E1.P1.T1 | something checkable | decision recorded | A#1 |'))
        code, log = self.run_(decision_queue, '--start', 'alpha', stamp, TODAY)
        self.assertEqual(code, 1, log)
        self.assertIn('CHANGED', log)
        self.assertIn('A.E1.P2', log)                                # the next decision became free
        code, log = self.run_(decision_queue, '--start', 'gamma', 'x', TODAY)
        self.assertEqual(code, 1, log)
        self.assertIn('NOTHING FREE', log)

    def test_the_lock_of_a_project_with_nothing_left_disappears(self):
        self.run_(decision_queue, '--start', 'beta', self.stamp_of('beta'), TODAY)
        self.add('beta', subject('B') + stage('B.E1', 'docs/b.md') + step('B.E1.P2', [('commit', '-')], est='2'))
        self.run_(decision_queue)
        self.assertFalse(os.path.exists(self.lock('in-decision', 'beta')))


TABS = """# Tabs

**Scope**: method

## Tabs

| Tab | Name | Words | When to look |
|---|---|---|---|
| daily | Day to day | - | What can be resolved now. |
| vendor | Vendors | vendor; hosting | Waits for a supplier. |
| later | Later | - | Opens later. |

## Pinned items

| Item | Tab | Why |
|---|---|---|
%s
"""


class DependencyQueue(Tools):
    def setUp(self):
        super().setUp()
        self.alpha = (subject('A') + stage('A.E1', 'docs/a.md')
                      + step('A.E1.P0', [('commit', 'c0'), ('unit test', 't0')], est=None)
                      + step('A.E1.P1', [('commit', '-')], est='2')
                      + ''.join(step('A.E1.P%d' % n, [('commit', '-')], est='1') for n in range(2, 8)))
        self.progress = [
            ('2026-03-10', 'A.E1.P2', 'impediment', 'needs the export of beta', 'the beta session delivers beta:B.E1.P1'),
            ('2026-03-11', 'A.E1.P3', 'impediment', 'waits for the first endpoint', 'A.E1.P1'),
            ('2026-03-12', 'A.E1.P4', 'impediment', 'the plan is not chosen', 'the owner decides the plan'),
            ('2026-03-13', 'A.E1.P5', 'impediment', 'the sandbox is down', 'the hosting vendor'),
            ('2026-03-14', 'A.E1.P6', 'impediment', 'handled elsewhere', 'the beta session'),
            ('2026-03-15', 'A.E1.P7', 'impediment', 'waited for the base endpoint', 'A.E1.P0'),
        ]
        self.add('alpha', self.alpha, progress=self.progress)
        self.add('beta', subject('B') + stage('B.E1', 'docs/b.md') + step('B.E1.P1', [('commit', '-')], est='3'),
                 progress=[('2026-03-09', 'B.E1.P1', 'impediment', 'the certificate expired', 'the owner renews it')])

    def rows(self, *extra):
        rows, tabs = dependency_queue.build(self.portfolio(dependency_queue, *extra))
        return dict(('%s:%s' % (d['proj'], d['item']), d) for d in rows), tabs

    def test_the_checker_flags_the_impediment_without_an_address(self):
        code, data = self.check()
        self.assertEqual(code, 0)
        self.assertMessage(data['alerts'], 'alpha: A.E1.P6 impediment without an address')
        self.assertNoMessage(data['alerts'], 'A.E1.P2 impediment without an address')     # it cites the item
        self.assertNoMessage(data['alerts'], 'A.E1.P5 impediment without an address')     # no session word
        self.assertTrue(self.item(data, 'alpha', 'A.E1.P6')['impeded_by'][0]['no_address'])
        self.assertFalse(self.item(data, 'alpha', 'A.E1.P2')['impeded_by'][0]['no_address'])

    def test_the_session_words_are_the_cases(self):
        from helpers import run
        code, out = run([self.data, '--json', '--today', TODAY, '--session-words', 'vendor'])
        data = json.loads(out)
        self.assertMessage(data['alerts'], 'alpha: A.E1.P5 impediment without an address')
        self.assertNoMessage(data['alerts'], 'A.E1.P6 impediment without an address')

    def test_one_type_per_dependency(self):
        rows, _ = self.rows()
        kinds = dict((k, d['kind']) for k, d in rows.items())
        self.assertEqual(kinds, {'alpha:A.E1.P2': 'waits', 'alpha:A.E1.P3': 'code', 'alpha:A.E1.P4': 'decision',
                                 'alpha:A.E1.P5': 'read', 'alpha:A.E1.P6': 'no-address', 'alpha:A.E1.P7': 'close',
                                 'beta:B.E1.P1': 'action'})
        self.assertEqual(rows['alpha:A.E1.P3']['code'], ['alpha:A.E1.P1'])
        self.assertEqual(rows['alpha:A.E1.P7']['delivered'], ['alpha:A.E1.P0'])

    def test_the_chain_orders_the_queue(self):
        rows, _ = self.rows()
        waits, first = rows['alpha:A.E1.P2'], rows['beta:B.E1.P1']
        self.assertEqual(waits['before'], [first['key']])
        self.assertEqual(waits['level'], 2)
        self.assertEqual(first['opens'], [waits['pos']])
        self.assertEqual(waits['before_pos'], [first['pos']])
        self.assertEqual(max(d['pos'] for d in rows.values()), waits['pos'])     # whoever waits comes last

    def test_tabs_by_word_by_pin_and_by_what_it_waits_for(self):
        self.write('_dependency-tabs.md', TABS % ('| `alpha:A.E1.P4` | later | the owner asked |\n'
                                                  '| `beta:B.E1.P1` | vendor | the owner asked |'))
        rows, tabs = self.rows()
        self.assertEqual([t['id'] for t in tabs], ['daily', 'vendor', 'later'])
        self.assertEqual((rows['alpha:A.E1.P5']['tab'], rows['alpha:A.E1.P5']['tab_why']), ('vendor', 'the word "vendor"'))
        self.assertEqual(rows['alpha:A.E1.P5']['kind'], 'third')
        self.assertEqual(rows['alpha:A.E1.P4']['tab'], 'later')
        self.assertEqual((rows['alpha:A.E1.P2']['tab'], rows['alpha:A.E1.P2']['tab_why']), ('vendor', 'waits for beta:B.E1.P1'))
        self.assertEqual(rows['alpha:A.E1.P3']['tab'], 'daily')
        self.assertLess(rows['alpha:A.E1.P3']['pos'], rows['alpha:A.E1.P5']['pos'])      # the numbering follows the tabs
        code, log = self.run_(dependency_queue)
        self.assertEqual(code, 0, log)
        self.assertIn('Day to day 3, Vendors 3, Later 1', log)
        self.assertIn('data-tab="vendor"', self.page('dependency-queue.html'))

    def test_without_a_tabs_file_there_is_one_tab(self):
        _, tabs = self.rows()
        self.assertEqual([t['id'] for t in tabs], ['all'])
        self.assertEqual(self.run_(dependency_queue, '--tabs', os.path.join(self.tmp, 'none.md'))[0], 2)

    def test_the_prompts(self):
        self.run_(dependency_queue)
        prompts = self.prompts('dependency-queue.html')
        no_address = next(p for p in prompts if p.startswith('Session to resolve the dependency alpha:A.E1.P6'))
        self.assertIn('THIS DEPENDENCY HAS NO ADDRESS', no_address)
        coded = next(p for p in prompts if p.startswith('Step session: alpha:A.E1.P1'))   # resolved by coding a step
        self.assertIn('exec_queue.py', coded)
        self.assertNotIn('dependency_queue.py', coded)
        owner = next(p for p in prompts if p.startswith('Session to resolve the dependency beta:B.E1.P1'))
        self.assertIn('Next step, by the queue: Your action', owner)
        self.assertIn('It opens the way for other dependencies of the queue: #', owner)
        self.assertFalse(any(p.startswith('Session to resolve the dependency alpha:A.E1.P2') for p in prompts))

    def test_start_check_and_release(self):
        rows, _ = self.rows()
        stamp = rows['alpha:A.E1.P4']['stamp']
        code, log = self.run_(dependency_queue, '--start', 'alpha:A.E1.P4', stamp, TODAY)
        self.assertEqual(code, 0, log)
        self.assertIn('OPEN: alpha:A.E1.P4', log)
        self.assertIn('IN RESOLUTION: alpha:A.E1.P4', log)
        self.assertTrue(os.path.exists(self.lock('in-resolution', 'alpha:A.E1.P4')))
        self.assertEqual(self.run_(dependency_queue, '--start', 'alpha:A.E1.P4', stamp, TODAY)[0], 3)
        code, log = self.run_(dependency_queue, '--start', 'alpha:A.E1.P2', rows['alpha:A.E1.P2']['stamp'], TODAY)
        self.assertEqual(code, 1, log)
        self.assertIn('WAITS ANOTHER', log)
        code, log = self.run_(dependency_queue, '--start', 'alpha:A.E1.P5', 'x', TODAY)
        self.assertEqual(code, 1, log)
        self.assertIn('CHANGED', log)
        self.add('alpha', self.alpha, progress=self.progress + [('2026-03-20', 'A.E1.P4', 'resolved', 'plan B chosen', '-')])
        code, log = self.run_(dependency_queue, '--check', 'alpha:A.E1.P4', stamp)
        self.assertEqual(code, 0, log)
        self.assertIn('RESOLVED: alpha:A.E1.P4', log)
        self.assertIn('alpha:A.E1.P4 / ready to code', log)
        self.assertFalse(os.path.exists(self.lock('in-resolution', 'alpha:A.E1.P4')))   # resolved: the lock goes
        self.assertEqual(self.run_(dependency_queue, '--start', 'alpha:A.E1.P4', stamp, TODAY)[0], 1)
        self.assertIn('nothing to release', self.run_(dependency_queue, '--release', 'alpha:A.E1.P4')[1])

    def test_the_item_is_written_with_its_project(self):
        self.assertEqual(self.run_(dependency_queue, '--release', 'A.E1.P4')[0], 2)


class PanelDoors(Tools):
    def setUp(self):
        super().setUp()
        alpha, beta = flow_tree()
        self.add('alpha', alpha)
        self.add('beta', beta)
        self.write('milestones.md', milestones(milestone('M1', ['alpha:A.E1'], deadline='2026-04-10', slice_='50%')))

    def test_pages_come_with_the_panel_and_its_doors(self):
        code, log = self.run_(panel, '--pages', '--back-link', '../../map/index.html', '--back-label', 'Ecosystem map')
        self.assertEqual(code, 0, log)
        for name in ('board.html', 'exec-queue.html', 'decision-queue.html', 'dependency-queue.html'):
            self.assertTrue(os.path.isfile(os.path.join(self.out, 'panel', name)), name)
        page = self.page('index.html')
        for name in ('board.html', 'exec-queue.html', 'decision-queue.html', 'dependency-queue.html'):
            self.assertIn('class="door" href="%s"' % name, page)
        self.assertIn('<a href="../../map/index.html">&larr; Ecosystem map</a>', page)
        self.assertIn('<a class="proj" href="board.html#alpha">', page)
        self.assertIn('<details class="mline" id="m-M1">', page)
        self.assertIn('<a class="kpi ok" href="#sec-1">', page)
        self.assertNotIn('<script', page)
        self.assertIn('exec_queue.py', self.prompts('exec-queue.html')[0])       # each page copies its own tool

    def test_without_pages_the_panel_has_no_door(self):
        code, log = self.run_(panel)
        self.assertEqual(code, 0, log)
        page = self.page('index.html')
        self.assertNotIn('class="door"', page)
        self.assertNotIn('board.html', page)
        self.assertFalse(os.path.exists(os.path.join(self.out, 'panel', 'board.html')))
        self.assertIn('<div class="proj">', page)


class Events(Tools):
    """--events: every start, check and release appends one line to the case's event log; without it, nothing."""

    def setUp(self):
        super().setUp()
        self.alpha = (subject('A') + stage('A.E1', 'docs/a.md')
                      + step('A.E1.P1', [('commit', '-')], est='2')
                      + step('A.E1.P2', [('decision recorded', '-'), ('commit', '-')], est='1')
                      + step('A.E1.P3', [('commit', '-')], est='1', deps='A.E1.P2')
                      + step('A.E1.P4', [('commit', '-')], est='1'))
        self.progress = [('2026-03-10', 'A.E1.P4', 'impediment', 'the plan is not chosen', 'the owner decides the plan')]
        self.add('alpha', self.alpha, progress=self.progress)
        self.write('milestones.md', milestones(milestone('M1', ['alpha:A.E1'], deadline='2026-04-10')))
        self.log = os.path.join(self.tmp, '_EVAL', 'events.jsonl')

    def events(self):
        if not os.path.exists(self.log):
            return []
        with open(self.log, 'rb') as f:
            raw = f.read()
        raw.decode('ascii')
        return [json.loads(x) for x in raw.decode('ascii').splitlines()]

    def timeless(self, event):
        """The event's data without its minutes, which must be 0 or 1 (a run may cross a minute)."""
        data = dict(event['data'])
        self.assertIn(data.pop('minutes'), (0, 1))
        return data

    def test_without_the_option_nothing_is_recorded(self):
        stamp = self.portfolio().ordered()[0]['stamp']
        code, said = self.run_(exec_queue, '--start', 'alpha:A.E1.P1', stamp, TODAY)
        self.assertEqual(code, 0)
        self.assertNotIn('Session:', said)
        self.assertEqual(self.events(), [])
        self.assertNotIn('--events', self.prompts('exec-queue.html')[0] if self.prompts('exec-queue.html') else '')

    def test_the_copied_command_carries_the_log(self):
        self.run_(exec_queue, '--events', self.log)
        self.assertIn('--events %s' % os.path.abspath(self.log), self.prompts('exec-queue.html')[0])
        self.assertEqual(self.events(), [])                          # a generation records nothing

    def test_a_step_from_start_to_release(self):
        stamp = self.portfolio().ordered()[0]['stamp']
        said = self.run_(exec_queue, '--events', self.log, '--start', 'alpha:A.E1.P1', stamp, TODAY)[1]
        self.assertIn('Session: %s (--session' % self.events()[0]['session'], said)   # for what the session records
        self.run_(exec_queue, '--events', self.log, '--check', 'alpha:A.E1.P1', stamp, TODAY)
        self.run_(exec_queue, '--events', self.log, '--check', 'alpha:A.E1.P1', '0000000000', TODAY)
        self.run_(exec_queue, '--events', self.log, '--release', 'alpha:A.E1.P1')
        started, stable, changed, released = self.events()
        self.assertEqual([e['type'] for e in self.events()],
                         ['step.started', 'step.checked', 'step.checked', 'step.released'])
        self.assertEqual((started['project'], started['item'], started['tool']), ('alpha', 'A.E1.P1', 'exec_queue'))
        self.assertEqual(started['source'], 'data/alpha.md')
        self.assertEqual(started['data'], {'stamp': stamp, 'queue': TODAY, 'position': 1, 'estimate': [2, 2],
                                           'milestone': 'M1', 'critical': started['data']['critical'], 'unlocks': 0})
        self.assertRegex(started['session'], '^[0-9-]{10}T[0-9]{4}-alpha-A[.]E1[.]P1$')
        self.assertEqual({e['session'] for e in self.events()}, {started['session']})   # one session, from the lock
        self.assertEqual(stable['data'], {'answer': 'STABLE', 'new_progress': 0})
        self.assertEqual(changed['data'], {'answer': 'CHANGED', 'new_progress': 0, 'overtaken': False})
        self.assertEqual(self.timeless(released), {'done': False})

    def test_a_refused_start_records_nothing_and_a_done_step_is_released_by_the_generation(self):
        self.assertEqual(self.run_(exec_queue, '--events', self.log, '--start', 'alpha:A.E1.P1', 'x', TODAY)[0], 1)
        self.assertEqual(self.events(), [])
        stamp = self.portfolio().ordered()[0]['stamp']
        self.run_(exec_queue, '--events', self.log, '--start', 'alpha:A.E1.P1', stamp, TODAY)
        self.add('alpha', self.alpha.replace('| A.E1.P1.T1 | something checkable | commit | - |',
                                             '| A.E1.P1.T1 | something checkable | commit | c1 |'), progress=self.progress)
        self.run_(exec_queue, '--events', self.log)
        last = self.events()[-1]
        self.assertEqual((last['type'], self.timeless(last)), ('step.released', {'done': True, 'pruned': True}))
        self.assertEqual([e['type'] for e in self.events()],
                         ['step.started', 'step.rung_changed', 'step.done', 'step.released'])   # the tree's facts too
        self.assertEqual({e.get('session') for e in self.events()}, {last['session']})          # under the lock's session
        self.assertEqual(last['session'], self.events()[0]['session'])

    def test_a_decision_session(self):
        rows, _, _ = decision_queue.build(self.portfolio(decision_queue))
        stamp = rows[0]['stamp']
        self.run_(decision_queue, '--events', self.log, '--start', 'alpha', stamp, TODAY)
        self.run_(decision_queue, '--events', self.log, '--check', 'alpha')
        self.run_(decision_queue, '--events', self.log, '--release', 'alpha')
        started, checked, released = self.events()
        self.assertEqual([e['type'] for e in self.events()], ['decision.started', 'decision.checked', 'decision.released'])
        self.assertEqual(started['data'], {'stamp': stamp, 'queue': TODAY, 'position': 1, 'decisions': 1, 'waiting': 1,
                                           'critical': started['data']['critical']})
        self.assertNotIn('item', started)
        self.assertEqual(checked['data'], {'free': 1, 'linked': 0})
        self.assertEqual(self.timeless(released), {'free_left': 1})
        self.assertEqual(len({e['session'] for e in self.events()}), 1)

    def test_an_impediment_from_taken_to_resolved(self):
        rows, _ = dependency_queue.build(self.portfolio(dependency_queue))
        d = next(x for x in rows if x['item'] == 'A.E1.P4')
        self.run_(dependency_queue, '--events', self.log, '--start', 'alpha:A.E1.P4', d['stamp'], TODAY)
        self.run_(dependency_queue, '--events', self.log, '--check', 'alpha:A.E1.P4', d['stamp'])
        self.add('alpha', self.alpha, progress=self.progress + [('2026-03-20', 'A.E1.P4', 'resolved', 'plan B chosen', '-')])
        self.run_(dependency_queue, '--events', self.log, '--check', 'alpha:A.E1.P4', d['stamp'])
        self.run_(dependency_queue, '--events', self.log, '--release', 'alpha:A.E1.P4')
        kinds = [e['type'] for e in self.events()]
        self.assertEqual(kinds, ['impediment.taken', 'impediment.checked', 'impediment.resolved', 'impediment.checked',
                                 'impediment.released'])
        taken, checked, resolved, answered, released = self.events()
        self.assertEqual(taken['data'], {'stamp': d['stamp'], 'queue': TODAY, 'position': d['pos'], 'kind': 'decision',
                                         'tab': 'all', 'days_open': 10, 'holds': 0, 'critical': d['critical']})
        self.assertEqual(checked['data'], {'answer': 'OPEN', 'holds': 0})
        self.assertEqual((resolved['tool'], resolved['data']), ('check_tree', {'date': '2026-03-20', 'days_open': 10}))
        self.assertEqual(self.timeless(answered), {'answer': 'RESOLVED', 'days_open': 10, 'ready_now': 1})
        self.assertEqual(self.timeless(released), {'resolved': True, 'pruned': True})   # by the generation
        self.assertEqual(len({e['session'] for e in self.events()}), 1)

    def test_a_log_that_cannot_be_written_never_fails_the_tool(self):
        blocked = os.path.join(self.tmp, 'a-file')
        with open(blocked, 'w') as f:
            f.write('x')
        stamp = self.portfolio().ordered()[0]['stamp']
        code, log = self.run_(exec_queue, '--events', os.path.join(blocked, 'events.jsonl'), '--start', 'alpha:A.E1.P1',
                              stamp, TODAY)
        self.assertEqual(code, 0, log)
        self.assertIn('IN EXECUTION', log)
        self.assertIn('events: step.started not recorded', log)

    def test_the_checker_reads_the_log(self):
        stamp = self.portfolio().ordered()[0]['stamp']
        self.run_(exec_queue, '--events', self.log, '--start', 'alpha:A.E1.P1', stamp, TODAY)
        self.run_(exec_queue, '--events', self.log, '--release', 'alpha:A.E1.P1')
        code, out = run_tool(qc.event_log, ['check', self.log])
        self.assertEqual(code, 0, out)
        self.assertIn('2 event(s), 1 session(s), 0 wrong line(s)', out)


class Example(unittest.TestCase):
    def test_every_tool_on_the_example_in_isolated_mode(self):
        out = tempfile.mkdtemp(prefix='ek-queues-')
        try:
            expected = {'board.py': '3 project(s), 1/11 steps, 4 to decide',
                        'exec_queue.py': '2 free, 0 in execution, 2 waiting',
                        'decision_queue.py': '2 project(s) free with 2 decisions, 0 in decision, 0 wait another, 2 heirs',
                        'dependency_queue.py': 'Day to day 0, Vendors 1, Go-live 0; 1 step(s) held'}
            for tool, line in expected.items():
                r = subprocess.run([sys.executable, '-I', os.path.join(TOOL, tool), os.path.join(EXAMPLE, 'data'),
                                    '--out', out, '--today', '2026-03-20'], capture_output=True, text=True, cwd=out)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn(line, r.stdout)
            for name in os.listdir(os.path.join(out, 'panel')):
                path = os.path.join(out, 'panel', name)
                if os.path.isfile(path):
                    with open(path, 'rb') as f:
                        raw = f.read()
                    raw.decode('ascii')
                    self.assertNotIn(b'\r\n', raw, name)
        finally:
            shutil.rmtree(out, ignore_errors=True)


if __name__ == '__main__':
    unittest.main()
