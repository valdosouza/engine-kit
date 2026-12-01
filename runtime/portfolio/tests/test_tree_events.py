"""tree_events.py: the facts of the work read off the difference between two measures - the first
measure only writes the state, a rung climbed, a step done, an impediment opened and resolved, a
finding, a change request; a corrected typo and an adopted project record nothing; two measures at
once; the checker's --events and its --json."""

import json
import os
import subprocess
import sys
import time

from helpers import TODAY, TOOL, Scratch, project, run, stage, step, subject

import tree_events  # noqa: E402  (helpers put the tool folder on sys.path)


class Tree(Scratch):
    def setUp(self):
        super().setUp()
        self.log = os.path.join(self.tmp, '_EVAL', 'events.jsonl')
        self.state = os.path.join(self.tmp, '_EVAL', tree_events.STATE_FILE)
        self.tree = (subject('A') + stage('A.E1', 'docs/a.md')
                     + step('A.E1.P1', [('commit', '-'), ('unit test', '-')], est='2')
                     + step('A.E1.P2', [('commit', '-')], est='1-3'))
        self.progress = [('2026-03-10', 'A.E1.P1', 'started', 'the session opened the step', '-')]
        self.add('alpha', self.tree, progress=self.progress)

    def measure(self, *extra):
        return run([self.data, '--today', TODAY, '--events', self.log] + list(extra))

    def events(self):
        if not os.path.exists(self.log):
            return []
        with open(self.log, 'rb') as f:
            return [json.loads(x) for x in f.read().decode('ascii').splitlines()]

    def proved(self, tree=None):
        return (tree or self.tree).replace('| A.E1.P1.T1 | something checkable | commit | - |',
                                           '| A.E1.P1.T1 | something checkable | commit | c1 |')


class Compare(Tree):
    def test_the_first_measure_writes_the_state_and_no_event(self):
        code, out = self.measure()
        self.assertEqual(code, 0, out)
        self.assertIn('state was written for the first time', out)
        self.assertEqual(self.events(), [])
        with open(self.state, encoding='utf-8') as f:
            state = json.load(f)
        self.assertEqual(state['projects']['alpha']['steps']['A.E1.P1'], {'rung': 3, 'done': False})
        self.assertFalse(os.path.exists(os.path.join(self.tmp, '_EVAL', tree_events.LOCK_FILE)))
        code, out = self.measure()
        self.assertIn('events: 0 recorded from the trees', out)

    def test_a_rung_climbed_and_a_step_done(self):
        self.measure()
        self.add('alpha', self.proved(), progress=self.progress)
        self.measure()
        (climbed,) = self.events()
        self.assertEqual((climbed['type'], climbed['project'], climbed['item'], climbed['tool'], climbed['source']),
                         ('step.rung_changed', 'alpha', 'A.E1.P1', 'check_tree', 'data/alpha.md'))
        self.assertEqual(climbed['data'], {'from': 3, 'to': 4, 'to_name': 'code written'})
        self.assertNotIn('session', climbed)
        done = self.proved().replace('| A.E1.P1.T2 | something checkable | unit test | - |',
                                     '| A.E1.P1.T2 | something checkable | unit test | t1 |')
        self.add('alpha', done, progress=self.progress + [
            ('2026-03-12', 'A.E1.P1', 'impediment', 'the sandbox is down', 'the hosting vendor'),
            ('2026-03-13', 'A.E1.P1', 'resolved', 'it came back', '-'),
            ('2026-03-14', 'A.E1.P1.T2', 'finding', 'the endpoint needs a flag', '-'),
            ('2026-03-16', 'A.E1.P1', 'done', 'test and commit confirmed', '-')])
        self.measure()
        kinds = [e['type'] for e in self.events()[1:]]
        self.assertEqual(kinds, ['step.rung_changed', 'step.done', 'impediment.opened', 'impediment.resolved',
                                 'finding.recorded'])
        by = dict((e['type'], e) for e in self.events()[1:])
        self.assertEqual(by['step.done']['data'], {'estimate': [2, 2], 'real_days': 6, 'start': '2026-03-10',
                                                   'end': '2026-03-16', 'late': by['step.done']['data']['late'],
                                                   'impediments': 1, 'findings': 1})
        self.assertEqual(by['impediment.opened']['data'], {'date': '2026-03-12', 'holds': 0, 'no_address': False})
        self.assertEqual(by['impediment.resolved']['data'], {'date': '2026-03-13', 'days_open': 1})
        self.assertEqual((by['finding.recorded']['item'], by['finding.recorded']['data']),
                         ('A.E1.P1.T2', {'date': '2026-03-14', 'rung': 6}))
        self.measure()
        self.assertEqual(len(self.events()), 6)                       # nothing twice

    def test_an_open_impediment_counts_the_steps_it_holds(self):
        self.measure()
        self.add('alpha', self.tree, progress=self.progress + [
            ('2026-03-12', 'A.E1', 'impediment', 'handled elsewhere', 'their session')])
        self.measure()
        (opened,) = self.events()
        self.assertEqual((opened['item'], opened['data']), ('A.E1', {'date': '2026-03-12', 'holds': 2, 'no_address': True}))

    def test_a_change_request(self):
        self.measure()
        self.write('alpha.md', project('alpha', self.tree, progress=self.progress)
                   + '| CR-1 | a finding | docs/a.md | - | - |\n| CR-2 | another | docs/a.md | A#3 | v2 |\n')
        self.measure()
        self.assertEqual([(e['type'], e['data']) for e in self.events()],
                         [('change_request.opened', {'id': 'CR-1', 'decided': False}),
                          ('change_request.opened', {'id': 'CR-2', 'decided': True})])
        self.assertNotIn('item', self.events()[0])

    def test_a_corrected_text_and_an_adopted_project_record_nothing(self):
        self.add('alpha', self.tree, progress=self.progress + [
            ('2026-03-12', 'A.E1.P1', 'finding', 'the endpont needs a flag', '-')])
        self.measure()
        self.add('alpha', self.tree, progress=self.progress + [
            ('2026-03-12', 'A.E1.P1', 'finding', 'the endpoint needs a flag', '-')])
        self.add('beta', subject('B') + stage('B.E1', 'docs/b.md') + step('B.E1.P1', [('commit', 'c9')], est='1'),
                 progress=[('2026-03-11', 'B.E1.P1', 'finding', 'an old note', '-')])
        self.measure()
        self.assertEqual(self.events(), [])
        self.add('alpha', self.tree, progress=self.progress + [
            ('2026-03-12', 'A.E1.P1', 'finding', 'the endpoint needs a flag', '-'),
            ('2026-03-12', 'A.E1.P1', 'finding', 'a second one on the same day', '-')])
        self.measure()
        self.assertEqual([e['type'] for e in self.events()], ['finding.recorded'])

    def test_the_text_of_a_line_never_enters_the_log(self):
        self.measure()
        self.add('alpha', self.tree, progress=self.progress + [
            ('2026-03-12', 'A.E1.P1', 'impediment', 'SECRET-WORDING of the impediment', 'the owner decides')])
        self.measure()
        with open(self.log, encoding='ascii') as f:
            self.assertNotIn('SECRET-WORDING', f.read())


class Guard(Tree):
    def test_a_measure_that_finds_the_lock_records_nothing(self):
        self.measure()
        with open(self.state, encoding='utf-8') as f:
            before = f.read()
        lock = os.path.join(self.tmp, '_EVAL', tree_events.LOCK_FILE)
        with open(lock, 'w') as f:
            f.write('')
        self.add('alpha', self.proved(), progress=self.progress)
        code, out = self.measure()
        self.assertEqual(code, 0, out)
        self.assertIn('another measure is comparing the trees now', out)
        self.assertEqual(self.events(), [])
        with open(self.state, encoding='utf-8') as f:
            self.assertEqual(f.read(), before)
        old = time.time() - 2 * tree_events.STALE_SECONDS             # a measure that died holding it
        os.utime(lock, (old, old))
        self.measure()
        self.assertEqual([e['type'] for e in self.events()], ['step.rung_changed'])
        self.assertFalse(os.path.exists(lock))

    def test_json_stays_json_and_no_option_no_state(self):
        r = subprocess.run([sys.executable, '-I', os.path.join(TOOL, 'check_tree.py'), self.data, '--today', TODAY,
                            '--events', self.log, '--json'], capture_output=True, text=True, cwd=self.tmp)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('alpha', json.loads(r.stdout)['projects'])          # the note went to stderr
        self.assertIn('events:', r.stderr)
        self.assertTrue(os.path.exists(self.state))
        code, out = run([self.data, '--today', TODAY])
        self.assertNotIn('events:', out)

    def test_a_log_that_cannot_be_written_never_fails_the_measure(self):
        blocked = os.path.join(self.tmp, 'a-file')
        with open(blocked, 'w') as f:
            f.write('x')
        code, out = run([self.data, '--today', TODAY, '--events', os.path.join(blocked, 'events.jsonl')])
        self.assertEqual(code, 0, out)
        self.assertIn('the tree was not compared', out)
        self.assertIn('0 error(s)', out)


if __name__ == '__main__':
    import unittest
    unittest.main()
