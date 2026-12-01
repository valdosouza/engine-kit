"""run.mjs --events: a run that reached its cases appends one `browser.verified` line to the case's event
log - the verdict counts and the seconds, through the kit's events.py - and a log that cannot be written
leaves the run's result and exit code as they were.

  python -m unittest discover -s runtime/browser/tests -p "test_*.py"

Needs node on the PATH (skipped without it). Playwright is NOT needed: the runner is pointed, by
PLAYWRIGHT_FROM, at a stand-in module that opens no browser, and the spec holds manual cases only, which
the runner hands to a tester without touching a page. What is exercised is the runner's own path from
the summary to the line - not a browser."""

import json
import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
RUNNER = os.path.join(os.path.dirname(HERE), 'run.mjs')
NODE = shutil.which('node')
NL = chr(10)
STAND_IN = NL.join([
    "const page = { setDefaultTimeout() {}, on() {}, async goto() {}, url() { return 'about:blank' } }",
    "const browser = { async newContext() { return { async newPage() { return page } } }, async close() {} }",
    "exports.chromium = { async launch() { return browser } }",
    ""])
SPEC = {'title': 'Orders, by hand', 'cases': [
    {'id': 'TC-1', 'mode': 'manual', 'title': 'The order prints on one page', 'instructions': ['Print the order']},
    {'id': 'TC-2', 'mode': 'manual', 'title': 'The label is readable', 'instructions': ['Read the label']}]}


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(text)


@unittest.skipUnless(NODE, 'node is not on PATH: the browser runner is not exercised on this machine')
class Events(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='ek-browser-')
        write(os.path.join(self.tmp, 'pw', 'node_modules', 'playwright', 'index.js'), STAND_IN)
        write(os.path.join(self.tmp, 'pw', 'node_modules', 'playwright', 'package.json'),
              json.dumps({'name': 'playwright', 'version': '0.0.0-stand-in', 'main': 'index.js'}))
        write(os.path.join(self.tmp, 'site', 'index.html'), '<!doctype html><title>orders</title>')
        self.spec = os.path.join(self.tmp, 'work', 'orders.spec.json')
        write(self.spec, json.dumps(SPEC))
        self.log = os.path.join(self.tmp, '_EVAL', 'events.jsonl')

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_spec(self, *extra):
        env = dict(os.environ, PLAYWRIGHT_FROM=os.path.join(self.tmp, 'pw'))
        p = subprocess.run([NODE, RUNNER, '--spec', self.spec, '--serve', os.path.join(self.tmp, 'site'),
                            '--out', os.path.join(self.tmp, 'evidence')] + list(extra),
                           capture_output=True, text=True, env=env, cwd=self.tmp, timeout=120)
        return p.returncode, p.stdout, p.stderr

    def events(self):
        if not os.path.exists(self.log):
            return []
        with open(self.log, 'rb') as f:
            return [json.loads(x) for x in f.read().decode('ascii').splitlines()]

    def test_without_the_option_nothing_is_recorded(self):
        code, out, err = self.run_spec()
        self.assertEqual(code, 0, out + err)
        self.assertEqual(json.loads(out.splitlines()[-1])['summary'], {'PASS': 0, 'FAIL': 0, 'BLOCKED': 0, 'MANUAL': 2})
        self.assertFalse(os.path.exists(os.path.dirname(self.log)))

    def test_one_line_per_run_with_the_verdict_counts(self):
        code, out, err = self.run_spec('--events', self.log, '--session', 's1', '--project', 'acme-web',
                                       '--item', 'ORD.E2.P3')
        self.assertEqual(code, 0, out + err)
        self.assertNotIn('events:', err)
        (event,) = self.events()
        self.assertEqual((event['type'], event['tool'], event['session'], event['project'], event['item']),
                         ('browser.verified', 'browser', 's1', 'acme-web', 'ORD.E2.P3'))
        seconds = event['data'].pop('seconds')
        self.assertIsInstance(seconds, int)
        self.assertEqual(event['data'], {'cases': 2, 'passed': 0, 'failed': 0, 'blocked': 0, 'manual': 2, 'exit': 0,
                                         'engine': 'chromium'})
        with open(self.log, encoding='ascii') as f:
            text = f.read()
        self.assertNotIn('label', text)                                  # no title, no instruction, no value of a page
        code, out, err = self.run_spec('--events', self.log, '--case', 'TC-2')
        self.assertEqual((code, len(self.events()), self.events()[1]['data']['cases']), (0, 2, 1))

    def test_a_log_that_cannot_be_written_leaves_the_run_as_it_was(self):
        blocked = os.path.join(self.tmp, 'a-file')
        write(blocked, 'x')
        code, out, err = self.run_spec('--events', os.path.join(blocked, 'events.jsonl'))
        self.assertEqual(code, 0, out + err)
        self.assertIn('events: browser.verified not recorded', err)
        self.assertEqual(json.loads(out.splitlines()[-1])['exitCode'], 0)

    def test_a_dry_run_verifies_nothing_and_records_nothing(self):
        p = subprocess.run([NODE, RUNNER, '--spec', self.spec, '--dry-run', '--events', self.log],
                           capture_output=True, text=True, cwd=self.tmp, timeout=120)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(self.events(), [])


if __name__ == '__main__':
    unittest.main()
