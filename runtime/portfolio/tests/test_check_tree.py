"""check_tree.py: the six-rung ladder, pending decisions and their propagation, dependencies,
impeded and stopped, dates and velocity, the milestone's critical path, stock, coverage and
light, the silent-project alert, every format error, and the shipped example."""

import os
import subprocess
import sys
import unittest

from helpers import (EXAMPLE, TOOL, Scratch, milestone, milestones, project, run, stage, step, subject)

API = 'acme-api'
WEB = 'acme-web'


class Ladder(Scratch):
    def rung(self, tasks, process_stage='-', process_step=None, name='ORD.E1.P1'):
        self.add(API, subject('ORD') + stage('ORD.E1', process_stage) + step(name, tasks, process=process_step))
        code, data = self.check()
        self.assertEqual(code, 0, data['errors'])
        return self.item(data, API, name), data

    def test_every_counted_task_proved_is_done(self):
        it, _ = self.rung([('decision recorded', 'D-1'), ('document', 'notes.md section 2')])
        self.assertEqual(it['rung'], 6)
        self.assertTrue(it['done'])
        self.assertEqual(it['pending_proofs'], [])

    def test_test_and_commit_make_a_code_step_done_with_a_pending_walk_through(self):
        it, data = self.rung([('commit', 'abc123'), ('unit test', 'test_x passes'), ('owner walk-through', '-')])
        self.assertEqual(it['rung'], 6)
        self.assertTrue(it['done'])
        self.assertEqual(it['pending_proofs'], ['ORD.E1.P1.T3'])
        self.assertMessage(data['warnings'], 'ORD.E1.P1', 'pending proof: owner walk-through')

    def test_a_suite_alone_confirms_the_test_without_a_commit_task(self):
        it, _ = self.rung([('suite', 'acme 10/10'), ('customer check', '-')])
        self.assertTrue(it['done'])

    def test_commit_without_test_stays_code_written(self):
        it, _ = self.rung([('commit', 'abc123'), ('unit test', '-')])
        self.assertEqual(it['rung'], 4)
        self.assertFalse(it['done'])

    def test_a_test_proof_with_a_missing_automated_test_is_code_tested(self):
        it, _ = self.rung([('commit', 'abc123'), ('unit test', 'ok'), ('suite', '-')])
        self.assertEqual(it['rung'], 5)
        self.assertFalse(it['done'])

    def test_test_proof_with_commit_at_dash_is_code_tested_and_warned(self):
        it, data = self.rung([('commit', '-'), ('unit test', 'ok')])
        self.assertEqual(it['rung'], 5)
        self.assertMessage(data['warnings'], 'ORD.E1.P1.T1 (commit)', 'already has a test proof')

    def test_a_walk_through_alone_reaches_code_tested_while_a_task_is_missing(self):
        it, _ = self.rung([('document', '-'), ('owner walk-through', 'section 4')])
        self.assertEqual(it['rung'], 5)

    def test_an_external_production_acceptance_counts_as_the_confirmed_test(self):
        it, _ = self.rung([('build', 'v1.2'), ('external acceptance (production)', 'protocol 77'),
                           ('customer check', '-')])
        self.assertTrue(it['done'])

    def test_a_missing_decision_is_decision_to_take(self):
        it, _ = self.rung([('decision recorded', '-'), ('commit', '-')], process_stage='docs/d.md section 1')
        self.assertEqual(it['rung'], 1)
        self.assertTrue(it['to_decide'])
        self.assertEqual(it['tasks_to_decide'], ['ORD.E1.P1.T1', 'ORD.E1.P1.T2'])

    def test_process_on_the_stage_or_the_step_is_process_known(self):
        it, _ = self.rung([('commit', '-')], process_stage='docs/d.md section 1')
        self.assertEqual(it['rung'], 3)

    def test_process_on_the_step_only_is_process_known(self):
        it, _ = self.rung([('commit', '-')], process_step='docs/d.md section 2')
        self.assertEqual(it['rung'], 3)

    def test_nothing_proved_and_no_process_is_decision_taken(self):
        it, _ = self.rung([('commit', '-')])
        self.assertEqual(it['rung'], 2)
        self.assertTrue(it['ready'])

    def test_published_stays_outside_the_ladder_and_is_listed(self):
        it, data = self.rung([('commit', 'abc'), ('suite', 'ok'), ('published', '-')])
        self.assertTrue(it['done'])
        self.assertTrue(it['pending_publication'])
        self.assertMessage(data['warnings'], 'pending publication')

    def test_the_photo_rung_is_compared_with_the_derived_one(self):
        self.add(API, subject('ORD') + stage('ORD.E1') + step('ORD.E1.P1', [('commit', 'abc'), ('unit test', '-')]),
                 progress=[('2026-03-01', 'ORD.E1.P1', 'photo', 'code tested - suite log', '-')])
        _, data = self.check()
        self.assertMessage(data['warnings'], 'photo says rung 5', 'derives 4')
        self.assertEqual(self.item(data, API, 'ORD.E1.P1')['start'], '2026-03-01')

    def test_an_unreadable_photo_is_warned(self):
        self.add(API, subject('ORD') + stage('ORD.E1') + step('ORD.E1.P1', [('commit', 'abc'), ('unit test', '-')]),
                 progress=[('2026-03-01', 'ORD.E1.P1', 'photo', 'somewhere - a log', '-')])
        _, data = self.check()
        self.assertMessage(data['warnings'], 'without a readable rung')

    def test_code_without_a_clock_is_warned(self):
        it, data = self.rung([('commit', 'abc'), ('unit test', '-')])
        self.assertMessage(data['warnings'], 'no clock')

    def test_code_before_the_process_after_the_photograph_is_an_alert(self):
        tree = (subject('ORD') + stage('ORD.E1') + step('ORD.E1.P1', [('commit', 'abc'), ('unit test', '-')])
                + step('ORD.E1.P2', [('commit', 'abc'), ('unit test', '-')]))
        self.add(API, tree, progress=[('2026-03-01', 'ORD.E1.P1', 'photo', '4 - log', '-'),
                                      ('2026-03-10', 'ORD.E1.P2', 'started', 'go', '-')])
        _, data = self.check(today='2026-03-11')
        self.assertMessage(data['alerts'], 'ORD.E1.P2 code before the process')
        self.assertNoMessage(data['alerts'], 'ORD.E1.P1 code before the process')

    def test_code_started_before_the_photograph_is_not_accused(self):
        tree = (subject('ORD') + stage('ORD.E1') + step('ORD.E1.P1', [('commit', 'abc'), ('unit test', '-')])
                + step('ORD.E1.P2', [('commit', 'abc'), ('unit test', '-')]))
        self.add(API, tree, progress=[('2026-02-20', 'ORD.E1.P2', 'started', 'go', '-'),
                                      ('2026-03-01', 'ORD.E1.P1', 'photo', '4 - log', '-')])
        _, data = self.check(today='2026-03-02')
        self.assertNoMessage(data['alerts'], 'code before the process')


class PendingDecision(Scratch):
    def test_a_pending_decision_propagates_to_a_step_without_code(self):
        tree = (subject('AUTH') + stage('AUTH.E1') + step('AUTH.E1.P1', [('decision recorded', '-')])
                + step('AUTH.E1.P2', [('commit', '-')], deps='AUTH.E1.P1', process='docs/x.md'))
        self.add(API, tree)
        _, data = self.check()
        it = self.item(data, API, 'AUTH.E1.P2')
        self.assertEqual(it['rung'], 1)
        self.assertEqual(it['pending_around'], ['acme-api:AUTH.E1.P1'])
        self.assertTrue(it['stopped'])
        self.assertFalse(it['ready'])

    def test_a_step_with_code_keeps_its_rung_and_counts_to_decide(self):
        self.add(API, subject('AUTH') + stage('AUTH.E1') + step('AUTH.E1.P1', [('decision recorded', '-')]))
        self.add('orders-sync', subject('SYNC') + stage('SYNC.E1')
                 + step('SYNC.E1.P1', [('commit', 'abc'), ('unit test', '-')], deps='acme-api:AUTH.E1.P1'),
                 progress=[('2026-03-18', 'SYNC.E1.P1', 'started', 'go', '-')])
        _, data = self.check()
        it = self.item(data, 'orders-sync', 'SYNC.E1.P1')
        self.assertEqual(it['rung'], 4)
        self.assertTrue(it['to_decide'])
        self.assertEqual(data['projects']['orders-sync']['summary']['to_decide'], 1)

    def test_it_propagates_only_through_an_unmet_dependency(self):
        tree = (subject('AUTH') + stage('AUTH.E1')
                + step('AUTH.E1.P1', [('decision recorded', '-'), ('document', 'notes.md')])
                + step('AUTH.E1.P2', [('commit', '-')], deps='AUTH.E1.P1.T2'))
        self.add(API, tree)
        _, data = self.check()
        it = self.item(data, API, 'AUTH.E1.P2')
        self.assertFalse(it['to_decide'])
        self.assertEqual(it['rung'], 2)
        self.assertTrue(it['ready'])

    def test_a_decision_question_holding_a_stage_holds_its_steps(self):
        tree = subject('INV') + stage('INV.E2') + step('INV.E2.P1', [('commit', '-')]) + step('INV.E2.P2', [('commit', '-')])
        self.add(WEB, tree, questions=[('Q1', 'Which layout?', 'front.md', 'INV.E2', '-', 'structural')])
        _, data = self.check()
        for sid in ('INV.E2.P1', 'INV.E2.P2'):
            it = self.item(data, WEB, sid)
            self.assertEqual(it['rung'], 1)
            self.assertEqual([q['id'] for q in it['questions']], ['Q1'])

    def test_record_gates_hold_nothing(self):
        tree = subject('INV') + stage('INV.E2') + step('INV.E2.P1', [('commit', '-')])
        for gate in ('local', 'suspicion', 'optimisation'):
            self.add(WEB, tree, questions=[('Q1', 'Something?', 'front.md', 'INV.E2.P1', '-', gate)])
            _, data = self.check()
            self.assertFalse(self.item(data, WEB, 'INV.E2.P1')['to_decide'], gate)

    def test_a_question_from_another_project_holds_the_step(self):
        self.add(API, subject('ORD') + stage('ORD.E1') + step('ORD.E1.P1', [('commit', '-')]))
        self.add(WEB, subject('INV') + stage('INV.E1') + step('INV.E1.P1', [('commit', '-')]),
                 questions=[('Q9', 'Cross?', 'front.md', 'acme-api:ORD.E1.P1', '-', 'decision')])
        _, data = self.check()
        self.assertTrue(self.item(data, API, 'ORD.E1.P1')['to_decide'])

    def test_a_question_holding_a_done_step_is_warned(self):
        self.add(API, subject('ORD') + stage('ORD.E1') + step('ORD.E1.P1', [('document', 'x.md')]),
                 questions=[('Q1', 'Late?', 'front.md', 'ORD.E1.P1', '-', 'decision')])
        _, data = self.check()
        self.assertFalse(self.item(data, API, 'ORD.E1.P1')['to_decide'])
        self.assertMessage(data['warnings'], 'question Q1', 'holds a done step')

    def test_holds_on_a_project_without_a_file_is_a_warning(self):
        self.add(API, subject('ORD') + stage('ORD.E1') + step('ORD.E1.P1', [('commit', '-')]),
                 questions=[('Q1', 'Other?', 'front.md', 'billing:BIL.E1', '-', 'decision')])
        code, data = self.check()
        self.assertEqual(code, 0)
        self.assertMessage(data['warnings'], 'project "billing" has no file yet')


class Dependencies(Scratch):
    def test_an_open_step_dependency_leaves_the_step_waiting(self):
        self.add(API, subject('ORD') + stage('ORD.E1') + step('ORD.E1.P1', [('commit', 'abc'), ('unit test', '-')]),
                 progress=[('2026-03-18', 'ORD.E1.P1', 'started', 'go', '-')])
        self.add(WEB, subject('INV') + stage('INV.E1', 'docs/i.md') + step('INV.E1.P1', [('commit', '-')],
                                                                         deps='acme-api:ORD.E1.P1'))
        _, data = self.check()
        it = self.item(data, WEB, 'INV.E1.P1')
        self.assertEqual(it['rung'], 3, 'an unmet dependency does not change the rung')
        self.assertTrue(it['waiting'])
        self.assertFalse(it['ready'])
        self.assertEqual(it['dependencies'][0]['met'], False)

    def test_a_done_step_dependency_is_met(self):
        self.add(API, subject('ORD') + stage('ORD.E1') + step('ORD.E1.P1', [('commit', 'abc'), ('suite', 'ok')]))
        self.add(WEB, subject('INV') + stage('INV.E1') + step('INV.E1.P1', [('commit', '-')], deps='acme-api:ORD.E1.P1'))
        _, data = self.check()
        it = self.item(data, WEB, 'INV.E1.P1')
        self.assertFalse(it['waiting'])
        self.assertTrue(it['ready'])

    def test_a_stage_dependency_needs_every_step_below_done(self):
        tree = (subject('ORD') + stage('ORD.E1') + step('ORD.E1.P1', [('document', 'x')])
                + step('ORD.E1.P2', [('document', '-')]) + stage('ORD.E2')
                + step('ORD.E2.P1', [('commit', '-')], deps='ORD.E1'))
        self.add(API, tree)
        _, data = self.check()
        self.assertTrue(self.item(data, API, 'ORD.E2.P1')['waiting'])

    def test_a_dependency_is_inherited_from_the_stage(self):
        tree = (subject('ORD') + stage('ORD.E1') + step('ORD.E1.P1', [('commit', '-')])
                + stage('ORD.E2', deps='ORD.E1.P1') + step('ORD.E2.P1', [('commit', '-')]))
        self.add(API, tree)
        _, data = self.check()
        dep = self.item(data, API, 'ORD.E2.P1')['dependencies'][0]
        self.assertEqual(dep['inherited_from'], 'ORD.E2')
        self.assertFalse(dep['met'])


class ImpededAndStopped(Scratch):
    def test_an_open_impediment_impedes_and_resolved_closes_it(self):
        tree = subject('SYNC') + stage('SYNC.E1') + step('SYNC.E1.P1', [('commit', '-')]) + step('SYNC.E1.P2', [('commit', '-')])
        self.add('orders-sync', tree, progress=[
            ('2026-03-03', 'SYNC.E1.P1', 'impediment', 'db refused the user', 'owner A'),
            ('2026-03-04', 'SYNC.E1.P1', 'resolved', 'granted', '-'),
            ('2026-03-12', 'SYNC.E1.P2.T1', 'impediment', 'queue down', 'the vendor')])
        _, data = self.check()
        self.assertFalse(self.item(data, 'orders-sync', 'SYNC.E1.P1')['impeded'])
        it = self.item(data, 'orders-sync', 'SYNC.E1.P2')
        self.assertTrue(it['impeded'])
        self.assertTrue(it['stopped'])
        self.assertFalse(it['ready'])
        self.assertEqual(it['impeded_by'][0]['resolves'], 'the vendor')

    def test_an_impeded_dependency_folds_up(self):
        tree = (subject('SYNC') + stage('SYNC.E1') + step('SYNC.E1.P1', [('commit', '-')])
                + step('SYNC.E1.P2', [('commit', '-')], deps='SYNC.E1.P1'))
        self.add('orders-sync', tree, progress=[('2026-03-12', 'SYNC.E1.P1', 'impediment', 'down', 'vendor')])
        _, data = self.check()
        it = self.item(data, 'orders-sync', 'SYNC.E1.P2')
        self.assertTrue(it['impeded'])
        self.assertEqual(it['impeded_by'][0]['where'], 'orders-sync:SYNC.E1.P1')

    def test_an_impediment_on_a_stage_goes_down_to_its_steps(self):
        tree = subject('SYNC') + stage('SYNC.E1') + step('SYNC.E1.P1', [('commit', '-')])
        self.add('orders-sync', tree, progress=[('2026-03-12', 'SYNC.E1', 'impediment', 'down', 'vendor')])
        _, data = self.check()
        self.assertTrue(self.item(data, 'orders-sync', 'SYNC.E1.P1')['impeded'])
        self.assertMessage(data['warnings'], 'progress "impediment" on SYNC.E1 (a stage)')

    def test_stopped_counts_to_decide_and_impeded_once(self):
        tree = (subject('SYNC') + stage('SYNC.E1')
                + step('SYNC.E1.P1', [('decision recorded', '-')])
                + step('SYNC.E1.P2', [('commit', '-')])
                + step('SYNC.E1.P3', [('commit', '-')]))
        self.add('orders-sync', tree, progress=[
            ('2026-03-12', 'SYNC.E1.P1', 'impediment', 'away', 'owner'),
            ('2026-03-12', 'SYNC.E1.P2', 'impediment', 'down', 'vendor')])
        _, data = self.check()
        s = data['projects']['orders-sync']['summary']
        self.assertEqual((s['to_decide'], s['impeded'], s['stopped'], s['ready']), (1, 2, 2, 1))


class DatesAndVelocity(Scratch):
    def done_step(self, sid, est, start, end):
        return (step(sid, [('document', 'x')], est=est),
                [(start, sid, 'started', 'go', '-'), (end, sid, 'done', 'ok', '-')])

    def test_velocity_uses_the_range_midpoint_and_sums(self):
        a, pa = self.done_step('ORD.E1.P1', '2-4', '2026-03-01', '2026-03-05')
        b, pb = self.done_step('ORD.E1.P2', '1', '2026-03-05', '2026-03-07')
        self.add(API, subject('ORD') + stage('ORD.E1') + a + b, progress=pa + pb)
        _, data = self.check()
        v = data['projects'][API]['velocity']
        self.assertEqual((v['steps'], v['real'], v['estimated']), (2, 6.0, 4.0))
        self.assertAlmostEqual(v['factor'], 1.5)

    def test_real_days_have_a_floor_of_one(self):
        a, pa = self.done_step('ORD.E1.P1', '2', '2026-03-05', '2026-03-05')
        self.add(API, subject('ORD') + stage('ORD.E1') + a, progress=pa)
        _, data = self.check()
        self.assertEqual(self.item(data, API, 'ORD.E1.P1')['real_days'], 1)
        self.assertAlmostEqual(data['projects'][API]['velocity']['factor'], 0.5)

    def test_late_forecast_and_days_left(self):
        a, pa = self.done_step('ORD.E1.P1', '2', '2026-03-01', '2026-03-05')   # velocity 2.0
        tree = subject('ORD') + stage('ORD.E1') + a + step('ORD.E1.P2', [('commit', '-')], est='2-3')
        self.add(API, tree, progress=pa + [('2026-03-10', 'ORD.E1.P2', 'started', 'go', '-')])
        _, data = self.check(today='2026-03-20')
        it = self.item(data, API, 'ORD.E1.P2')
        self.assertEqual(it['days_open'], 10)
        self.assertTrue(it['late'])
        self.assertMessage(data['alerts'], 'ORD.E1.P2 late', 'open for 10 days')
        p = data['projects'][API]
        self.assertEqual(p['summary']['days_left'], [2, 3])
        self.assertEqual(p['forecast'], ['2026-03-24', '2026-03-26'])

    def test_done_without_a_done_line_when_it_had_a_clock_is_warned(self):
        self.add(API, subject('ORD') + stage('ORD.E1') + step('ORD.E1.P1', [('document', 'x')]),
                 progress=[('2026-03-01', 'ORD.E1.P1', 'started', 'go', '-')])
        _, data = self.check()
        self.assertMessage(data['warnings'], 'done step without `done`')

    def test_a_done_line_on_a_step_the_count_sees_open_is_warned(self):
        self.add(API, subject('ORD') + stage('ORD.E1') + step('ORD.E1.P1', [('document', '-')]),
                 progress=[('2026-03-01', 'ORD.E1.P1', 'done', 'ok', '-')])
        _, data = self.check()
        self.assertMessage(data['warnings'], 'has `done`', 'does not see it done')


class CriticalPath(Scratch):
    def setUp(self):
        super().setUp()
        tree = (subject('ORD') + stage('ORD.E1') + step('ORD.E1.P1', [('commit', '-')], est='2-3')
                + step('ORD.E1.P2', [('commit', '-')], est='2-4', deps='ORD.E1.P1')
                + stage('ORD.E2') + step('ORD.E2.P1', [('commit', '-')], est='1'))
        self.add(API, tree)

    def fit(self, deadline):
        self.write('milestones.md', milestones(milestone('M1', ['acme-api:ORD.E1.P2', 'acme-api:ORD.E2'],
                                                         deadline=deadline)))
        code, data = self.check(today='2026-03-20')
        self.assertEqual(code, 0, data['errors'])
        return data['milestones'][0], data

    def test_fits(self):
        mk, data = self.fit('2026-03-30')
        self.assertEqual((mk['critical_path']['min'], mk['critical_path']['max']), (4, 7))
        self.assertEqual(mk['critical_path']['chain'], ['acme-api:ORD.E1.P1', 'acme-api:ORD.E1.P2'])
        self.assertEqual(mk['critical_path']['outside'], ['acme-api:ORD.E1.P1'])
        self.assertEqual(mk['fit'], 'fits')
        self.assertNoMessage(data['alerts'], 'M1')

    def test_may_not_fit(self):
        mk, data = self.fit('2026-03-25')
        self.assertEqual(mk['fit'], 'may not fit')
        self.assertMessage(data['alerts'], 'M1 may not fit')

    def test_does_not_fit(self):
        mk, data = self.fit('2026-03-23')
        self.assertEqual(mk['fit'], 'does not fit')
        self.assertMessage(data['alerts'], 'M1 does not fit')

    def test_to_decide_has_no_fit(self):
        mk, _ = self.fit('to decide')
        self.assertIsNone(mk['fit'])
        self.assertFalse(mk['active'])


class StockAndLight(Scratch):
    def setUp(self):
        super().setUp()
        tree = (subject('ORD') + stage('ORD.E1') + step('ORD.E1.P1', [('commit', '-')], est='1-3')
                + step('ORD.E1.P2', [('decision recorded', '-')], est='4'))
        self.add(API, tree)

    def light(self, capacity, slice_='100%', today='2026-03-20'):
        self.write('milestones.md', milestones(milestone('M1', ['acme-api:ORD.E1'], slice_=slice_)))
        _, data = self.check(today=today, capacity=capacity)
        return data['milestones'][0], data

    def test_stock_counts_ready_days_and_reports_to_decide(self):
        mk, _ = self.light(1)
        self.assertEqual((mk['ready_steps'], mk['ready_days'], mk['stock']), (1, [1, 3], 2.0))
        self.assertEqual((mk['to_decide_steps'], mk['to_decide_days']), (1, [4, 4]))

    def test_coverage_two_is_green(self):
        mk, _ = self.light(1)
        self.assertAlmostEqual(mk['coverage'], 2.0)
        self.assertEqual(mk['light'], 'green')

    def test_coverage_just_below_two_is_amber(self):
        mk, _ = self.light(1.5)
        self.assertEqual(mk['light'], 'amber')

    def test_coverage_one_is_amber(self):
        mk, data = self.light(2)
        self.assertAlmostEqual(mk['coverage'], 1.0)
        self.assertEqual(mk['light'], 'amber')
        self.assertNoMessage(data['alerts'], 'RED')

    def test_coverage_below_one_is_red_and_an_alert(self):
        mk, data = self.light(2.5)
        self.assertAlmostEqual(mk['coverage'], 0.8)
        self.assertEqual(mk['light'], 'red')
        self.assertMessage(data['alerts'], 'M1 RED', 'coverage 0.80')

    def test_the_slice_segment_of_today_applies(self):
        mk, _ = self.light(1, slice_='50% until 2026-03-19 / 100%')
        self.assertAlmostEqual(mk['slice_today'], 1.0)
        mk, _ = self.light(1, slice_='50% until 2026-03-20 / 100%')
        self.assertAlmostEqual(mk['slice_today'], 0.5)
        self.assertAlmostEqual(mk['coverage'], 4.0)

    def test_no_slice_or_zero_slice_has_no_light(self):
        for s in ('-', '0% until 2026-03-31 / 50%'):
            mk, _ = self.light(1, slice_=s)
            self.assertIsNone(mk['coverage'], s)
            self.assertIsNone(mk['light'], s)

    def test_the_portfolio_velocity_corrects_the_consumption(self):
        self.add(WEB, subject('INV') + stage('INV.E1') + step('INV.E1.P1', [('document', 'x')], est='2'),
                 progress=[('2026-03-01', 'INV.E1.P1', 'started', 'go', '-'), ('2026-03-05', 'INV.E1.P1', 'done', 'ok', '-')])
        mk, _ = self.light(1)       # velocity 4 / 2 = 2: consumption 1 x 1 / 2
        self.assertAlmostEqual(mk['consumption'], 0.5)
        self.assertAlmostEqual(mk['coverage'], 4.0)

    def test_a_bad_slice_is_an_error(self):
        _, data = self.light(1, slice_='50% until 2026-03-31 / 40% until 2026-03-01 / 10%')
        self.assertMessage(data['errors'], 'the dates must grow')


class SilentProject(Scratch):
    def setUp(self):
        super().setUp()
        self.add(API, subject('ORD') + stage('ORD.E1') + step('ORD.E1.P1', [('commit', '-')]), updated='2026-01-01 - x')
        self.notes = os.path.join(self.tmp, 'notes.md')

    def note(self, date):
        self.write('notes.md', '# Notes\n\n**Scope**: method\n\n%s / s-1 / acme-api ORD / done: x / pending: y / resume: z\n'
                   % date, folder=self.tmp)

    def in_milestone(self):
        self.write('milestones.md', milestones(milestone('M1', ['acme-api:ORD.E1'], deadline='2026-06-01')))

    def test_seven_days_on_an_active_milestone(self):
        self.in_milestone()
        self.note('2026-03-13')
        _, data = self.check(notes=self.notes)
        p = data['projects'][API]
        self.assertEqual((p['days_silent'], p['silent_limit'], p['note_source']), (7, 7, 'note'))
        self.assertNoMessage(data['alerts'], 'silent')
        self.note('2026-03-12')
        _, data = self.check(notes=self.notes)
        self.assertMessage(data['alerts'], 'acme-api: silent for 8 days', 'on an active milestone, limit 7')

    def test_thirty_days_off_milestones(self):
        self.note('2026-02-18')
        _, data = self.check(notes=self.notes)
        self.assertEqual(data['projects'][API]['silent_limit'], 30)
        self.assertNoMessage(data['alerts'], 'silent')
        self.note('2026-02-17')
        _, data = self.check(notes=self.notes)
        self.assertMessage(data['alerts'], 'silent for 31 days', 'off milestones, limit 30')

    def test_without_a_note_the_tree_updated_date_counts(self):
        _, data = self.check()
        p = data['projects'][API]
        self.assertEqual((p['note_source'], p['last_note']), ('tree', '2026-01-01'))
        self.assertMessage(data['alerts'], 'no front note; tree updated on 2026-01-01')
        self.assertMessage(data['warnings'], 'no notes file given')

    def test_a_project_with_every_step_done_is_never_silent(self):
        self.add(API, subject('ORD') + stage('ORD.E1') + step('ORD.E1.P1', [('document', 'x')]), updated='2026-01-01 - x')
        _, data = self.check()
        self.assertNoMessage(data['alerts'], 'silent')


class FormatErrors(Scratch):
    def errors_of(self, tree, **kw):
        self.add(API, tree, **kw)
        code, data = self.check()
        self.assertEqual(code, 1, 'a format error exits 1')
        return data['errors']

    def test_duplicate_id(self):
        errs = self.errors_of(subject('ORD') + stage('ORD.E1') + step('ORD.E1.P1', [('commit', '-')])
                              + step('ORD.E1.P1', [('commit', '-')]))
        self.assertMessage(errs, 'duplicate id ORD.E1.P1')

    def test_orphan_id(self):
        errs = self.errors_of(subject('ORD') + step('ORD.E1.P1', [('commit', '-')]))
        self.assertMessage(errs, 'orphan id ORD.E1.P1')

    def test_unknown_dependency(self):
        errs = self.errors_of(subject('ORD') + stage('ORD.E1') + step('ORD.E1.P1', [('commit', '-')], deps='ORD.E9.P1'))
        self.assertMessage(errs, 'unknown dependency', 'ORD.E9.P1')

    def test_a_dependency_off_the_format(self):
        errs = self.errors_of(subject('ORD') + stage('ORD.E1') + step('ORD.E1.P1', [('commit', '-')], deps='the API'))
        self.assertMessage(errs, 'reference off the format')

    def test_circular_dependency(self):
        errs = self.errors_of(subject('ORD') + stage('ORD.E1')
                              + step('ORD.E1.P1', [('commit', '-')], deps='ORD.E1.P2')
                              + step('ORD.E1.P2', [('commit', '-')], deps='ORD.E1.P1'))
        self.assertMessage(errs, 'circular dependency', 'acme-api:ORD.E1.P1', 'acme-api:ORD.E1.P2')

    def test_step_without_task(self):
        errs = self.errors_of(subject('ORD') + stage('ORD.E1') + step('ORD.E1.P1', []))
        self.assertMessage(errs, 'step ORD.E1.P1 without tasks')

    def test_open_step_without_estimate(self):
        errs = self.errors_of(subject('ORD') + stage('ORD.E1') + step('ORD.E1.P1', [('commit', '-')], est=None))
        self.assertMessage(errs, 'step ORD.E1.P1 open', 'without Estimate')

    def test_a_done_step_may_go_without_estimate(self):
        self.add(API, subject('ORD') + stage('ORD.E1') + step('ORD.E1.P1', [('document', 'x')], est=None))
        code, data = self.check()
        self.assertEqual(code, 0, data['errors'])

    def test_estimate_off_the_format(self):
        errs = self.errors_of(subject('ORD') + stage('ORD.E1') + step('ORD.E1.P1', [('commit', '-')], est='two'))
        self.assertMessage(errs, 'Estimate off the format')

    def test_stage_without_process(self):
        tree = subject('ORD') + '#### ORD.E1 / Stage\n\n- **Depends on**: -\n\n' + step('ORD.E1.P1', [('commit', '-')])
        errs = self.errors_of(tree)
        self.assertMessage(errs, 'stage ORD.E1 without "Process"')

    def test_unknown_proof_type(self):
        errs = self.errors_of(subject('ORD') + stage('ORD.E1') + step('ORD.E1.P1', [('screenshot', '-')]))
        self.assertMessage(errs, 'unknown proof type "screenshot"')

    def test_unknown_progress_type(self):
        errs = self.errors_of(subject('ORD') + stage('ORD.E1') + step('ORD.E1.P1', [('commit', '-')]),
                              progress=[('2026-03-01', 'ORD.E1.P1', 'paused', 'x', '-')])
        self.assertMessage(errs, 'unknown progress type "paused"')

    def test_unknown_gate(self):
        errs = self.errors_of(subject('ORD') + stage('ORD.E1') + step('ORD.E1.P1', [('commit', '-')]),
                              questions=[('Q1', 'x?', 'y', 'ORD.E1.P1', '-', 'urgent')])
        self.assertMessage(errs, 'unknown gate "urgent"')

    def test_progress_on_an_unknown_item(self):
        errs = self.errors_of(subject('ORD') + stage('ORD.E1') + step('ORD.E1.P1', [('commit', '-')]),
                              progress=[('2026-03-01', 'ORD.E1.P7', 'started', 'x', '-')])
        self.assertMessage(errs, 'progress line on an unknown item ORD.E1.P7')

    def test_a_step_whose_only_task_is_published(self):
        errs = self.errors_of(subject('ORD') + stage('ORD.E1') + step('ORD.E1.P1', [('published', 'v1 on main')]))
        self.assertMessage(errs, 'only has "published" tasks')

    def test_a_task_of_another_step(self):
        tree = subject('ORD') + stage('ORD.E1') + step('ORD.E1.P1', [('commit', '-')]).replace('| ORD.E1.P1.T1', '| ORD.E1.P2.T1')
        errs = self.errors_of(tree)
        self.assertMessage(errs, 'task ORD.E1.P2.T1 is not a child of ORD.E1.P1')

    def test_unknown_section_and_field_and_wrong_first_line(self):
        text = project(API, subject('ORD') + stage('ORD.E1') + step('ORD.E1.P1', [('commit', '-')]).replace(
            '- **Depends on**: -\n\n|', '- **Depends on**: -\n- **Owner**: B\n\n|')).replace('- charter', '- project', 1)
        self.write(API + '.md', text + '\n## Notes\n')
        code, data = self.check()
        self.assertEqual(code, 1)
        self.assertMessage(data['errors'], 'the first line must be')
        self.assertMessage(data['errors'], 'field "Owner" does not exist on a step')
        self.assertMessage(data['errors'], 'unknown section "Notes"')

    def test_a_project_with_errors_prints_only_its_error_band(self):
        self.add(API, subject('ORD') + stage('ORD.E1') + step('ORD.E1.P1', []))
        code, out = run([self.data, '--today', '2026-03-20'])
        self.assertEqual(code, 1)
        self.assertIn('FILE OFF THE FORMAT: 1 error(s)', out)
        self.assertNotIn('1. Completion', out)

    def test_milestone_errors(self):
        self.add(API, subject('ORD') + stage('ORD.E1') + step('ORD.E1.P1', [('commit', '-')]))
        bad = milestones(milestone('M1', ['acme-api:ORD'], deadline='soon'),
                         milestone('D1', ['acme-api:ORD.E1'], deadline='to decide', after='M7'),
                         '## X1 / wrong\n')
        self.write('milestones.md', bad)
        code, data = self.check()
        self.assertEqual(code, 1)
        errs = data['errors']
        self.assertMessage(errs, 'M1: a milestone points at a stage or a step')
        self.assertMessage(errs, 'M1 with Deadline "soon"')
        self.assertMessage(errs, 'D1 comes after "M7"')
        self.assertMessage(errs, 'heading off the pattern "## M<n> / <name>"')


class Files(Scratch):
    def test_files_starting_with_underscore_are_skipped(self):
        self.add(API, subject('ORD') + stage('ORD.E1') + step('ORD.E1.P1', [('commit', '-')]))
        self.write('_registered.md', '# Registered projects\n\n**Scope**: method\n\nnot a charter\n')
        code, data = self.check()
        self.assertEqual(code, 0, data['errors'])
        self.assertEqual(sorted(data['projects']), [API])

    def test_usage_errors_exit_2(self):
        self.assertEqual(run([self.data, '--today', '2026-13-01'])[0], 2)
        self.assertEqual(run([os.path.join(self.tmp, 'missing')])[0], 2)


class Example(unittest.TestCase):
    ARGS = [os.path.join(EXAMPLE, 'data'), '--today', '2026-03-20', '--notes', os.path.join(EXAMPLE, 'notes.md')]

    def test_the_example_checks_with_zero_errors_in_isolated_mode(self):
        proc = subprocess.run([sys.executable, '-I', os.path.join(TOOL, 'check_tree.py')] + self.ARGS,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        out = proc.stdout.decode('utf-8')
        self.assertEqual(proc.returncode, 0, out + proc.stderr.decode('utf-8', 'replace'))
        self.assertIn('0 error(s)', out)

    def test_the_example_exercises_what_it_promises(self):
        import json
        code, out = run(self.ARGS + ['--json'])
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data['errors'], [])
        rungs = {it['rung'] for p in data['projects'].values() for it in p['items'].values() if it['kind'] == 'step'}
        self.assertEqual(rungs, {1, 2, 3, 4, 5, 6})
        create = data['projects'][API]['items']['ORD.E1.P1']
        self.assertTrue(create['done'])
        self.assertEqual(create['pending_proofs'], ['ORD.E1.P1.T3'])
        self.assertTrue(data['projects'][WEB]['items']['INV.E1.P1']['waiting'])
        self.assertTrue(data['projects']['orders-sync']['items']['SYNC.E1.P1']['impeded'])
        self.assertTrue(data['projects']['orders-sync']['items']['SYNC.E1.P2']['to_decide'])
        self.assertEqual(data['milestones'][0]['light'], 'amber')
        self.assertNotIn('_registered', data['projects'])
        self.assertMessage = Scratch.assertMessage.__get__(self)
        self.assertMessage(data['alerts'], 'ORD.E1.P2 late')
        self.assertMessage(data['alerts'], 'acme-web: silent for 36 days')


if __name__ == '__main__':
    unittest.main()
