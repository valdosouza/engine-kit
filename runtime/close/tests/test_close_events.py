"""The close script's one line in the case's event log: `session.closed` with each check's status, the
findings and what the caller says of the session - by --events or the configuration's "events", never
with --dry-run, and never at the cost of the run."""

import json
import os
import subprocess
import sys
import unittest

from helpers import LOG, Scratch, area, check, git_commit_all, git_init, have, make_kb, run_json, run_text, write

SKIP_GIT = 'git is not on PATH: the close script is not exercised on this machine'


@unittest.skipUnless(have('git'), SKIP_GIT)
class Events(Scratch):
    def setUp(self):
        super().setUp()
        self.kb = git_init(make_kb(self.path('kb')))
        git_commit_all(self.kb)
        self.log = self.path('eval', 'events.jsonl')

    def events(self):
        if not os.path.exists(self.log):
            return []
        with open(self.log, 'rb') as fh:
            return [json.loads(x) for x in fh.read().decode('ascii').splitlines()]

    def test_no_log_no_line(self):
        code, r = run_json(['--root', self.kb, '--level', '1'])
        self.assertEqual(code, 0)
        self.assertEqual(self.events(), [])

    def test_one_line_per_run_with_what_the_caller_says(self):
        code, r = run_json(['--root', self.kb, '--level', '1', '--events', self.log, '--session', 's1',
                            '--project', 'ORD', '--outcome', 'delivered', '--kind', 'bug'])
        self.assertEqual(code, 0)
        (event,) = self.events()
        self.assertEqual((event['type'], event['tool'], event['session'], event['project']),
                         ('session.closed', 'close', 's1', 'ORD'))
        data = event['data']
        self.assertEqual((data['outcome'], data['kind'], data['level'], data['mode'], data['exit']),
                         ('delivered', 'bug', 1, 'warn', 0))
        self.assertEqual((data['fix'], data['warn']), (r['fix'], r['warn']))
        self.assertEqual(data['checks'], dict((c['name'], c['status']) for c in r['checks']))
        self.assertNotIn('tickets', data)
        self.assertNotIn('item', event)

    def test_what_was_not_said_is_absent_and_a_single_work_item_is_the_item(self):
        ticket = os.path.join(self.kb, 'projects', 'orders', 'TICKETS', 'ORD-101')
        write(os.path.join(ticket, 'CLOSE.md'), '# ORD-101\n\n**Scope**: case\n\nClosed.\n')
        run_json(['--root', self.kb, '--level', '1', '--events', self.log, '--ticket', ticket])
        (event,) = self.events()
        self.assertEqual((event['item'], event['data']['tickets']), ('ORD-101', 1))
        for key in ('outcome', 'kind'):
            self.assertNotIn(key, event['data'])
        self.assertNotIn('session', event)

    def test_the_configuration_names_the_log_under_the_root(self):
        cfg = self.config({'level': 1, 'events': '_EVAL/events.jsonl'})
        code, out = run_text(['--root', self.kb, '--config', cfg])
        self.assertEqual(code, 0, out)
        with open(os.path.join(self.kb, '_EVAL', 'events.jsonl'), encoding='ascii') as fh:
            self.assertEqual(json.loads(fh.readline())['type'], 'session.closed')

    def test_a_dry_run_records_nothing(self):
        run_json(['--root', self.kb, '--level', '1', '--events', self.log, '--dry-run'])
        self.assertEqual(self.events(), [])

    def test_a_log_that_cannot_be_written_changes_nothing_else(self):
        blocked = self.path('a-file')
        write(blocked, 'x')
        clean_code, clean = run_json(['--root', self.kb, '--level', '1'])
        code, out = run_text(['--root', self.kb, '--level', '1', '--events', os.path.join(blocked, 'events.jsonl'), '--json'])
        self.assertEqual(code, clean_code)
        self.assertIn('events: session.closed not recorded', out)
        result = json.loads(out[out.index('{'):])                       # the note went to stderr; the result is whole
        self.assertEqual([(c['name'], c['status']) for c in result['checks']],
                         [(c['name'], c['status']) for c in clean['checks']])

    def test_the_tracer_reads_the_closing_into_a_trace(self):
        code, r = run_json(['--root', self.kb, '--level', '1', '--events', self.log, '--session', 's1',
                            '--project', 'ORD', '--outcome', 'partial', '--kind', 'change'])
        self.assertEqual(code, 0)
        tracer = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                              'events', 'trace.py')
        p = subprocess.run([sys.executable, '-I', tracer, self.log], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        with open(self.path('eval', 'traces.jsonl'), encoding='ascii') as fh:
            (trace,) = [json.loads(x) for x in fh.read().splitlines()]
        self.assertEqual((trace['session'], trace['project'], trace['outcome'], trace['kind']),
                         ('s1', 'ORD', 'partial', 'change'))
        ran = dict((c['name'], c['status'] == 'ok') for c in r['checks'] if c['status'] in ('ok', 'findings'))
        self.assertTrue(ran)
        self.assertEqual(trace['checks'], ran)                           # a check that did not run is left out

    def test_the_memory_build_records_the_new_claims_under_the_session(self):
        db = self.path('runtime-area', 'memory-index.db')
        cfg = self.config({'level': 3, 'events': self.log, 'checks': {'memory': {'db': db}}})
        write(area(self.kb, 'MEMORY', '2026-10-01-session.md'), LOG % 1)
        run_json(['--root', self.kb, '--config', cfg, '--only', 'memory', '--session', 's0'])
        self.assertEqual([e['type'] for e in self.events()], ['session.closed'])   # the first build only notes
        correction = LOG.replace('    evidence:', '    type: correction\n    agent: change-gate\n    evidence:')
        write(area(self.kb, 'MEMORY', '2026-10-02-session.md'), correction % 2)
        code, r = run_json(['--root', self.kb, '--config', cfg, '--only', 'memory', '--session', 's1', '--project', 'ORD'])
        self.assertEqual(check(r, 'memory')['status'], 'ok')
        claim, closing = self.events()[1:]
        self.assertEqual((claim['type'], claim['session'], claim['project'], claim['tool']),
                         ('claim.recorded', 's1', 'ORD', 'memory_index'))
        self.assertEqual((claim['data']['type'], claim['data']['agent']), ('correction', 'change-gate'))
        self.assertEqual((closing['type'], closing['session']), ('session.closed', 's1'))
        tracer = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                              'events', 'trace.py')
        p = subprocess.run([sys.executable, '-I', tracer, self.log, '--session', 's1'], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        with open(self.path('eval', 'traces.jsonl'), encoding='ascii') as fh:
            self.assertEqual(json.loads(fh.read())['corrections'], 1)

    def test_an_outcome_outside_the_list_is_usage(self):
        code, out = run_text(['--root', self.kb, '--events', self.log, '--outcome', 'fine'])
        self.assertEqual(code, 2)
        self.assertEqual(self.events(), [])


if __name__ == '__main__':
    unittest.main()
