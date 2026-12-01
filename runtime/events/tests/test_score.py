"""score.py: the components of a trace and its quality, the owner's weights, the newest line and the late
line, the medians and spreads per variant, the comparison against the baseline on what both have, the
noise band, the four verdicts and the worked example of the design - and that it writes nothing."""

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
import score  # noqa: E402
import trace  # noqa: E402

# the design's own example line (trace-and-score.md)
EXAMPLE = {'trace': 1, 'session': '2026-11-04-refund-rounding', 'date': '2026-11-04', 'task': 'ORD-101', 'kind': 'bug',
           'variant': 'baseline', 'outcome': 'delivered',
           'checks': {'go_before_code': True, 'red_first': True, 'evidence_complete': True, 'retention_done': False},
           'gates': {'g1_first': 0.68, 'g2_first': 0.74, 'g2_high': 0}, 'rework': 1, 'corrections': 2,
           'cost': {'tokens': 182000, 'minutes': 95}}
# the worked example of front-and-promotion.md: (Q, cost in thousand tokens) per session
WORKED = {
    'baseline': ([0.58, 0.60, 0.61, 0.61, 0.62, 0.63, 0.65, 0.66, 0.67, 0.67, 0.68, 0.70],
                 [150, 160, 165, 165, 170, 175, 185, 190, 195, 195, 210, 230]),
    'C-3': ([0.69, 0.71, 0.72, 0.74, 0.76, 0.78], [170, 185, 190, 200, 210, 220]),
    'C-4': ([0.50, 0.53, 0.55, 0.57, 0.59, 0.61], [110, 115, 118, 122, 130, 140]),
    'C-5': ([0.57, 0.62, 0.66, 0.70, 0.75], [235, 250, 260, 280, 300]),
    'C-6': ([0.66, 0.70, 0.72], [160, 175, 190]),
}


def run(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        try:
            code = score.main(argv)
        except SystemExit as exc:
            code = exc.code
    return code, buf.getvalue()


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='ek-score-')
        self.file = os.path.join(self.tmp, 'traces.jsonl')
        self.n = 0

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def line(self, obj):
        with open(self.file, 'a', encoding='ascii', newline='') as f:
            f.write(json.dumps(obj) + chr(10))

    def trace(self, variant='baseline', kind='bug', session=None, **fields):
        self.n += 1
        obj = {'trace': 1, 'session': session or 's%d' % self.n, 'kind': kind, 'variant': variant}
        obj.update(fields)
        self.line(dict((k, v) for k, v in obj.items() if v is not None))
        return obj['session']

    def group(self, variant, qs, costs=None, kind='bug', unit='tokens'):
        """Sessions whose quality is exactly `qs` (one gate score each) and whose cost is `costs`."""
        for i, q in enumerate(qs):
            self.trace(variant, kind, gates={'g1_first': q}, cost={unit: costs[i]} if costs else None)

    def config(self, **keys):
        path = os.path.join(self.tmp, 'score.json')
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(keys, f)
        return path

    def report(self, *argv):
        code, out = run([self.file, '--json'] + list(argv))
        self.assertEqual(code, 0, out)
        return json.loads(out)


class OneTrace(Case):
    def test_the_designs_example_scores_as_the_design_says(self):
        self.line(EXAMPLE)
        self.line({'trace': 1, 'late': 'escaped', 'session': EXAMPLE['session'], 'date': '2026-12-04', 'value': 0})
        (row,) = self.report()['rows']
        parts = dict((k, round(v, 2)) for k, v in row['parts'].items())
        self.assertEqual(parts, {'G': 0.71, 'R': 0.5, 'H': 0.33, 'D': 0.75, 'E': 1.0})
        self.assertEqual(round(row['Q'], 2), 0.66)
        self.assertEqual(row['cost'], {'tokens': 182000, 'minutes': 95})

    def test_a_high_finding_caps_the_gate_quality(self):
        self.trace(gates={'g1_first': 0.9, 'g2_first': 0.8, 'g2_high': 1})
        self.trace(gates={'g2_first': 0.4, 'g2_high': 2})
        self.trace(gates={'g1_first': 0.9})
        self.assertEqual([round(r['parts']['G'], 2) for r in self.report()['rows']], [0.5, 0.4, 0.9])

    def test_escapes_are_one_half_and_zero(self):
        for value in (0, 1, 2, 5):
            self.line({'trace': 1, 'late': 'escaped', 'session': self.trace(rework=0), 'value': value})
        self.assertEqual([r['parts']['E'] for r in self.report()['rows']], [1.0, 0.5, 0.0, 0.0])

    def test_a_field_the_trace_does_not_have_gives_no_component(self):
        self.trace(rework=3)
        self.trace(checks={'scope': True, 'ledger': False})
        self.trace(outcome='abandoned')
        r = self.report()
        self.assertEqual([sorted(row['parts']) for row in r['rows']], [['R'], ['D'], []])
        self.assertEqual([row['Q'] for row in r['rows']], [0.25, 0.5, None])
        self.assertEqual((r['traces'], r['unscored']), (3, 1))

    def test_the_newest_line_of_a_session_and_the_newest_late_line_count(self):
        self.trace(session='s', rework=3)
        self.trace(session='s', rework=0, supersedes=True)
        self.line({'trace': 1, 'late': 'escaped', 'session': 's', 'value': 2})
        self.line({'trace': 1, 'late': 'escaped', 'session': 's', 'value': 0})
        (row,) = self.report()['rows']
        self.assertEqual(row['parts'], {'R': 1.0, 'E': 1.0})

    def test_lines_that_are_not_a_trace_are_counted(self):
        self.trace(rework=0)
        with open(self.file, 'a', encoding='ascii', newline='') as f:
            f.write('not json' + chr(10) + json.dumps({'trace': 2, 'session': 'x'}) + chr(10)
                    + json.dumps({'trace': 1, 'late': 'other', 'session': 'x'}) + chr(10) + chr(10))
        r = self.report()
        self.assertEqual((r['traces'], r['wrong']), (1, 3))


class Weights(Case):
    def test_without_a_file_the_weights_are_equal_and_the_report_says_so(self):
        self.line(EXAMPLE)
        code, out = run([self.file])
        self.assertIn('weights: G=1 R=1 H=1 D=1 E=1 - from the defaults (no score.json beside the traces); minimum 5', out)

    def test_the_owners_file_beside_the_traces_is_used_and_named(self):
        self.line(EXAMPLE)
        self.config(weights={'G': 2, 'H': 0}, minimum=3, decision='EVAL#1')
        code, out = run([self.file])
        self.assertIn('weights: G=2 R=1 H=0 D=1 E=1 - from score.json (EVAL#1); minimum 3', out)
        (row,) = self.report()['rows']
        g = (0.68 + 0.74) / 2
        self.assertAlmostEqual(row['Q'], (2 * g + 0.5 + 0.75) / 4)              # H weighs nothing: left out

    def test_a_configuration_that_is_wrong_is_usage(self):
        self.line(EXAMPLE)
        for keys in ({'weight': {}}, {'weights': {'Z': 1}}, {'weights': {'G': -1}}, {'minimum': 0}, {'cost': 'money'},
                     {'weights': dict((c, 0) for c in score.COMPONENTS)}, {'baseline': 7}):
            code, out = run([self.file, '--config', self.config(**keys)])
            self.assertEqual(code, 2, out)
            self.assertIn('configuration:', out)
        with open(os.path.join(self.tmp, 'score.json'), 'w') as f:
            f.write('{')
        self.assertEqual(run([self.file])[0], 2)
        self.assertEqual(run([self.file, '--config', os.path.join(self.tmp, 'none.json')])[0], 2)

    def test_a_note_key_is_allowed(self):
        self.line(EXAMPLE)
        self.assertEqual(run([self.file, '--config', self.config(_note='decided before the first candidate')])[0], 0)


class Front(Case):
    def test_the_worked_example_of_the_design(self):
        for variant, (qs, costs) in WORKED.items():
            self.group(variant, qs, [c * 1000 for c in costs])
        r = self.report()
        bug = r['kinds']['bug']
        base = bug['variants']['baseline']
        self.assertEqual((base['sessions'], round(base['Q']['median'], 2), round(base['Q']['iqr'], 2)), (12, 0.64, 0.06))
        self.assertEqual((base['C']['tokens']['median'], base['C']['tokens']['iqr']), (180000, 30000))
        self.assertEqual(list(bug['variants']), ['baseline', 'C-3', 'C-4', 'C-5', 'C-6'])
        against = bug['against_baseline']
        self.assertEqual(dict((k, v['verdict']) for k, v in against.items()),
                         {'C-3': 'promote', 'C-4': 'trade-off', 'C-5': 'reject', 'C-6': 'no evidence'})
        c3 = against['C-3']['axes']
        self.assertEqual((round(c3['Q']['delta'], 2), c3['Q']['reads'], c3['C']['delta'], c3['C']['reads']),
                         (0.09, 'better', 15000, 'equal'))
        self.assertEqual((against['C-4']['axes']['Q']['reads'], against['C-4']['axes']['C']['reads']), ('worse', 'better'))
        self.assertEqual((against['C-5']['axes']['Q']['reads'], against['C-5']['axes']['C']['reads']), ('equal', 'worse'))
        self.assertEqual((against['C-6']['why'], against['C-6']['axes']), ('under the minimum of 5 session(s)', {}))
        self.assertEqual(r['proposed'], {'C-3': 'promote', 'C-4': 'trade-off', 'C-5': 'reject', 'C-6': 'no evidence'})
        code, out = run([self.file])
        self.assertIn('  baseline     12 session(s)  Q 0.64 (0.58 - 0.70, IQR 0.06); C tokens 180000 (150000 - 230000, '
                      'IQR 30000); components: G 12', out)
        self.assertIn('  C-3 against baseline (on G; 6 and 12 session(s)): Q 0.64 -> 0.73 (+0.09), band 0.06: better; '
                      'C 180000 -> 195000 (+15000 tokens), band 30000: equal', out)
        self.assertIn('    -> promote: the candidate dominates the baseline', out)
        self.assertIn('proposed, for the owner to decide: C-3 promote; C-4 trade-off; C-5 reject; C-6 no evidence', out)

    def test_under_ten_sessions_the_band_is_half_the_range_and_inside_it_is_no_evidence(self):
        self.group('baseline', [0.60, 0.62, 0.64, 0.66, 0.70])
        self.group('C-1', [0.66, 0.67, 0.68, 0.69, 0.70])
        result = self.report()['kinds']['bug']['against_baseline']['C-1']
        self.assertAlmostEqual(result['axes']['Q']['band'], 0.05)
        self.assertEqual((result['axes']['Q']['reads'], result['verdict'], result['why']),
                         ('equal', 'no evidence', 'the difference sits inside the noise band'))
        self.assertNotIn('C', result['axes'])                                   # no cost in the traces: one axis

    def test_two_variants_are_compared_on_the_components_both_have(self):
        for q in (0.6, 0.6, 0.6, 0.6, 0.6):
            self.line({'trace': 1, 'late': 'escaped', 'value': 0, 'session': self.trace(gates={'g1_first': q})})
        self.group('C-1', [0.8, 0.8, 0.8, 0.8, 0.8])
        r = self.report()
        self.assertAlmostEqual(r['kinds']['bug']['variants']['baseline']['Q']['median'], 0.8)   # its own Q has E
        result = r['kinds']['bug']['against_baseline']['C-1']
        self.assertEqual(result['components'], ['G'])
        self.assertAlmostEqual(result['axes']['Q']['baseline'], 0.6)             # E left out of both
        self.assertEqual(result['verdict'], 'promote')

    def test_no_component_in_common_is_no_evidence(self):
        for _ in range(5):
            self.trace('baseline', rework=0)
            self.trace('C-1', checks={'scope': True})
        result = self.report()['kinds']['bug']['against_baseline']['C-1']
        self.assertEqual((result['verdict'], result['why']), ('no evidence', 'no component in common'))

    def test_cost_is_one_unit_for_both_never_a_mix(self):
        self.group('baseline', [0.6] * 5, [100, 100, 100, 100, 100], unit='minutes')
        for q in [0.6] * 5:
            self.trace('C-1', gates={'g1_first': q}, cost={'tokens': 9000, 'minutes': 50})
        result = self.report()['kinds']['bug']['against_baseline']['C-1']
        self.assertEqual((result['axes']['C']['unit'], result['axes']['C']['reads'], result['verdict']),
                         ('minutes', 'better', 'promote'))
        forced = self.report('--config', self.config(cost='tokens'))['kinds']['bug']['against_baseline']['C-1']
        self.assertNotIn('C', forced['axes'])                                   # the baseline has no tokens
        none = self.report('--config', self.config(cost='none'))['kinds']['bug']['against_baseline']['C-1']
        self.assertEqual((list(none['axes']), none['verdict']), (['Q'], 'no evidence'))

    def test_one_candidate_over_two_task_kinds(self):
        for kind, cand in (('bug', 0.9), ('change', 0.3)):
            self.group('baseline', [0.6] * 5, kind=kind)
            self.group('C-1', [cand] * 5, kind=kind)
            self.group('C-2', [0.9] * 5 if kind == 'bug' else [0.6] * 2, kind=kind)
        r = self.report()
        self.assertEqual(list(r['kinds']), ['bug', 'change'])
        self.assertEqual(r['proposed'], {'C-1': 'reject', 'C-2': 'no evidence'})   # one kind against it; one not shown yet

    def test_a_kind_with_no_baseline_and_a_trace_with_no_kind(self):
        self.group('C-1', [0.9] * 5, kind='report')
        self.trace(variant=None, rework=0)
        self.trace(kind=None, rework=0)
        r = self.report()
        self.assertEqual((r['ungrouped'], r['kinds']['report']['against_baseline'], r['proposed']), (2, {}, {}))
        code, out = run([self.file])
        self.assertIn('no "baseline" session of this kind: nothing to compare with', out)
        self.assertIn('2 with no kind or no variant (in no comparison)', out)

    def test_another_name_for_the_baseline(self):
        self.group('kit-0.8', [0.6] * 5)
        self.group('C-1', [0.9] * 5)
        r = self.report('--config', self.config(baseline='kit-0.8'))
        self.assertEqual(r['proposed'], {'C-1': 'promote'})


class Command(Case):
    def test_the_traces_are_listed_the_worst_first(self):
        self.trace(session='good', gates={'g1_first': 0.9}, cost={'tokens': 1000})
        self.trace(session='bad', gates={'g1_first': 0.3})
        self.trace(session='none')
        code, out = run([self.file, '--traces'])
        self.assertEqual(code, 0, out)
        listed = out[out.index('traces, the worst first'):].splitlines()[1:]
        self.assertEqual([x.split()[0] for x in listed], ['bad', 'good', 'none'])
        self.assertIn('good  bug / baseline  Q 0.90  (G 0.90)  1000 tokens', out)
        self.assertIn('none  bug / baseline  Q -  (no component)  no cost', out)

    def test_it_writes_nothing(self):
        self.group('baseline', [0.6] * 5)
        before = sorted(os.listdir(self.tmp)), os.path.getsize(self.file)
        run([self.file])
        run([self.file, '--json', '--traces'])
        self.assertEqual((sorted(os.listdir(self.tmp)), os.path.getsize(self.file)), before)

    def test_a_missing_file_is_usage(self):
        self.assertEqual(run([os.path.join(self.tmp, 'none.jsonl')])[0], 2)

    def test_the_tracers_line_is_scored_in_isolated_mode(self):
        log = os.path.join(self.tmp, 'events.jsonl')
        for kind, data in (('gate.scored', {'gate': 'socratic', 'pass': 1, 'score': 0.6, 'passed': False}),
                           ('gate.scored', {'gate': 'adversarial', 'pass': 1, 'score': 0.8, 'passed': True, 'high': 0}),
                           ('step.released', {'done': True, 'minutes': 120}),
                           ('session.closed', {'kind': 'bug', 'outcome': 'delivered',
                                               'checks': {'scope': 'ok', 'ledger': 'findings', 'memory': 'skipped'}})):
            events.emit(log, kind, session='s1', project='acme-api', data=data)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(trace.main([log, '--variant', 'baseline']), 0)
        r = subprocess.run([sys.executable, '-I', os.path.join(TOOL, 'score.py'), self.file, '--json'], capture_output=True,
                           text=True, cwd=self.tmp)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        (row,) = json.loads(r.stdout)['rows']
        self.assertEqual(dict((k, round(v, 2)) for k, v in row['parts'].items()), {'G': 0.7, 'R': 0.5, 'D': 0.5})
        self.assertEqual((round(row['Q'], 2), row['cost']), (0.57, {'minutes': 120}))


if __name__ == '__main__':
    unittest.main()
