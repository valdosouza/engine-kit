"""events.py: the envelope, what the log refuses (content instead of counts, an unknown type, a place
inside the kit), the append, the harness line, the check of a whole file, the command line and the four
lines a session types, whose data is checked by name and kind."""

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


class SessionLines(Case):
    """card.read, go.given, gate.scored and decision.answered are typed by a session: the writer checks the
    names of the data and the kind of each value, since nothing else can."""

    def test_the_four_lines_with_the_data_of_their_types(self):
        for argv in (['card.read', '--data', 'reading=1', '--data', 'findings=4', '--data', 'coverage=1',
                      '--data', 'prerequisites=2', '--data', 'gaps=1', '--data', 'fix=3', '--data', 'ask=1',
                      '--data', 'accepted=3', '--data', 'refused=1', '--data', 'minutes=9.5', '--data', 'tokens=180000'],
                     ['go.given', '--data', 'mode=test-first', '--data', 'hours=0.5', '--data', 'presented=2',
                      '--data', 'in_round=false'],
                     ['gate.scored', '--data', 'gate=adversarial', '--data', 'pass=1', '--data', 'score=0.72',
                      '--data', 'threshold=0.7', '--data', 'passed=false', '--data', 'findings=3', '--data', 'high=1'],
                     ['decision.answered', '--data', 'question=Q-ORD14', '--data', 'decision=ORD#9', '--data', 'round=2',
                      '--data', 'options=3', '--data', 'recommended=false', '--data', 'days=4',
                      '--data', 'assumption=overturned']):
            code, out = run(['emit', self.log, argv[0], '--session', 's1', '--project', 'acme-api'] + argv[1:])
            self.assertEqual(code, 0, out)
        card, go, gate, answer = self.lines()
        self.assertEqual((card['data']['minutes'], card['data']['tokens']), (9.5, 180000))
        self.assertEqual(go['data'], {'mode': 'test-first', 'hours': 0.5, 'presented': 2, 'in_round': False})
        self.assertEqual((gate['data']['score'], gate['data']['passed'], gate['data']['high']), (0.72, False, 1))
        self.assertEqual((answer['data']['decision'], answer['data']['recommended']), ('ORD#9', False))
        self.assertEqual(run(['check', self.log])[0], 0)

    def test_a_name_outside_the_list_is_refused(self):
        code, out = run(['emit', self.log, 'card.read', '--data', 'fix=1', '--data', 'note=1'])
        self.assertEqual(code, 1, out)
        self.assertIn('data.note: not a field of card.read (`types card.read` lists them)', out)
        self.assertFalse(os.path.exists(self.log))

    def test_a_value_of_another_kind_is_refused(self):
        for kind, pair, why in (('card.read', 'fix=many', 'data.fix: a whole number, 0 or more'),
                                ('card.read', 'fix=-1', 'data.fix: a whole number'),
                                ('card.read', 'fix=true', 'data.fix: a whole number'),
                                ('card.read', 'tokens=1.5', 'data.tokens: a whole number'),
                                ('card.read', 'minutes=-2', 'data.minutes: a number, 0 or more'),
                                ('gate.scored', 'gate=socratic,score=1.2', 'data.score: a number from 0 to 1'),
                                ('gate.scored', 'gate=socratic,passed=1', 'data.passed: true or false'),
                                ('gate.scored', 'gate=g1', 'data.gate: one of socratic, adversarial, walk'),
                                ('go.given', 'mode=other', 'data.mode: one of plan, spec, test-first, card'),
                                ('decision.answered', 'question=14', 'data.question: a short text')):
            argv = ['emit', self.log, kind]
            for one in pair.split(','):
                argv += ['--data', one]
            code, out = run(argv)
            self.assertEqual(code, 1, out)
            self.assertIn(why, out)
        self.assertEqual(run(['emit', self.log, 'decision.answered', '--text', 'question=14'])[0], 0)
        self.assertEqual(len(self.lines()), 1)

    def test_what_a_line_cannot_go_without(self):
        code, out = run(['emit', self.log, 'go.given', '--data', 'hours=2'])
        self.assertEqual(code, 1, out)
        self.assertIn('go.given needs data.mode', out)
        code, out = run(['emit', self.log, 'gate.scored', '--data', 'score=0.8'])
        self.assertIn('gate.scored needs data.gate', out)
        self.assertEqual(run(['emit', self.log, 'card.read'])[0], 0)             # a reading with nothing measured
        self.assertEqual(run(['emit', self.log, 'decision.answered'])[0], 0)

    def test_a_correction_and_a_rebuilt_line_are_fields_of_all_four(self):
        for kind, first in (('card.read', 'fix=1'), ('go.given', 'mode=card'), ('gate.scored', 'gate=walk'),
                            ('decision.answered', 'options=2')):
            code, out = run(['emit', self.log, kind, '--data', first, '--data', 'supersedes=true', '--data', 'rebuilt=true'])
            self.assertEqual(code, 0, out)
        self.assertEqual(run(['emit', self.log, 'card.read', '--data', 'supersedes=1'])[0], 1)

    def test_the_tools_own_lines_are_not_held_to_a_list(self):
        events.emit(self.log, 'step.started', data={'anything': 'the tool measured'})
        events.emit(self.log, 'x.demo', data={'note': 1})
        self.assertEqual(len(self.lines()), 2)

    def test_check_names_a_typed_line_that_is_wrong(self):
        events.emit(self.log, 'card.read', data={'fix': 1})
        with open(self.log, 'a', encoding='utf-8', newline='') as f:
            f.write(json.dumps({'event': 1, 'at': '2026-03-20T10:00:00', 'type': 'gate.scored',
                                'data': {'gate': 'socratic', 'grade': 7}}) + chr(10))
        code, out = run(['check', self.log])
        self.assertEqual(code, 1, out)
        self.assertIn('line 2: data.grade: not a field of gate.scored', out)

    def test_types_with_a_type_lists_its_data(self):
        code, out = run(['types', 'go.given'])
        self.assertEqual(code, 0, out)
        self.assertIn('go.given - built - the session, by `emit`', out)
        self.assertIn('always: mode', out)
        self.assertRegex(out, 'mode +one of plan, spec, test-first, card')
        self.assertRegex(out, 'supersedes +true or false')
        code, out = run(['types', 'step.started'])
        self.assertEqual(code, 0, out)
        self.assertIn('written by the tool', out)
        self.assertEqual(run(['types', 'step.invented'])[0], 1)

    def test_every_field_is_in_the_design_and_every_kind_has_its_words(self):
        for shape in events.SESSION_DATA.values():
            for key, kind, meaning in shape + events.ANY_DATA:
                self.assertTrue(events.kind_text(kind) and meaning)
        self.assertTrue(set(events.SESSION_DATA) <= set(events.TYPES))
        design = os.path.join(events.KIT_ROOT, 'skills', 'evaluate-harness', 'references', 'event-log.md')
        if not os.path.isfile(design):
            self.skipTest('the design is not beside this copy of the runtime')
        with open(design, encoding='utf-8') as f:
            text = f.read()
        for kind, shape in events.SESSION_DATA.items():
            for key, _, _ in shape:
                self.assertTrue('`%s`' % key in text, '%s.%s is not in the design' % (kind, key))


class Command(Case):
    def test_emit_reads_values_as_json_or_text(self):
        code, out = run(['emit', self.log, 'x.demo', '--session', 's1', '--project', 'acme-api', '--item', 'ORD.E2.P3',
                         '--data', 'fix=3', '--data', 'accepted=true', '--data', 'by_item=[1,0,2,0,0,1]',
                         '--data', 'class=suggest', '--at', '2026-03-20T10:42:00'])
        self.assertEqual(code, 0, out)
        self.assertIn('recorded: x.demo (s1)', out)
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

    def test_types_lists_every_type_with_its_writer(self):
        code, out = run(['types'])
        self.assertEqual(code, 0)
        self.assertRegex(out, 'step[.]started +built')
        self.assertRegex(out, 'card[.]read +built')
        self.assertRegex(out, 'browser[.]verified +built')
        self.assertNotIn(' designed ', out)                              # every type has its writer

    def test_isolated_mode(self):
        r = subprocess.run([sys.executable, '-I', os.path.join(TOOL, 'events.py'), 'emit', self.log, 'go.given',
                            '--data', 'mode=plan', '--data', 'hours=2'], capture_output=True, text=True, cwd=self.tmp)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.lines()[0]['data'], {'mode': 'plan', 'hours': 2})


if __name__ == '__main__':
    unittest.main()
