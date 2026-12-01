"""events.py: the envelope, what the log refuses (content instead of counts, an unknown type, a place
inside the kit), the append, the harness line, the check of a whole file and the command line."""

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


def run(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        try:
            code = events.main(argv)
        except SystemExit as exc:
            code = exc.code
    return code, buf.getvalue()


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='ek-events-')
        self.log = os.path.join(self.tmp, '_EVAL', 'events.jsonl')

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def lines(self):
        with open(self.log, 'rb') as f:
            raw = f.read()
        self.assertNotIn(bytes([13]), raw)
        raw.decode('ascii')
        return [json.loads(x) for x in raw.decode('ascii').splitlines()]


class Emit(Case):
    def test_the_envelope_and_the_append(self):
        events.emit(self.log, 'step.started', session='s1', project='acme-api', item='ORD.E2.P3', tool='exec_queue',
                    data={'estimate': [1, 2], 'critical': True, 'milestone': None}, source='data/acme-api.md')
        events.emit(self.log, 'step.released', session='s1', project='acme-api', item='ORD.E2.P3', data={'done': False})
        first, second = self.lines()
        self.assertEqual(list(first), ['event', 'at', 'type', 'session', 'project', 'item', 'harness', 'tool', 'data', 'source'])
        self.assertEqual(first['event'], 1)
        self.assertEqual(first['data'], {'estimate': [1, 2], 'critical': True})        # no value, no key
        self.assertTrue(first['harness'].startswith('kit '))
        self.assertEqual(second['type'], 'step.released')
        self.assertNotIn('source', second)

    def test_the_cases_harness_line(self):
        os.makedirs(os.path.dirname(self.log))
        with open(os.path.join(os.path.dirname(self.log), 'harness.txt'), 'w', encoding='utf-8') as f:
            f.write('case r5120\nignored\n')
        events.emit(self.log, 'step.checked', data={'answer': 'STABLE'})
        self.assertTrue(self.lines()[0]['harness'].endswith(' + case r5120'))

    def test_content_is_refused(self):
        for data, word in (({'what': 'x' * 81}, 'at most 80 characters'),
                           ({'what': 'two' + chr(10) + 'lines'}, 'one line'),
                           ({'a': {'b': {'c': 1}}}, 'one level only'),
                           ({'a': list(range(33))}, 'at most 32 values'),
                           ({'a': object()}, 'is not a number')):
            with self.assertRaises(ValueError) as ctx:
                events.emit(self.log, 'step.checked', data=data)
            self.assertIn(word, str(ctx.exception))
        self.assertFalse(os.path.exists(self.log))

    def test_types(self):
        with self.assertRaises(ValueError):
            events.emit(self.log, 'step.invented')
        with self.assertRaises(ValueError):
            events.emit(self.log, 'Nonsense')
        events.emit(self.log, 'x.deploy_checked', data={'ok': True})                   # a case's own type
        self.assertEqual(self.lines()[0]['type'], 'x.deploy_checked')

    def test_never_inside_the_kit(self):
        inside = os.path.join(events.KIT_ROOT, 'runtime', 'events', 'tests', 'never.jsonl')
        with self.assertRaises(ValueError) as ctx:
            events.emit(inside, 'step.checked')
        self.assertIn('never inside the kit', str(ctx.exception))
        self.assertFalse(os.path.exists(inside))

    def test_try_emit_never_raises(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertFalse(events.try_emit(self.log, 'step.invented'))
            self.assertFalse(events.try_emit(None, 'step.checked'))
            self.assertTrue(events.try_emit(self.log, 'step.checked', data={'answer': 'STABLE'}))
        self.assertIn('events: step.invented not recorded', buf.getvalue())
        self.assertEqual(len(self.lines()), 1)


class Helpers(unittest.TestCase):
    def test_session_id_minutes_and_days(self):
        self.assertRegex(events.session_id('acme-api', 'acme-api:ORD.E2.P3'),
                         '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{4}-acme-api-acme-api-ORD[.]E2[.]P3$')
        self.assertIn(events.minutes_since(events.now().strftime('%Y-%m-%d %H:%M')), (0, 1))
        self.assertIsNone(events.minutes_since('yesterday'))
        self.assertEqual(events.days_between('2026-03-10', '2026-03-20 09:00'), 10)
        self.assertIsNone(events.days_between('?', '2026-03-20'))


class Command(Case):
    def test_emit_reads_values_as_json_or_text(self):
        code, out = run(['emit', self.log, 'card.read', '--session', 's1', '--project', 'acme-api', '--item', 'ORD.E2.P3',
                         '--data', 'fix=3', '--data', 'accepted=true', '--data', 'by_item=[1,0,2,0,0,1]',
                         '--data', 'class=suggest', '--at', '2026-03-20T10:42:00'])
        self.assertEqual(code, 0, out)
        self.assertIn('recorded: card.read (s1)', out)
        line = self.lines()[0]
        self.assertEqual(line['data'], {'fix': 3, 'accepted': True, 'by_item': [1, 0, 2, 0, 0, 1], 'class': 'suggest'})
        self.assertEqual((line['tool'], line['at']), ('emit', '2026-03-20T10:42:00'))

    def test_text_is_never_read_as_a_number(self):
        code, out = run(['emit', self.log, 'build.ran', '--data', 'line=2.1', '--text', 'verdict=CLEAN'])
        self.assertEqual(code, 0, out)
        code, out = run(['emit', self.log, 'build.ran', '--text', 'line=2.1', '--text', 'flag=true'])
        self.assertEqual(code, 0, out)
        first, second = self.lines()
        self.assertEqual(first['data'], {'line': 2.1, 'verdict': 'CLEAN'})
        self.assertEqual(second['data'], {'line': '2.1', 'flag': 'true'})
        self.assertEqual(run(['emit', self.log, 'build.ran', '--text', 'novalue'])[0], 1)

    def test_emit_refusals(self):
        code, out = run(['emit', self.log, 'card.read', '--data', 'note=' + 'y' * 90])
        self.assertEqual(code, 1, out)
        self.assertIn('REFUSED', out)
        self.assertEqual(run(['emit', self.log, 'card.read', '--data', 'novalue'])[0], 1)
        self.assertEqual(run(['emit', self.log, 'card.read', '--at', 'noon'])[0], 1)

    def test_check_counts_and_finds_a_wrong_line(self):
        events.emit(self.log, 'step.started', session='s1')
        events.emit(self.log, 'step.released', session='s1')
        events.emit(self.log, 'decision.started', session='s2')
        code, out = run(['check', self.log])
        self.assertEqual(code, 0, out)
        self.assertIn('3 event(s), 2 session(s), 0 wrong line(s)', out)
        with open(self.log, 'a', encoding='utf-8', newline='') as f:
            f.write('not json' + chr(10))
            f.write(json.dumps({'event': 1, 'at': '2026-03-20T10:00:00', 'type': 'step.started', 'extra': 1}) + chr(10))
            f.write(json.dumps({'event': 2, 'at': 'x', 'type': 'step.started', 'data': []}) + chr(10))
        code, out = run(['check', self.log])
        self.assertEqual(code, 1, out)
        self.assertIn('line 4: not JSON', out)
        self.assertIn('line 5: unknown field "extra"', out)
        self.assertIn('"event" must be 1', out)
        self.assertIn('"data" must be an object', out)
        self.assertIn('6 event(s), 2 session(s), 3 wrong line(s)', out)
        self.assertEqual(run(['check', os.path.join(self.tmp, 'none.jsonl')])[0], 2)

    def test_types_lists_built_and_designed(self):
        code, out = run(['types'])
        self.assertEqual(code, 0)
        self.assertRegex(out, 'step[.]started +built')
        self.assertRegex(out, 'card[.]read +designed')

    def test_isolated_mode(self):
        r = subprocess.run([sys.executable, '-I', os.path.join(TOOL, 'events.py'), 'emit', self.log, 'go.given',
                            '--data', 'hours=2'], capture_output=True, text=True, cwd=self.tmp)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.lines()[0]['data'], {'hours': 2})


if __name__ == '__main__':
    unittest.main()
