"""memory_index.py build --events: one `claim.recorded` line per claim of an episodic log that the build
before had not seen - never its text, never on the first build, never for a card - and the tracer reading
the corrections of a session from those lines."""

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
RUNTIME = os.path.dirname(TOOL)
for _path in (TOOL, RUNTIME):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import events  # noqa: E402
import memory_index  # noqa: E402
import trace  # noqa: E402

NL = chr(10)
SECRET = 'the refund rounds half up'


def log(claims, extra=''):
    lines = ['---', 'subject: ORDERS', 'tickets: [ORD-101]', 'outcome: delivered'] + ([extra] if extra else []) + ['claims:']
    for kind, agent, confidence in claims:
        lines += ['  - claim: "%s"' % SECRET, '    status: fact', '    confidence: %s' % confidence, '    evidence: "x"']
        if kind:
            lines.append('    type: %s' % kind)
        if agent:
            lines.append('    agent: %s' % agent)
    return NL.join(lines + ['---', '', '# Session', ''])


def run(module, argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        try:
            code = module.main(argv)
        except SystemExit as exc:
            code = exc.code
    return code, buf.getvalue()


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='ek-claims-')
        self.kb = os.path.join(self.tmp, 'kb')
        self.db = os.path.join(self.tmp, 'out', 'memory.db')
        self.log = os.path.join(self.tmp, '_EVAL', 'events.jsonl')
        self.write('acme-api/SUBJECT/ORDERS/MEMORY/2026-03-01-old.md', log([('', '', 0.9), ('correction', 'change-gate', 0.8)]))
        self.write('acme-api/SUBJECT/ORDERS/KNOWLEDGE/K-ORD-rounding.md',
                   NL.join(['---', 'id: K-ORD-rounding', 'status: fact', '---', '', '# %s' % SECRET, '']))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, rel, text):
        path = os.path.join(self.kb, *rel.split('/'))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8', newline='') as f:
            f.write(text)

    def build(self, *extra):
        code, out = run(memory_index, ['build', '--root', self.kb, '--db', self.db] + list(extra))
        self.assertEqual(code, 0, out)
        return out

    def events(self):
        if not os.path.exists(self.log):
            return []
        with open(self.log, 'rb') as f:
            raw = f.read()
        return [json.loads(x) for x in raw.decode('ascii').splitlines()]


class Claims(Case):
    def test_without_the_option_nothing_is_recorded(self):
        out = self.build()
        self.assertNotIn('events:', out)
        self.assertFalse(os.path.exists(os.path.dirname(self.log)))

    def test_the_first_build_only_notes_what_is_there(self):
        out = self.build('--events', self.log)
        self.assertIn('events: first measure of the claims - 2 claim(s) in 1 log(s) noted, none recorded', out)
        self.assertEqual(self.events(), [])
        with open(os.path.join(os.path.dirname(self.log), 'claims-state.json'), encoding='utf-8') as f:
            self.assertEqual(json.load(f), {'state': 1, 'logs': {'acme-api/SUBJECT/ORDERS/MEMORY/2026-03-01-old.md': 2}})

    def test_a_new_log_and_a_claim_added_to_an_old_one(self):
        self.build('--events', self.log)
        self.write('acme-api/SUBJECT/ORDERS/MEMORY/2026-03-20-refund.md',
                   log([('correction', 'change-gate', 0.9), ('missed', 'reviewer', 0.7), ('', '', 0.95)]))
        self.write('acme-api/SUBJECT/ORDERS/MEMORY/2026-03-01-old.md',
                   log([('', '', 0.9), ('correction', 'change-gate', 0.8), ('wrong', '', 0.6)]))
        out = self.build('--events', self.log, '--session', 's1')
        self.assertIn('events: 4 claim.recorded line(s)', out)
        lines = self.events()
        self.assertEqual([(e['type'], e['tool'], e['session'], e['project'], e['item']) for e in lines],
                         [('claim.recorded', 'memory_index', 's1', 'acme-api', 'ORD-101')] * 4)
        self.assertEqual([e['data'] for e in lines],
                         [{'type': 'wrong', 'status': 'fact', 'confidence': 0.6, 'consolidated': False},
                          {'type': 'correction', 'agent': 'change-gate', 'status': 'fact', 'confidence': 0.9, 'consolidated': False},
                          {'type': 'missed', 'agent': 'reviewer', 'status': 'fact', 'confidence': 0.7, 'consolidated': False},
                          {'type': 'finding', 'status': 'fact', 'confidence': 0.95, 'consolidated': False}])
        self.assertEqual(lines[1]['source'], 'acme-api/SUBJECT/ORDERS/MEMORY/2026-03-20-refund.md')
        with open(self.log, encoding='ascii') as f:
            self.assertNotIn('rounds', f.read())                         # never the text of a claim
        self.assertIn('events: 0 claim.recorded line(s)', self.build('--events', self.log))   # a second build: nothing new
        self.assertEqual(len(self.events()), 4)

    def test_a_reworded_or_removed_claim_and_a_card_record_nothing(self):
        self.build('--events', self.log)
        self.write('acme-api/SUBJECT/ORDERS/MEMORY/2026-03-01-old.md', log([('correction', 'other', 0.1)]))
        self.write('acme-api/SUBJECT/ORDERS/KNOWLEDGE/K-ORD-two.md',
                   NL.join(['---', 'id: K-ORD-two', 'status: fact', '---', '', '# Another rule', '']))
        self.build('--events', self.log)
        self.assertEqual(self.events(), [])

    def test_the_logs_own_session_wins_over_the_builds(self):
        self.build('--events', self.log)
        self.write('acme-api/SUBJECT/ORDERS/MEMORY/2026-03-21-own.md', log([('correction', '', 0.9)], extra='session: s-own'))
        self.build('--events', self.log, '--session', 's-build')
        self.assertEqual([e['session'] for e in self.events()], ['s-own'])

    def test_a_log_that_cannot_be_written_never_fails_the_build(self):
        blocked = os.path.join(self.tmp, 'a-file')
        with open(blocked, 'w') as f:
            f.write('x')
        out = self.build('--events', os.path.join(blocked, 'events.jsonl'))
        self.assertIn('events: claim.recorded not recorded', out)
        self.assertTrue(os.path.isfile(self.db))
        out = self.build('--events', os.path.join(events.KIT_ROOT, 'events.jsonl'))
        self.assertIn('never inside the kit', out)
        self.assertFalse(os.path.exists(os.path.join(events.KIT_ROOT, 'claims-state.json')))

    def test_a_build_that_finds_the_lock_records_nothing_and_leaves_the_state(self):
        self.build('--events', self.log)
        self.write('acme-api/SUBJECT/ORDERS/MEMORY/2026-03-20-refund.md', log([('correction', '', 0.9)]))
        lock = os.path.join(os.path.dirname(self.log), 'claims-state.lock')
        with open(lock, 'w') as f:
            f.write('x')
        self.assertIn('another build is comparing the claims', self.build('--events', self.log))
        self.assertEqual(self.events(), [])
        os.remove(lock)
        self.assertIn('events: 1 claim.recorded line(s)', self.build('--events', self.log))

    def test_isolated_mode(self):
        self.build('--events', self.log)
        self.write('acme-api/SUBJECT/ORDERS/MEMORY/2026-03-20-refund.md', log([('correction', '', 0.9)]))
        r = subprocess.run([sys.executable, '-I', os.path.join(RUNTIME, 'memory_index.py'), 'build', '--root', self.kb,
                            '--db', self.db, '--events', self.log], capture_output=True, text=True, cwd=self.tmp)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(len(self.events()), 1)


class Corrections(Case):
    def test_the_tracer_counts_the_corrections_of_the_session(self):
        self.build('--events', self.log)
        self.write('acme-api/SUBJECT/ORDERS/MEMORY/2026-03-20-refund.md',
                   log([('correction', 'change-gate', 0.9), ('correction', '', 0.9), ('missed', '', 0.7)]))
        self.build('--events', self.log, '--session', 's1')
        events.emit(self.log, 'session.closed', session='s1', project='acme-api', data={'outcome': 'delivered'})
        code, out = run(trace, [self.log])
        self.assertEqual(code, 0, out)
        with open(os.path.join(os.path.dirname(self.log), 'traces.jsonl'), encoding='ascii') as f:
            (t,) = [json.loads(x) for x in f.read().splitlines()]
        self.assertEqual((t['corrections'], t['lines']), (2, 4))
        self.assertNotIn('corrections', out.splitlines()[0])            # no longer named as absent

    def test_a_session_with_claims_and_no_correction_has_zero(self):
        self.build('--events', self.log)
        self.write('acme-api/SUBJECT/ORDERS/MEMORY/2026-03-20-refund.md', log([('', '', 0.9)]))
        self.build('--events', self.log, '--session', 's1')
        events.emit(self.log, 'session.closed', session='s1', project='acme-api')
        run(trace, [self.log])
        with open(os.path.join(os.path.dirname(self.log), 'traces.jsonl'), encoding='ascii') as f:
            self.assertEqual(json.loads(f.read())['corrections'], 0)


if __name__ == '__main__':
    unittest.main()
