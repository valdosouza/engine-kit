"""codepage.py: detection by the bytes, the scan for U+FFFD, the byte-level replace that keeps every
other byte and the file's line endings, its refusals, and the repair from an intact copy by the
dictionary technique."""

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

import codepage  # noqa: E402

LEGACY = 'function check\r\n// fa\u00e7\u00e3de du gar\u00e7\u00e3n\r\nbegin\r\n  total = 0\r\nend\r\n'


def run(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        try:
            code = codepage.main(argv)
        except SystemExit as exc:
            code = exc.code
    return code, buf.getvalue()


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='ek-codepage-')

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def put(self, name, data):
        path = os.path.join(self.tmp, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as f:
            f.write(data)
        return path

    def raw(self, path):
        with open(path, 'rb') as f:
            return f.read()


class Detect(Case):
    def test_the_kinds(self):
        files = {'a.src': (b'begin end\n', 'ascii, line endings lf'),
                 'l.src': (LEGACY.encode('cp1252'), 'legacy, line endings crlf'),
                 'u.src': (LEGACY.encode('utf-8'), 'utf-8, line endings crlf'),
                 'b.src': (b'\xef\xbb\xbf' + LEGACY.encode('utf-8'), 'utf-8-bom'),
                 'w.txt': ('x'.encode('utf-16'), 'utf-16'),
                 'f.bin': (b'\xff\x0a\x00\x01DATA', 'binary')}
        for name, (data, expected) in files.items():
            code, out = run(['detect', self.put(name, data)])
            self.assertEqual(code, 0, out)
            self.assertIn(expected, out)
        self.assertIn('never save it through a tool that writes UTF-8', run(['detect', os.path.join(self.tmp, 'l.src')])[1])

    def test_damage_is_shown_and_a_missing_file_is_usage(self):
        path = self.put('d.src', 'fa\ufffd\ufffdde\n'.encode('utf-8'))
        self.assertIn('DAMAGED: 2 U+FFFD', run(['detect', path])[1])
        self.assertEqual(run(['detect', os.path.join(self.tmp, 'none.src')])[0], 2)


class Scan(Case):
    def test_a_folder_with_an_extension_filter(self):
        self.put('src/ok.src', LEGACY.encode('cp1252'))
        self.put('src/bad.src', 'gar\ufffd\ufffdn\n'.encode('utf-8'))
        self.put('src/bad.txt', 'x\ufffd\n'.encode('utf-8'))
        self.put('src/.hidden/bad.src', 'x\ufffd\n'.encode('utf-8'))
        code, out = run(['scan', os.path.join(self.tmp, 'src'), '--ext', '.src'])
        self.assertEqual(code, 1, out)
        self.assertIn('bad.src: 2 U+FFFD', out)
        self.assertIn('2 file(s) read, 1 damaged', out)
        code, out = run(['scan', os.path.join(self.tmp, 'src', 'ok.src')])
        self.assertEqual(code, 0, out)


class Replace(Case):
    def test_only_the_replaced_bytes_change(self):
        before = LEGACY.encode('cp1252')
        path = self.put('l.src', before)
        code, out = run(['replace', path, '--old', 'total = 0', '--new', 'total = 1\n  count = 0'])
        self.assertEqual(code, 0, out)
        after = self.raw(path)
        self.assertEqual(after, before.replace(b'total = 0', b'total = 1\r\n  count = 0'))   # the file's CRLF
        self.assertIn('fa\u00e7\u00e3de'.encode('cp1252'), after)                              # accents untouched
        self.assertIn('clean', out)

    def test_an_accented_text_is_written_in_the_files_code_page(self):
        path = self.put('l.src', LEGACY.encode('cp1252'))
        new = self.put('new.txt', 'cr\u00eape'.encode('utf-8'))
        code, out = run(['replace', path, '--old', 'fa\u00e7\u00e3de', '--new-file', new])
        self.assertEqual(code, 0, out)
        self.assertIn('// cr\u00eape du'.encode('cp1252'), self.raw(path))
        self.assertEqual(codepage.kind_of(self.raw(path)), 'legacy')

    def test_utf8_files_stay_utf8(self):
        path = self.put('u.src', b'\xef\xbb\xbf' + LEGACY.encode('utf-8'))
        code, out = run(['replace', path, '--old', 'gar\u00e7\u00e3n', '--new', 'n\u00e7\u00e3'])
        self.assertEqual(code, 0, out)
        self.assertEqual(codepage.kind_of(self.raw(path)), 'utf-8-bom')
        self.assertIn('du n\u00e7\u00e3'.encode('utf-8'), self.raw(path))

    def test_refusals_leave_the_file_as_it_was(self):
        before = LEGACY.encode('cp1252')
        path = self.put('l.src', before)
        for argv, word in ((['--old', 'nowhere', '--new', 'x'], 'occurs 0 time(s)'),
                           (['--old', 'e', '--new', 'x'], 'expected 1'),
                           (['--old', 'begin', '--new', '\u4e2d'], 'cannot be written in cp1252')):
            code, out = run(['replace', path] + argv)
            self.assertEqual(code, 1, out)
            self.assertIn(word, out)
            self.assertEqual(self.raw(path), before)
        ascii_file = self.put('a.src', b'begin end\n')
        code, out = run(['replace', ascii_file, '--old', 'begin', '--new', 'd\u00edbut'])
        self.assertEqual(code, 1, out)
        self.assertIn('pure ASCII', out)
        code, out = run(['replace', ascii_file, '--old', 'begin', '--new', 'd\u00edbut', '--ascii-as', 'legacy'])
        self.assertEqual(code, 0, out)
        self.assertEqual(self.raw(ascii_file), 'd\u00edbut end\n'.encode('cp1252'))
        binary = self.put('f.bin', b'\xff\x0a\x00\x01')
        self.assertIn('not edited as text', run(['replace', binary, '--old', 'a', '--new', 'b'])[1])
        damaged = self.put('d.src', 'x\ufffd begin\n'.encode('utf-8'))
        self.assertIn('repair it first', run(['replace', damaged, '--old', 'begin', '--new', 'b'])[1])

    def test_count_allows_several(self):
        path = self.put('l.src', LEGACY.encode('cp1252'))
        code, out = run(['replace', path, '--old', '\u00e7\u00e3', '--new', 'ca', '--count', '2'])
        self.assertEqual(code, 0, out)
        self.assertEqual(codepage.kind_of(self.raw(path)), 'ascii')          # no accent left: not a flip


class Repair(Case):
    def test_damaged_lines_come_back_from_the_intact_copy(self):
        intact = self.put('intact.src', LEGACY.encode('cp1252'))
        # what a UTF-8 tool leaves: every accented byte became U+FFFD, and the session edited one line
        damaged_text = LEGACY.replace('\u00e7', '\ufffd').replace('\u00e3', '\ufffd').replace('total = 0', 'total = 1')
        damaged = self.put('work.src', damaged_text.encode('utf-8'))
        code, out = run(['repair', damaged, '--from', intact])
        self.assertEqual(code, 0, out)
        self.assertIn('1 line(s) repaired', out)
        self.assertIn('safety read: 1 line(s) differ', out)                  # exactly the session's edit
        repaired = self.raw(damaged + '.repaired')
        self.assertEqual(repaired, LEGACY.replace('total = 0', 'total = 1').encode('cp1252'))
        self.assertEqual(self.raw(damaged), damaged_text.encode('utf-8'))    # never in place

    def test_a_line_with_no_match_is_left_for_a_person(self):
        intact = self.put('intact.src', LEGACY.encode('cp1252'))
        damaged = self.put('work.src', (LEGACY.replace('\u00e7\u00e3', '\ufffd\ufffd')
                                        + '// new le\ufffd\ufffdn\r\n').encode('utf-8'))
        out_path = os.path.join(self.tmp, 'out.src')
        code, out = run(['repair', damaged, '--from', intact, '--out', out_path])
        self.assertEqual(code, 1, out)
        self.assertIn('1 line(s) repaired', out)
        self.assertIn('line 6: no intact line with this skeleton', out)
        self.assertIn('fa\u00e7\u00e3de'.encode('cp1252'), self.raw(out_path))

    def test_a_damaged_intact_copy_is_refused(self):
        intact = self.put('intact.src', 'x\ufffd\n'.encode('utf-8'))
        damaged = self.put('work.src', 'x\ufffd\n'.encode('utf-8'))
        code, out = run(['repair', damaged, '--from', intact])
        self.assertEqual(code, 1, out)
        self.assertIn('take an older one', out)


class Events(Case):
    """--events: a scan that finds damage and a refusal append `guard.fired`, a repair `encoding.repaired` -
    which act, why, how many; never a path or a text - and the answer and the exit code stay as they were."""

    def setUp(self):
        super().setUp()
        self.log = os.path.join(self.tmp, '_EVAL', 'events.jsonl')
        self.where = ['--events', self.log, '--session', 's1', '--project', 'acme-legacy']

    def events(self):
        if not os.path.exists(self.log):
            return []
        with open(self.log, 'rb') as f:
            return [json.loads(x) for x in f.read().decode('ascii').splitlines()]

    def test_a_scan_records_only_when_it_finds_damage(self):
        self.put('src/ok.src', LEGACY.encode('cp1252'))
        self.assertEqual(run(['scan', os.path.join(self.tmp, 'src')] + self.where)[0], 0)
        self.assertEqual(self.events(), [])
        self.put('src/bad.src', 'gar\ufffd\ufffdn\n'.encode('utf-8'))
        self.assertEqual(run(['scan', os.path.join(self.tmp, 'src')] + self.where)[0], 1)
        (event,) = self.events()
        self.assertEqual((event['type'], event['tool'], event['session'], event['project']),
                         ('guard.fired', 'codepage', 's1', 'acme-legacy'))
        self.assertEqual(event['data'], {'guard': 'codepage', 'on': 'scan', 'stopped': False, 'findings': 1, 'files': 2})

    def test_a_refusal_is_recorded_with_its_reason_and_a_clean_replace_is_not(self):
        path = self.put('l.src', LEGACY.encode('cp1252'))
        self.assertEqual(run(['replace', path, '--old', 'begin', '--new', 'start'] + self.where)[0], 0)
        self.assertEqual(self.events(), [])
        for argv, why in ((['replace', path, '--old', 'nowhere', '--new', 'x'], 'count'),
                          (['replace', path, '--old', 'start', '--new', '\u4e2d'], 'not-in-encoding'),
                          (['replace', self.put('a.src', b'x begin\n'), '--old', 'begin', '--new', 'd\u00edbut'], 'ascii-file'),
                          (['replace', self.put('f.bin', b'\xff\x0a\x00\x01'), '--old', 'a', '--new', 'b'], 'not-text'),
                          (['replace', self.put('d.src', 'x\ufffd begin\n'.encode('utf-8')), '--old', 'begin', '--new', 'b'],
                           'damaged')):
            code, out = run(argv + self.where)
            self.assertEqual(code, 1, out)
            self.assertIn('REFUSED: ', out)
            self.assertEqual(self.events()[-1]['data'], {'guard': 'codepage', 'on': 'replace', 'stopped': True, 'why': why})
        with open(self.log, encoding='ascii') as f:
            text = f.read()
        self.assertNotIn(os.path.basename(path), text)                   # no path, no text of the edit
        self.assertNotIn('begin', text)

    def test_a_repair_records_what_came_back_and_what_was_left(self):
        intact = self.put('intact.src', LEGACY.encode('cp1252'))
        damaged = self.put('damaged.src', LEGACY.replace('fa\u00e7\u00e3de', 'fa\ufffd\ufffdde').encode('utf-8'))
        code, out = run(['repair', damaged, '--from', intact] + self.where)
        self.assertEqual(code, 0, out)
        (event,) = self.events()
        self.assertEqual((event['type'], event['data']), ('encoding.repaired', {'repaired': 1, 'left': 0, 'edits': 0,
                                                                                'codepage': 'cp1252'}))
        bad = self.put('bad-intact.src', 'x\ufffd\n'.encode('utf-8'))
        self.assertEqual(run(['repair', damaged, '--from', bad] + self.where)[0], 1)
        self.assertEqual(self.events()[-1]['data'], {'guard': 'codepage', 'on': 'repair', 'stopped': True,
                                                     'why': 'intact-damaged'})

    def test_a_log_that_cannot_be_written_changes_nothing_else(self):
        blocked = self.put('a-file', b'x')
        path = self.put('l.src', LEGACY.encode('cp1252'))
        code, out = run(['replace', path, '--old', 'nowhere', '--new', 'x', '--events', os.path.join(blocked, 'e.jsonl')])
        self.assertEqual(code, 1, out)
        self.assertIn('REFUSED: the text to replace occurs 0 time(s)', out)
        self.assertIn('events: guard.fired not recorded', out)

    def test_isolated_mode(self):
        self.put('src/bad.src', 'gar\ufffd\ufffdn\n'.encode('utf-8'))
        r = subprocess.run([sys.executable, '-I', os.path.join(TOOL, 'codepage.py'), 'scan', os.path.join(self.tmp, 'src')]
                           + self.where, capture_output=True, text=True, cwd=self.tmp)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertEqual(len(self.events()), 1)


if __name__ == '__main__':
    unittest.main()
