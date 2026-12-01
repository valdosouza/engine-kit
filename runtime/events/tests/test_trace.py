"""trace.py: one trace line per closed session, added up from the event log - which lines make a session
(its id, a closing or another line joined by project and day), what each field is taken from, what is
left out and named, the corrected line, the second run, --redo and --dry-run."""

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.dirname(HERE)
if TOOL not in sys.path:
    sys.path.insert(0, TOOL)

import events  # noqa: E402
import trace  # noqa: E402

S1 = '2026-03-20T1042-acme-api-ORD.E2.P3'


def run(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        try:
            code = trace.main(argv)
        except SystemExit as exc:
            code = exc.code
    return code, buf.getvalue()


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='ek-trace-')
        self.log = os.path.join(self.tmp, '_EVAL', 'events.jsonl')
        self.out = os.path.join(self.tmp, '_EVAL', 'traces.jsonl')

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def emit(self, what, at, session=S1, project='acme-api', item='ORD.E2.P3', source=None, **data):
        events.emit(self.log, what, session=session, project=project, item=item, data=data, source=source,
                    at='2026-03-%s:00' % at, tool='test')

    def traces(self):
        if not os.path.exists(self.out):
            return []
        with open(self.out, 'rb') as f:
            raw = f.read()
        self.assertNotIn(bytes([13]), raw)
        return [json.loads(x) for x in raw.decode('ascii').splitlines()]

    def close(self, at='20T17:30', session=S1, item='ORD-101', **data):
        told = {'checks': {'scope': 'ok', 'decisions': 'ok', 'test-gate': 'findings', 'memory': 'skipped',
                           'registries': 'not configured'}, 'fix': 0, 'warn': 1, 'exit': 0, 'level': 2, 'mode': 'warn'}
        told.update(data)
        self.emit('session.closed', at, session=session, item=item, **told)

    def whole_session(self):
        self.emit('step.started', '20T10:42', source='data/acme-api.md', stamp='9f2c41d0aa', position=1)
        self.emit('card.read', '20T11:00', reading=1, findings=2, fix=2, accepted=2, minutes=9, tokens=180000)
        self.emit('go.given', '20T11:30', mode='card', presented=2)
        self.emit('gate.scored', '20T15:00', gate='socratic', score=0.68, threshold=0.7, passed=False, **{'pass': 1})
        self.emit('gate.scored', '20T15:40', gate='socratic', score=0.78, passed=True, **{'pass': 2})
        self.emit('gate.scored', '20T16:10', gate='adversarial', score=0.74, passed=True, high=0, **{'pass': 1})
        self.emit('suite.ran', '20T16:30', status='passed', found=40, passed=40)
        self.emit('step.released', '20T17:20', done=True, minutes=398)
        self.close(outcome='delivered', kind='bug')


class OneSession(Case):
    def test_the_lines_of_a_session_add_up_to_one_trace(self):
        self.whole_session()
        code, out = run([self.log, '--variant', 'baseline'])
        self.assertEqual(code, 0, out)
        (t,) = self.traces()
        self.assertEqual(list(t), ['trace', 'session', 'date', 'project', 'task', 'kind', 'variant', 'harness', 'outcome',
                                   'checks', 'gates', 'rework', 'cost', 'lines', 'sources'])
        self.assertEqual((t['trace'], t['session'], t['date'], t['project'], t['task']),
                         (1, S1, '2026-03-20', 'acme-api', 'ORD-101'))
        self.assertEqual((t['kind'], t['variant'], t['outcome']), ('bug', 'baseline', 'delivered'))
        self.assertTrue(t['harness'].startswith('kit '))
        self.assertEqual(t['checks'], {'decisions': True, 'scope': True, 'test-gate': False})   # what did not run is left out
        self.assertEqual(t['gates'], {'g1_first': 0.68, 'g2_first': 0.74, 'g2_high': 0})         # the first pass, never the re-score
        self.assertEqual(t['rework'], 2)                                # one failed pass + one return to the go gate
        self.assertEqual(t['cost'], {'minutes': 398})
        self.assertEqual((t['lines'], t['sources']), (9, ['events.jsonl', 'data/acme-api.md']))
        self.assertIn('%s: 9 line(s) - absent: corrections, cost.tokens' % S1, out)
        self.assertIn('traces: 1 written, 0 already there, 0 session(s) with no closing, 0 line(s) in no session, '
                      '0 wrong line(s) skipped', out)

    def test_what_no_line_carries_is_left_out_and_named(self):
        self.emit('step.started', '20T10:42')
        self.close()
        code, out = run([self.log])
        (t,) = self.traces()
        for key in ('kind', 'variant', 'outcome', 'gates', 'rework', 'corrections', 'cost'):
            self.assertNotIn(key, t)
        self.assertIn('absent: kind, variant, outcome, gates, rework, corrections, cost', out)

    def test_a_session_with_no_closing_is_not_traced(self):
        self.emit('step.started', '20T10:42')
        self.emit('step.released', '20T12:00', done=False, minutes=78)
        code, out = run([self.log])
        self.assertEqual(code, 0, out)
        self.assertEqual(self.traces(), [])
        self.assertIn('0 written, 0 already there, 1 session(s) with no closing', out)

    def test_the_second_run_writes_nothing_and_redo_supersedes(self):
        self.whole_session()
        run([self.log])
        code, out = run([self.log])
        self.assertIn('0 written, 1 already there', out)
        self.assertEqual(len(self.traces()), 1)
        code, out = run([self.log, '--redo', '--variant', 'C-3'])
        first, second = self.traces()
        self.assertNotIn('supersedes', first)
        self.assertEqual((second['supersedes'], second['variant']), (True, 'C-3'))

    def test_a_late_line_is_not_a_trace_of_the_session(self):
        self.whole_session()
        os.makedirs(os.path.dirname(self.out), exist_ok=True)
        with open(self.out, 'w', encoding='ascii', newline='') as f:
            f.write(json.dumps({'trace': 1, 'late': 'escaped', 'session': S1, 'date': '2026-04-20', 'value': 0}) + chr(10))
        run([self.log])
        self.assertEqual(len(self.traces()), 2)

    def test_dry_run_prints_and_writes_nothing(self):
        self.whole_session()
        code, out = run([self.log, '--dry-run'])
        self.assertEqual(code, 0, out)
        self.assertFalse(os.path.exists(self.out))
        self.assertEqual(json.loads(out.splitlines()[0])['session'], S1)
        self.assertIn('1 would be written', out)

    def test_only_the_sessions_asked_for(self):
        self.whole_session()
        self.emit('decision.started', '21T09:00', session='s2', item=None)
        self.close('21T10:00', session='s2', item=None)
        code, out = run([self.log, '--session', 's2', '--session', 'nobody'])
        self.assertEqual([t['session'] for t in self.traces()], ['s2'])
        self.assertIn('nobody: no line of the log carries this session', out)


class Fields(Case):
    def test_a_gate_whose_first_line_is_not_the_first_pass_has_no_first_score(self):
        self.emit('gate.scored', '20T15:00', gate='socratic', score=0.9, passed=True, delta=True, **{'pass': 1})
        self.emit('gate.scored', '20T15:10', gate='socratic', score=0.8, passed=True, **{'pass': 2})
        self.emit('gate.scored', '20T15:20', gate='adversarial', score=0.6, passed=False, high=1)   # no pass number: the first
        self.close()
        run([self.log])
        (t,) = self.traces()
        self.assertEqual(t['gates'], {'g2_first': 0.6, 'g2_high': 1})
        self.assertEqual(t['rework'], 1)

    def test_rework_is_zero_when_the_gates_passed_at_once(self):
        self.emit('go.given', '20T11:30', mode='plan', presented=1)
        self.emit('gate.scored', '20T15:00', gate='walk', passed=True)
        self.close()
        run([self.log])
        self.assertEqual(self.traces()[0]['rework'], 0)

    def test_minutes_are_the_sessions_own_release(self):
        self.emit('step.released', '20T12:00', done=True, minutes=90, pruned=True)     # found done by a later generation
        self.close()
        run([self.log])
        self.assertNotIn('cost', self.traces()[0])

    def test_the_task_is_the_step_when_the_closing_names_no_work_item(self):
        self.emit('impediment.taken', '20T10:00', item='ORD.E2.P4')
        self.close(item=None)
        run([self.log])
        self.assertEqual(self.traces()[0]['task'], 'ORD.E2.P4')

    def test_a_corrected_line_replaces_the_one_it_corrects(self):
        self.emit('gate.scored', '20T15:00', gate='socratic', score=0.86, passed=True, **{'pass': 1})
        self.emit('gate.scored', '20T15:05', gate='socratic', score=0.68, passed=False, supersedes=True, **{'pass': 1})
        self.emit('gate.scored', '20T15:30', gate='adversarial', score=0.8, passed=True, **{'pass': 1})
        self.close()
        run([self.log])
        (t,) = self.traces()
        self.assertEqual((t['gates'], t['rework'], t['lines']), ({'g1_first': 0.68, 'g2_first': 0.8}, 1, 3))

    def test_a_wrong_line_is_skipped_and_counted(self):
        self.whole_session()
        with open(self.log, 'a', encoding='utf-8', newline='') as f:
            f.write('not json' + chr(10))
        code, out = run([self.log])
        self.assertEqual(code, 0, out)
        self.assertIn('1 wrong line(s) skipped', out)
        self.assertEqual(len(self.traces()), 1)


class Joined(Case):
    def test_a_closing_with_no_id_joins_the_open_session_of_its_project(self):
        self.emit('step.started', '20T10:42')
        self.emit('step.released', '20T17:20', done=True, minutes=398)
        self.close('20T17:30', session=None)
        self.close('20T17:45', session=None, outcome='delivered')       # the close script run again: the last one counts
        code, out = run([self.log])
        (t,) = self.traces()
        self.assertEqual((t['session'], t['outcome'], t['lines'], t['joined']), (S1, 'delivered', 4, 2))

    def test_a_closing_of_another_work_item_is_another_session(self):
        self.emit('step.started', '20T10:42')
        self.close('20T12:00', session=None, item='ORD-101')
        self.close('20T17:00', session=None, item='ORD-102')
        run([self.log])
        self.assertEqual([(t['session'], t['task']) for t in self.traces()],
                         [(S1, 'ORD-101'), ('2026-03-20T1700-acme-api-ORD-102', 'ORD-102')])

    def test_a_closing_alone_is_a_session_of_its_own_and_takes_the_lines_of_its_day(self):
        self.emit('go.given', '20T11:30', session=None, mode='plan', presented=1)
        self.emit('gate.scored', '20T15:00', session=None, gate='socratic', score=0.75, passed=True, **{'pass': 1})
        self.emit('go.given', '19T11:30', session=None, mode='plan')                    # another day: in no session
        self.emit('gate.scored', '20T15:00', session=None, project='other', gate='walk')  # another project
        self.close('20T17:30', session=None)
        code, out = run([self.log])
        (t,) = self.traces()
        self.assertEqual((t['session'], t['lines'], t['joined']), ('2026-03-20T1730-acme-api-ORD-101', 3, 3))
        self.assertEqual((t['gates'], t['rework']), ({'g1_first': 0.75}, 0))
        self.assertIn('2 line(s) in no session', out)

    def test_two_sessions_that_could_take_a_line_take_none_unless_the_item_tells(self):
        self.emit('step.started', '20T09:00', session='a', item='ORD.E2.P3')
        self.close('20T12:00', session='a')
        self.emit('step.started', '20T13:00', session='b', item='ORD.E2.P4')
        self.close('20T17:00', session='b', item='ORD-102')
        self.emit('go.given', '20T13:30', session=None, item='ORD.E2.P4', mode='card', presented=3)
        self.emit('go.given', '20T09:30', session=None, item=None, mode='plan')
        code, out = run([self.log])
        a, b = self.traces()
        self.assertNotIn('rework', a)
        self.assertEqual((b['rework'], b['joined']), (2, 1))
        self.assertIn('1 line(s) in no session', out)


class Command(Case):
    def test_usage_a_missing_log_and_a_place_inside_the_kit(self):
        self.assertEqual(run([os.path.join(self.tmp, 'none.jsonl')])[0], 2)
        self.whole_session()
        code, out = run([self.log, '--out', os.path.join(events.KIT_ROOT, 'traces.jsonl')])
        self.assertEqual(code, 2, out)
        self.assertIn('REFUSED: the traces file is a file of the case: never inside the kit', out)
        self.assertFalse(os.path.exists(os.path.join(events.KIT_ROOT, 'traces.jsonl')))

    def test_the_trace_holds_counts_and_pointers_only(self):
        self.whole_session()
        run([self.log, '--out', os.path.join(self.tmp, 'elsewhere', 't.jsonl')])
        with open(os.path.join(self.tmp, 'elsewhere', 't.jsonl'), encoding='ascii') as f:
            t = json.loads(f.read())
        for key, value in t.items():
            for one in (value.values() if isinstance(value, dict) else value if isinstance(value, list) else [value]):
                self.assertTrue(isinstance(one, (bool, int, float)) or (isinstance(one, str) and len(one) <= events.MAX_SOURCE))

    def test_isolated_mode(self):
        self.whole_session()
        r = subprocess.run([sys.executable, '-I', os.path.join(TOOL, 'trace.py'), self.log], capture_output=True, text=True,
                           cwd=self.tmp)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(len(self.traces()), 1)


if __name__ == '__main__':
    unittest.main()
