"""panel.py and decision_view.py: the day-queue order and contents (blockers with the days they
unlock, release words, human proofs and pending proofs, round questions in order, alerts and
sessions outside the rules), the decision view's buckets, the registered-only projects, the
sprint-turn measure written and read back, the self-contained HTML, and the example."""

import contextlib
import io
import json
import os
import re
import subprocess
import sys
import unittest

from helpers import EXAMPLE, TOOL, Scratch, milestone, milestones, stage, step, subject

import panel  # noqa: E402  (helpers put the tool folder on sys.path)

PANEL = os.path.join(TOOL, 'panel.py')
SECTIONS = ['## 1. Blockers the owner resolves', '## 2. Release words pending', '## 3. Human proofs',
            '## 4. Round questions', '## 5. Alerts', '## 6. Sessions outside the rules']


def run_panel(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        try:
            code = panel.main(argv)
        except SystemExit as exc:
            code = exc.code
    return code, buf.getvalue()


def section(text, number):
    """The body of the day queue's section `number` (up to the next "## ")."""
    m = re.search(r'^## %d\. .*?$(.*?)(?=^## |\Z)' % number, text, re.M | re.S)
    return m.group(1) if m else ''


class PanelCase(Scratch):
    def setUp(self):
        super().setUp()
        self.out = os.path.join(self.tmp, 'gov')

    def generate(self, *extra, today='2026-03-20'):
        code, log = run_panel([self.data, '--out', self.out, '--today', today] + list(extra))
        self.assertIn(code, (0, 1), log)
        return code, log

    def read(self, *parts):
        with open(os.path.join(self.out, *parts), encoding='utf-8') as f:
            return f.read()


class Portfolio(PanelCase):
    """alpha: an owner blocker that holds two steps, a third-party blocker, a ready step that
    waits only for a walk-through, a done step with a pending customer check and a release word,
    two questions of different weight; beta: a ready step on an amber milestone, silent."""

    def setUp(self):
        super().setUp()
        tree = (subject('A') + stage('A.E1', 'docs/a.md')
                + step('A.E1.P1', [('commit', 'c1'), ('unit test', '-')], est='2')
                + step('A.E1.P2', [('commit', '-')], est='3', deps='A.E1.P1')
                + step('A.E1.P3', [('commit', 'c3'), ('owner walk-through', '-')], est='2')
                + step('A.E1.P4', [('commit', 'c4'), ('unit test', 't4'), ('customer check', '-'), ('published', '-')],
                       est=None)
                + step('A.E1.P5', [('commit', '-')], est='1')
                + subject('B') + stage('B.E1')
                + step('B.E1.P1', [('decision recorded', '-'), ('commit', '-')], est='4')
                + step('B.E1.P2', [('decision recorded', '-')], est='1')
                + step('B.E1.P3', [('commit', '-')], est='2', deps='B.E1.P1'))
        progress = [('2026-03-10', 'A.E1.P1', 'impediment', 'the vendor contract is unsigned', 'the owner signs it'),
                    ('2026-03-11', 'A.E1.P5', 'impediment', 'the staging host is down', 'the hosting vendor'),
                    ('2026-03-01', 'A.E1.P3', 'started', 'front opened it', '-')]
        questions = [('B-Q2', 'Which report first?', 'prompts/front.md 2', 'B.E1.P2', '-', 'decision'),
                     ('B-Q1', 'Which payment provider?', 'prompts/front.md 1', 'B.E1.P1', '-', 'structural')]
        self.add('alpha', tree, progress=progress, questions=questions)
        self.add('beta', subject('C') + stage('C.E1', 'docs/c.md') + step('C.E1.P1', [('commit', '-')], est='2'),
                 updated='2026-01-05 - old session')
        self.write('milestones.md', milestones(
            milestone('M1', ['alpha:A.E1', 'alpha:B.E1'], slice_='50%'),
            milestone('M2', ['beta:C.E1'], slice_='10%')))
        self.notes = self.write('notes.md', '# Notes\n\n**Scope**: method\n\n'
                                '2026-03-19 / s-1 / alpha A / done: x / pending: the vendor / resume: A.E1.P1\n'
                                '2026-03-19 / s-gov / governance day queue / done: queue / pending: - / resume: -\n',
                                folder=self.tmp)

    def queue(self, *extra):
        self.generate('--notes', self.notes, *extra)
        return self.read('DAY-QUEUE.md')

    def test_sections_come_in_the_order_of_the_rhythm(self):
        q = self.queue()
        positions = [q.find(s) for s in SECTIONS]
        self.assertTrue(all(p >= 0 for p in positions), positions)
        self.assertEqual(positions, sorted(positions))

    def test_blockers_first_with_the_days_they_unlock(self):
        s1 = section(self.queue(), 1)
        self.assertIn('1. [M1] `alpha:A.E1.P1` - since 2026-03-10: the vendor contract is unsigned', s1)
        self.assertIn('**resolves**: the owner signs it / unlocks up to 2 step(s), 5 days', s1)
        third = s1.split('Waiting on third parties (1):')[1]
        self.assertIn('`alpha:A.E1.P5` - the staging host is down / resolves: the hosting vendor / 1 day', third)
        self.assertNotIn('A.E1.P5', s1.split('Waiting on third parties')[0])

    def test_owner_words_decide_who_resolves(self):
        s1 = section(self.queue('--owner', 'owner,vendor'), 1)
        self.assertNotIn('Waiting on third parties', s1)
        self.assertIn('`alpha:A.E1.P5`', s1)

    def test_a_resolved_line_closes_the_blocker(self):
        self.add('alpha', subject('A') + stage('A.E1', 'docs/a.md') + step('A.E1.P1', [('commit', '-')]),
                 progress=[('2026-03-10', 'A.E1.P1', 'impediment', 'down', 'the owner'),
                           ('2026-03-12', 'A.E1.P1', 'resolved', 'up again', '-')])
        os.remove(os.path.join(self.data, 'milestones.md'))
        s1 = section(self.queue(), 1)
        self.assertIn('- none', s1)

    def test_release_words(self):
        s2 = section(self.queue(), 2)
        self.assertIn('`alpha:A.E1.P4` [M1]: something checkable (another proof of the step is still missing)', s2)

    def test_human_proofs_with_pending_proofs(self):
        s3 = section(self.queue(), 3)
        self.assertIn('[M1] `alpha:A.E1.P3` - owner walk-through', s3)
        self.assertIn('[M1] `alpha:A.E1.P4` (done; pending proof) - customer check', s3)
        self.assertLess(s3.find('A.E1.P3'), s3.find('A.E1.P4'))       # the open one first

    def test_round_questions_by_days_unlocked_per_minute(self):
        s4 = section(self.queue(), 4)
        self.assertIn('1. [M1] **B-Q1** (alpha) - Which payment provider? / unlocks up to 2 step(s), 6 days '
                      '(0.40 per minute) / where: prompts/front.md 1', s4)
        self.assertIn('2. [M1] **B-Q2** (alpha)', s4)
        self.assertIn('0.07 per minute', s4)
        self.assertIn("answered in its project's session", s4)

    def test_stock_trigger_and_lights(self):
        q = self.queue()
        self.assertIn('**Decision round - milestone M1: coverage 0.27 sprint, below 1', section(q, 4))
        s5 = section(q, 5)
        self.assertIn('M1 RED: coverage 0.27 sprint', s5)
        self.assertIn('M2 AMBER: coverage 1.33 sprint', s5)

    def test_silent_project_and_late_step(self):
        s5 = section(self.queue(), 5)
        self.assertIn('beta: silent for', s5)
        self.assertIn('1 late step(s) (estimate passed): alpha: A.E1.P3', s5)
        self.assertNotIn('alpha: silent', s5)            # its note of 2026-03-19 counts

    def test_sessions_outside_the_rules(self):
        sessions = self.write('sessions.json', json.dumps({
            'folders': {'alpha': '/w/alpha', 'beta': '/w/beta', 'governance': '/w/gov'},
            'sessions': [
                {'id': 's1', 'title': 'alpha one', 'folder': '/w/alpha', 'subject': 'alpha:A'},
                {'id': 's2', 'title': 'alpha two', 'folder': '/w/alpha/src', 'subject': 'Alpha:A'},
                {'id': 's3', 'title': 'both', 'folder': '/w/beta', 'projects': ['alpha', 'beta']},
                {'id': 's4', 'title': 'gov', 'folder': '/w/gov'}]}), folder=self.tmp)
        s6 = section(self.queue('--sessions', sessions), 6)
        self.assertIn('both: one session in 2 projects (alpha, beta) - one code session per project', s6)
        self.assertIn('both: a session of alpha outside its folder (/w/beta; expected /w/alpha)', s6)
        self.assertIn('alpha: 3 sessions (alpha one, alpha two, both) - one code session per project', s6)
        self.assertIn('subject alpha:A: 2 sessions (alpha one, alpha two) - one session per subject', s6)
        self.assertNotIn('beta: 2 sessions', s6)
        self.assertNotIn('gov', s6)

    def test_without_a_sessions_file_the_sessions_are_not_checked(self):
        self.assertIn('no sessions file: not checked', section(self.queue(), 6))

    def test_two_currencies_on_the_card(self):
        self.queue()
        page = self.read('panel', 'index.html')
        # M1 waits for two questions (B-Q1, B-Q2) and one blocker the owner resolves (A.E1.P1)
        self.assertIn('3 decision(s) x 15 min = 0.8 h', page)
        self.assertIn('slice capacity until the deadline', page)

    def test_generated_markdown_has_the_generated_line_and_no_scope(self):
        self.queue()
        for parts in (('DAY-QUEUE.md',), ('panel', 'decisions', 'alpha.md'), ('panel', 'decisions', 'INDEX.md')):
            lines = self.read(*parts).splitlines()
            self.assertTrue(lines[0].startswith('# '), parts)
            self.assertEqual(lines[2], '**Generated**: 2026-03-20 by runtime/portfolio/panel.py - do not edit', parts)
            self.assertNotIn('**Scope**', self.read(*parts))


class DecisionView(PanelCase):
    def setUp(self):
        super().setUp()
        tree = (subject('G') + stage('G.E1', 'docs/g.md')
                + step('G.E1.P1', [('decision recorded', '-'), ('commit', '-')])
                + step('G.E1.P2', [('commit', '-'), ('unit test', '-')])
                + step('G.E1.P3', [('commit', 'c3'), ('external acceptance (staging)', '-')])
                + step('G.E1.P4', [('document', 'd4'), ('customer check', '-')])
                + step('G.E1.P5', [('commit', 'c5'), ('unit test', 't5')], est=None)
                + step('G.E1.P6', [('commit', 'c6'), ('suite', 's6'), ('owner walk-through', '-')], est=None))
        self.add('gamma', tree, questions=[
            ('G-Q1', 'Which currency?', 'prompts/front.md', 'G.E1.P1', '2026-04-01', 'decision'),
            ('G-Q2', 'Should we cache?', 'prompts/front.md', '-', '-', 'optimisation')])
        self.write('_registered.md', '# Registered projects\n\n**Scope**: method\n\n'
                   '| Project | Product | Registered on | What starts it |\n|---|---|---|---|\n'
                   '| delta-tools | fictional | 2026-03-01 | the owner says so |\n')
        self.generate()
        self.view = self.read('panel', 'decisions', 'gamma.md')

    def bucket(self, n):
        return section(self.view, n)

    def test_the_four_buckets(self):
        self.assertIn('`G.E1.P1` Step G.E1.P1', self.bucket(1))
        self.assertIn('**G-Q1** - deadline 2026-04-01: Which currency?', self.bucket(1))
        self.assertIn('decision missing (`G.E1.P1.T1`)', self.bucket(1))
        self.assertIn('`G.E1.P2` Step G.E1.P2 - 2 days - ready to start', self.bucket(2))
        self.assertIn('`G.E1.P3` Step G.E1.P3 - missing: external acceptance (staging)', self.bucket(3))
        self.assertIn('`G.E1.P4` Step G.E1.P4 - missing: customer check - ready to start', self.bucket(4))

    def test_done_is_hidden_and_counted(self):
        for n in (1, 2, 3, 4):
            self.assertNotIn('G.E1.P5', self.bucket(n))
            self.assertNotIn('G.E1.P6', self.bucket(n))
        self.assertIn('**Done** (test and commit confirmed, or every proof): 2', self.bucket(5))
        self.assertIn('**Done with a pending proof** (1; it never holds the step): `G.E1.P6` (owner walk-through)',
                      self.bucket(5))
        self.assertIn('1 step(s) wait for a decision / 1 have the decision taken', self.view)

    def test_questions_holding_no_open_step(self):
        self.assertIn('- **G-Q2** (optimisation): Should we cache?', self.bucket(1))

    def test_index_lists_the_counts_and_the_registered_only_projects(self):
        index = self.read('panel', 'decisions', 'INDEX.md')
        self.assertIn('| [gamma](gamma.md) | 1 | 1 | 1 | 1 | 2 | 6 | 1 |', index)
        self.assertIn('## Registered, no tree yet', index)
        self.assertIn('| delta-tools | fictional | 2026-03-01 | the owner says so |', index)
        self.assertFalse(os.path.exists(os.path.join(self.out, 'panel', 'decisions', '_registered.md')))


class SprintTurn(PanelCase):
    def tree(self, p1_test):
        return (subject('S') + stage('S.E1', 'docs/s.md')
                + step('S.E1.P1', [('commit', 'c1'), ('unit test', p1_test)], est='2')
                + step('S.E1.P2', [('decision recorded', '-'), ('commit', '-')], est='3'))

    def setUp(self):
        super().setUp()
        self.add('sigma', self.tree('-'))
        self.write('milestones.md', milestones(milestone('M1', ['sigma:S.E1'], slice_='40%')))
        self.start = os.path.join(self.tmp, 'sprint-start.json')
        self.generate('--write-sprint-start', self.start, today='2026-03-16')

    def test_the_measure_is_written(self):
        with open(self.start, encoding='utf-8') as f:
            m = json.load(f)
        self.assertEqual(m['format'], 1)
        self.assertEqual(m['today'], '2026-03-16')
        self.assertEqual(m['milestones'][0]['id'], 'M1')
        self.assertEqual(m['milestones'][0]['summary'], {'done': 0, 'total': 2})
        self.assertEqual(m['milestones'][0]['to_decide_days'], [3, 3])
        s1 = m['projects']['sigma']['steps']['S.E1.P1']
        self.assertTrue(s1['ready'])
        self.assertFalse(s1['done'])
        with open(self.start, 'rb') as f:
            raw = f.read()
        self.assertNotIn(b'\r\n', raw)

    def test_read_back_planned_vs_done(self):
        # during the sprint: the test is recorded, the decision is taken
        self.add('sigma', self.tree('t1').replace('| decision recorded | - |', '| decision recorded | D-7 |'),
                 progress=[('2026-03-17', 'S.E1.P1', 'started', 'front', '-'),
                           ('2026-03-18', 'S.E1.P1', 'done', 'test and commit', '-')])
        sprint = self.write('sprint.md', '# Sprint 4\n\n**Scope**: method\n**Sprint**: 4\n**Start**: 2026-03-16\n'
                            '**Turn**: 2026-03-23\n\n## 4. Batch\n\n| Milestone | Project | Step | Estimate | Note |\n'
                            '|---|---|---|---|---|\n| M1 | sigma | S.E1.P1 | 2 | - |\n| M1 | sigma | S.E1.P9 | 1 | - |\n',
                            folder=self.tmp)
        self.generate('--sprint-start', self.start, '--sprint', sprint)
        page = self.read('panel', 'index.html')
        self.assertIn('Sprint 4 / 2026-03-16 to 2026-03-23 / day 5 of 7', page)
        self.assertIn('<td>done on 2026-03-18</td>', page)
        self.assertIn('<td>not in the tree</td>', page)
        self.assertIn('Ready at the turn: 1 of 1 done', page)
        # M1: done +1, to decide -1 (3 days decided)
        self.assertRegex(page, r'<td>M1</td><td class="num r">\+1</td><td class="num r">[+-]\d+</td>'
                               r'<td class="num r">-1</td><td class="num r">3.0</td>')
        self.assertIn('Sprint 4, day 5 of 7, turn on 2026-03-23.', self.read('DAY-QUEUE.md'))

    def test_the_turn_comes_from_the_usage_when_there_is_no_sprint_file(self):
        usage = self.write('usage.json', json.dumps({'weekly': {'used_pct': 30, 'renews_at': '2026-03-23T09:00:00Z'}}),
                           folder=self.tmp)
        self.generate('--usage', usage)
        q = self.read('DAY-QUEUE.md')
        self.assertIn('day 5 of 7, turn on 2026-03-23', q)
        self.assertIn('**Plan**: weekly 30% used (renews 2026-03-23T09:00:00Z).', q)


class Html(PanelCase):
    def test_self_contained_light_and_dark(self):
        self.add('alpha', subject('A') + stage('A.E1', 'docs/a.md') + step('A.E1.P1', [('commit', '-')]))
        self.generate()
        page = self.read('panel', 'index.html')
        self.assertTrue(page.startswith('<!doctype html>'))
        self.assertNotRegex(page, r'(?i)https?://|//[a-z0-9.-]+\.[a-z]{2,}/|<link|<script|src=|@import|url\(')
        self.assertIn('@media (prefers-color-scheme: dark)', page)
        self.assertIn('<title>Portfolio panel</title>', page)
        page.encode('ascii')


class Attach(unittest.TestCase):
    def panel_with(self, sessions):
        class Opts:
            owner = 'owner'
            minutes_per_decision = 15.0
            owner_hours = 21.0
        d = {'today': '2026-03-20', 'capacity': 15.0, 'portfolio_velocity': {'factor': None}, 'projects': {},
             'milestones': [], 'alerts': [], 'errors': []}
        return panel.Panel(d, Opts(), sessions=sessions)

    def test_the_deepest_project_folder_wins_and_shared_folders_attach_all(self):
        p = self.panel_with({'folders': {'mono': '/w', 'web': '/w/web', 'api': '/w/api', 'api2': '/w/api/'}})
        self.assertEqual(p.attached({'folder': '/w/web/src'}), ['web'])
        self.assertEqual(p.attached({'folder': '/w/other'}), ['mono'])
        self.assertEqual(sorted(p.attached({'folder': '/W/API'})), ['api', 'api2'])
        self.assertEqual(p.attached({'folder': '/elsewhere'}), [])
        self.assertEqual(p.attached({'folder': '/w/web', 'projects': ['api']}), ['api'])
        q = self.panel_with({'folders': {'web': 'C:/Work/Web/'}})
        self.assertEqual(q.attached({'folder': 'c:\\work\\web\\src'}), ['web'])


class Cli(PanelCase):
    def test_usage_errors_exit_2(self):
        self.assertEqual(run_panel([self.data, '--out', self.out, '--today', '2026-13-01'])[0], 2)
        self.assertEqual(run_panel([os.path.join(self.tmp, 'nope'), '--out', self.out])[0], 2)
        self.assertEqual(run_panel([self.data, '--out', self.out, '--usage', os.path.join(self.tmp, 'x.json')])[0], 2)
        self.assertEqual(run_panel([self.data, '--out', self.out, '--capacity', '0'])[0], 2)

    def test_format_errors_exit_1_and_still_reach_the_panel(self):
        self.add('alpha', subject('A') + stage('A.E1', 'docs/a.md') + step('A.E1.P1', [('commit', '-')], est=None))
        code, _ = self.generate()
        self.assertEqual(code, 1)
        self.assertIn('without Estimate', self.read('panel', 'index.html'))


class Example(unittest.TestCase):
    def test_the_example_in_isolated_mode(self):
        import shutil
        import tempfile
        out = tempfile.mkdtemp(prefix='ek-panel-')
        try:
            r = subprocess.run(
                [sys.executable, '-I', PANEL, os.path.join(EXAMPLE, 'data'), '--out', out, '--today', '2026-03-20',
                 '--notes', os.path.join(EXAMPLE, 'notes.md'), '--usage', os.path.join(EXAMPLE, 'usage.json'),
                 '--sessions', os.path.join(EXAMPLE, 'sessions.json'), '--sprint', os.path.join(EXAMPLE, 'sprint.md'),
                 '--sprint-start', os.path.join(EXAMPLE, 'sprint-start.json')],
                capture_output=True, text=True, cwd=out)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            with open(os.path.join(out, 'DAY-QUEUE.md'), encoding='utf-8') as f:
                q = f.read()
            self.assertIn('Sprint 3, day 5 of 7', q)
            self.assertIn('`orders-sync:SYNC.E1.P1` - the staging queue is down', q)
            self.assertIn('`acme-api:ORD.E1.P1` [M1]: the endpoint is deployed', q)
            self.assertIn('1. [M1, D1] **AUTH-Q1** (acme-api)', q)
            self.assertIn('acme-web: silent for 36 days', q)
            self.assertEqual(len(section(q, 6).strip().splitlines()), 4)
            for name in ('acme-api.md', 'acme-web.md', 'orders-sync.md', 'INDEX.md'):
                self.assertTrue(os.path.isfile(os.path.join(out, 'panel', 'decisions', name)), name)
            for root, _, files in os.walk(out):
                for name in files:
                    with open(os.path.join(root, name), 'rb') as f:
                        raw = f.read()
                    raw.decode('ascii')
                    self.assertNotIn(b'\r\n', raw, name)
        finally:
            shutil.rmtree(out, ignore_errors=True)

    def test_the_example_inputs_are_valid_json(self):
        for name in ('usage.json', 'sessions.json', 'sprint-start.json'):
            with open(os.path.join(EXAMPLE, name), encoding='utf-8') as f:
                json.load(f)


if __name__ == '__main__':
    unittest.main()
