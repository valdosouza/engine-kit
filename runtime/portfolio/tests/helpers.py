"""Shared helpers of the checker tests: builders for a project file, a milestones file and a
notes file of a fictional portfolio, a scratch data folder, and the checker run in-process
with --json. Everything happens under one temporary folder."""

import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.dirname(HERE)
if TOOL not in sys.path:
    sys.path.insert(0, TOOL)

import check_tree  # noqa: E402

EXAMPLE = os.path.join(TOOL, 'example')
TODAY = '2026-03-20'

CHARTER = ['Product', 'Repository', 'Result', 'Done criterion', 'External deadline', 'Current tree',
           'Out of scope', 'Fronts', 'People']


def subject(code, deps='-'):
    return '### %s / Subject %s\n\n- **Result**: one result\n- **Depends on**: %s\n- **Fronts**: prompts/front.md\n\n' % (
        code, code, deps)


def stage(sid, process='-', deps='-'):
    return '#### %s / Stage %s\n\n- **Depends on**: %s\n- **Process**: %s\n\n' % (sid, sid, deps, process)


def step(sid, tasks, est='2', deps='-', process=None):
    """tasks: a list of (required proof, recorded proof); ids are numbered T1, T2, ..."""
    out = '##### %s / Step %s\n\n' % (sid, sid)
    if est is not None:
        out += '- **Estimate**: %s\n' % est
    out += '- **Depends on**: %s\n' % deps
    if process is not None:
        out += '- **Process**: %s\n' % process
    out += '\n'
    if tasks:
        out += '| Task | What is proved | Required proof | Recorded proof |\n|---|---|---|---|\n'
        for i, (required, proof) in enumerate(tasks, 1):
            out += '| %s.T%d | something checkable | %s | %s |\n' % (sid, i, required, proof)
    return out + '\n'


def project(name, tree, progress=(), questions=(), updated='2026-03-19 - test session'):
    lines = ['# %s - charter' % name, '', '**Scope**: method', '**Updated**: %s' % updated, '', '## Charter', '']
    lines += ['- **%s**: x' % f for f in CHARTER]
    lines += ['', '## Tree v1', '', tree.rstrip('\n'), '',
              '## Progress', '', '| Date | Item | Type | What | Resolves |', '|---|---|---|---|---|']
    lines += ['| %s |' % ' | '.join(r) for r in progress]
    lines += ['', '## Open questions', '', '| Id | Question | Where | Holds | Deadline | Gate |', '|---|---|---|---|---|---|']
    lines += ['| %s |' % ' | '.join(r) for r in questions]
    lines += ['', '## Future', '', '| Id | Improvement | Origin | Reference to what was delivered |', '|---|---|---|---|',
              '', '## Change requests', '', '| CR | Finding | Evidence | Decision | Tree version |', '|---|---|---|---|---|', '']
    return '\n'.join(lines)


def milestone(mid, items, deadline='2026-04-10', slice_='-', after=None):
    out = '## %s / Milestone %s\n\n- **Deadline**: %s\n- **Deadline source**: owner decision\n- **Result**: one result\n' % (
        mid, mid, deadline)
    if after:
        out += '- **After**: %s\n' % after
    else:
        out += '- **Minimum**: the minimum\n- **Cut**: the cut\n'
    out += '- **Slice**: %s\n\n| Item | Why this item counts |\n|---|---|\n' % slice_
    out += ''.join('| %s | because |\n' % i for i in items)
    return out + '\n'


def milestones(*blocks):
    return '# Portfolio milestones\n\n**Scope**: method\n**Updated**: 2026-03-15 - test\n\n' + ''.join(blocks)


def run(argv):
    """The checker's main() in-process: (exit code, stdout + stderr)."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        try:
            code = check_tree.main(argv)
        except SystemExit as exc:  # argparse errors
            code = exc.code
    return code, buf.getvalue()


class Scratch(unittest.TestCase):
    """A test case with its own data folder."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='ek-portfolio-')
        self.data = os.path.join(self.tmp, 'data')
        os.makedirs(self.data)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, name, text, folder=None):
        path = os.path.join(folder or self.data, name)
        with open(path, 'w', encoding='utf-8', newline='\n') as handle:
            handle.write(text)
        return path

    def add(self, name, tree, **kw):
        return self.write(name + '.md', project(name, tree, **kw))

    def check(self, today=TODAY, notes=None, capacity=None):
        """Run with --json: (exit code, parsed output)."""
        argv = [self.data, '--json', '--today', today]
        if notes:
            argv += ['--notes', notes]
        if capacity is not None:
            argv += ['--capacity', str(capacity)]
        code, out = run(argv)
        try:
            return code, json.loads(out)
        except ValueError:
            self.fail('not JSON:\n' + out)

    @staticmethod
    def item(data, proj, iid):
        return data['projects'][proj]['items'][iid]

    def assertMessage(self, messages, *parts):
        hit = [m for m in messages if all(p in m for p in parts)]
        self.assertTrue(hit, 'no message with %r in:\n%s' % (parts, '\n'.join(messages)))

    def assertNoMessage(self, messages, *parts):
        hit = [m for m in messages if all(p in m for p in parts)]
        self.assertFalse(hit, 'unexpected message with %r: %s' % (parts, hit))
