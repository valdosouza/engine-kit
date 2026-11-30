"""codepage.py: detection by the bytes, the scan for U+FFFD, the byte-level replace that keeps every
other byte and the file's line endings, its refusals, and the repair from an intact copy by the
dictionary technique."""

import contextlib
import io
import os
import shutil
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


if __name__ == '__main__':
    unittest.main()
