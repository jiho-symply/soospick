"""Independent gold equations: source bindings, exhaustive tiny schedules and events.

No solver, agent model generator or bench evaluator is imported.
"""

import itertools
import random
import unittest
from copy import deepcopy
from datetime import date, timedelta

from data.instances import ROOT, load_instance, read_json
from data.modeling import (WEIGHT_COMPONENTS, _bind, _complete_values, _hash,
                           build_answer_resources, build_modeling_answer,
                           compile_model, evaluate_modeling_answer)


def tiny(days=5, carry=0, skills=None):
    skills = skills or ['Nurse']
    dates = [(date(2027, 2, 1) + timedelta(days=i)).isoformat() for i in range(days)]
    return {'instance_id': 'tiny', 'start_date': dates[0], 'end_date': dates[-1],
            'nurses': [{'nurse_id': 'N', 'name': '간호사001', 'contract_id': 'C', 'skills': list(skills)}],
            'skills': list(skills), 'shifts': [{'shift_id': 'Night', 'label': '나이트'}, {'shift_id': 'OFF', 'label': '비근무'}],
            'shift_types': [{'shift_id': 'Night', 'min_consecutive': 3, 'max_consecutive': 3}],
            'contracts': [{'contract_id': 'C', 'min_assignments': 0, 'max_assignments': days,
                           'min_consecutive_work': 3, 'max_consecutive_work': 3,
                           'min_consecutive_off': 3, 'max_consecutive_off': 3,
                           'max_working_weekends': 4, 'complete_weekends': True}],
            'coverage': [{'date': d, 'shift': 'Night', 'skill': k, 'minimum': 0, 'target': 0}
                         for d in dates for k in skills],
            'history': [{'nurse_id': 'N', 'total_assignments': 0, 'total_working_weekends': 0,
                         'last_shift': 'Night' if carry else 'OFF', 'consecutive_same_shift': carry,
                         'consecutive_work': carry, 'consecutive_off': 0}],
            'rules': {'forbidden_successions': []},
            'source_objective': {'weights': {k: 1 for k in WEIGHT_COMPONENTS}}}


def roster(instance, bits, skill='Nurse'):
    return [{'nurse_id': 'N', 'date': (date.fromisoformat(instance['start_date']) + timedelta(days=i)).isoformat(),
             'shift': 'Night' if on else 'OFF', 'skill': skill if on else None} for i, on in enumerate(bits)]


def request(rid='R1', kind='preference', day=2, shifts=None):
    return {'request_id': rid, 'kind': kind, 'nurse_id': 'N', 'dates': ['2027-02-%02d' % day],
            'shifts': shifts or ['Night'], 'strength': 'soft' if kind == 'preference' else 'hard'}


def reference_run_cost(bits, carry, lower=3, upper=3):
    """Count per maximal segment, rather than using the compiler's recurrence."""
    total, length, inherited = 0, carry, carry
    for on in bits:
        if on:
            length += 1
        else:
            if length:
                total += max(0, length - upper) - max(0, inherited - upper)
                total += max(0, lower - length)
            length, inherited = 0, 0
    # The final segment remains open: excess only, no minimum closure penalty.
    if length:
        total += max(0, length - upper) - max(0, inherited - upper)
    return total


def row_holds(row, values):
    lhs = sum(values[n] * c for n, c in row['terms'])
    return {'==': lhs == row['rhs'], '<=': lhs <= row['rhs'], '>=': lhs >= row['rhs']}[row['sense']]


class ModelingAnswerTests(unittest.TestCase):
    def test_registered_parameters_weights_and_all_request_links(self):
        for iid in read_json(ROOT / 'catalog.json')['instances']:
            with self.subTest(instance=iid):
                answer = build_modeling_answer(iid)
                source = load_instance(iid)
                p = answer['parameters']
                self.assertEqual(answer['objective']['weights'], source['source_objective']['weights'])
                self.assertEqual(p['contracts'], source['contracts'])
                self.assertEqual(p['history'], source['history'])
                self.assertEqual(len(p['coverage']), 448)
                for bound, original in zip(p['coverage'], source['coverage']):
                    self.assertEqual(bound['minimum_effective'], original['minimum'])
                    self.assertEqual(bound['target_effective'], original['target'])
                expected = read_json(ROOT / 'evaluation' / (iid + '.json'))['initial_requests']
                self.assertEqual({m['request_id'] for m in answer['request_mapping']}, {r['request_id'] for r in expected})
                for m in answer['request_mapping']:
                    if m['kind'] == 'preference':
                        self.assertEqual(m['components'], ['S4'])
                        self.assertEqual(m['binding']['strength'], 'soft')
                self.assertEqual(answer['solution_status']['optimality'], 'not_computed')
                self.assertIsNone(answer['solution_status']['schedule'])

    def test_literal_coverage_anchor_and_qualification_domains(self):
        answer = build_modeling_answer('inrc2_30n_28d')
        model = compile_model(answer)
        # Independent source anchor: WD-n030w4-6, Wednesday, Early/Nurse = (1,2).
        shortage = 'cov|2027-02-03|Early|Nurse'
        row = next(r for r in model['constraints'] if [shortage, 1] in r['terms'])
        self.assertEqual((row['component_id'], row['sense'], row['rhs']), ('S1', '>=', 2))
        coverage = [(v, c) for v, c in row['terms'] if v != shortage]
        self.assertTrue(any(r['component_id'] == 'H2' and r['rhs'] == 1 and
                            r['terms'] == [list(t) for t in coverage] for r in model['constraints']))
        nurse_skills = {n['nurse_id']: n['skills'] for n in answer['parameters']['nurses']}
        for name in model['variables']:
            if name.startswith('x|'):
                _, nurse, _, _, skill = name.split('|')
                self.assertIn(skill, nurse_skills[nurse])

    def test_exhaustive_five_day_runs_with_history(self):
        for carry in (0, 1, 2, 5):
            instance = tiny(carry=carry)
            answer = _bind(instance, [])
            for bits in itertools.product((0, 1), repeat=5):
                report = evaluate_modeling_answer(answer, roster(instance, bits))
                with self.subTest(carry=carry, bits=bits):
                    self.assertTrue(report['valid'], report['errors'])
                    expected = reference_run_cost(bits, carry)
                    self.assertEqual(report['cost_by_component']['S2_SHIFT'], expected)
                    self.assertEqual(report['cost_by_component']['S2_WORK'], expected)
                    self.assertEqual(report['cost_by_component']['S3'], reference_run_cost([1-v for v in bits], 0))

    def test_one_day_recurrence_and_minimal_penalties_by_enumeration(self):
        # Enumerate *alternative* counter and penalty assignments. This checks
        # that the equations cannot obtain a cheaper cost by lying about lengths.
        for carry, on in itertools.product((0, 1, 2, 5), (0, 1)):
            instance = tiny(days=1, carry=carry)
            answer = _bind(instance, [])
            model = compile_model(answer)
            values = _complete_values(answer, roster(instance, [on]))
            rows = [r for r in model['constraints'] if r['component_id'] == 'S2_SHIFT']
            stem = '|N|Night|2027-02-01'
            feasible = []
            for length, over, short in itertools.product(range(carry+2), range(2), range(4)):
                candidate = {**values, 'run'+stem: length, 'over'+stem: over, 'short'+stem: short}
                if all(row_holds(r, candidate) for r in rows):
                    feasible.append((length, over+short))
            with self.subTest(carry=carry, on=on):
                self.assertTrue(feasible)
                self.assertEqual({r for r, _ in feasible}, {carry+1 if on else 0})
                self.assertEqual(min(c for _, c in feasible), reference_run_cost([on], carry))

    def test_skill_double_counting_is_infeasible(self):
        answer = _bind(tiny(days=1, skills=['Nurse', 'HeadNurse']), [])
        model = compile_model(answer)
        values = _complete_values(answer, roster(tiny(days=1, skills=['Nurse', 'HeadNurse']), [1]))
        values['x|N|2027-02-01|Night|HeadNurse'] = 1
        self.assertTrue(any(not row_holds(r, values) for r in model['constraints'] if r['component_id'] == 'H1'))

    def test_hard_minimum_and_soft_target_are_distinct(self):
        instance = tiny(days=1)
        instance['coverage'][0]['target'] = 2
        answer = _bind(instance, [])
        report = evaluate_modeling_answer(answer, roster(instance, [0]))
        self.assertTrue(report['valid'])
        self.assertEqual(report['cost_by_component']['S1'], 2)
        instance['coverage'][0]['minimum'] = 1
        report = evaluate_modeling_answer(_bind(instance, []), roster(instance, [0]))
        self.assertFalse(report['valid'])
        self.assertIn('H2', {r.get('component_id') for r in report['errors']})

    def test_empty_positive_coverage_constraint_is_not_dropped(self):
        instance = tiny(days=1)
        instance['skills'].append('HeadNurse')
        instance['coverage'].append({'date': '2027-02-01', 'shift': 'Night', 'skill': 'HeadNurse', 'minimum': 1, 'target': 1})
        answer = _bind(instance, [])
        model = compile_model(answer)
        self.assertTrue(any(r['component_id'] == 'H2' and r['terms'] == [] and r['rhs'] == 1 for r in model['constraints']))
        self.assertFalse(evaluate_modeling_answer(answer, roster(instance, [0]))['valid'])

    def test_preference_is_soft_absence_is_hard(self):
        instance = tiny()
        bits = [0, 1, 0, 0, 0]
        soft = evaluate_modeling_answer(_bind(instance, [request()]), roster(instance, bits))
        self.assertTrue(soft['valid'])
        self.assertEqual(soft['cost_by_component']['S4'], 1)
        hard = evaluate_modeling_answer(_bind(instance, [request(kind='unavailability')]), roster(instance, bits))
        self.assertFalse(hard['valid'])
        self.assertIn('UNAVAILABILITY', {r.get('component_id') for r in hard['errors']})

    def test_duplicate_preferences_and_replace_cancel(self):
        instance = tiny()
        stream = [request('R1'), request('R2')]
        report = evaluate_modeling_answer(_bind(instance, stream), roster(instance, [0, 1, 0, 0, 0]))
        self.assertEqual(report['cost_by_component']['S4'], 2)
        changed = {'request_id': 'E1', 'kind': 'replace', 'target_request_id': 'R1',
                   'replacement': request('E1', day=3)}
        cancelled = {'request_id': 'E2', 'kind': 'cancel', 'target_request_id': 'E1'}
        answer = _bind(instance, stream + [changed, cancelled])
        self.assertEqual([r['request_id'] for r in answer['parameters']['active_requests']], ['R2'])
        mapping = next(m for m in answer['request_mapping'] if m['request_id'] == 'E1')
        self.assertEqual(mapping['components'], ['REPLACE', 'S4'])
        report = evaluate_modeling_answer(answer, roster(instance, [0, 1, 1, 0, 0]))
        self.assertEqual(report['cost_by_component']['S4'], 1)
        with self.assertRaises(ValueError):
            _bind(instance, stream + [changed, {**cancelled, 'target_request_id': 'R1'}])

    def test_coverage_change_updates_minimum_and_target_of_only_one_skill(self):
        instance = tiny(days=1, skills=['Nurse', 'HeadNurse'])
        event = {'request_id': 'E1', 'kind': 'coverage_change', 'dates': ['2027-02-01'],
                 'shifts': ['Night'], 'skill': 'Nurse', 'delta': 1}
        answer = _bind(instance, [event])
        coverage = {c['skill']: c for c in answer['parameters']['coverage']}
        self.assertEqual((coverage['Nurse']['minimum_effective'], coverage['Nurse']['target_effective']), (1, 1))
        self.assertEqual((coverage['HeadNurse']['minimum_effective'], coverage['HeadNurse']['target_effective']), (0, 0))
        with self.assertRaises(ValueError):
            _bind(instance, [{**event, 'delta': -1}])

    def test_first_day_forbidden_transition_uses_history(self):
        instance = tiny(days=1, carry=2)
        instance['rules']['forbidden_successions'] = [['Night', 'Night']]
        report = evaluate_modeling_answer(_bind(instance, []), roster(instance, [1]))
        self.assertFalse(report['valid'])
        self.assertIn('H3', {r.get('component_id') for r in report['errors']})

    def test_weekends_totals_and_history_costs_have_literal_answers(self):
        instance = tiny(days=7)
        c, h = instance['contracts'][0], instance['history'][0]
        c['min_assignments'], c['max_assignments'], c['max_working_weekends'] = 3, 4, 1
        h['total_assignments'], h['total_working_weekends'] = 1, 1
        report = evaluate_modeling_answer(_bind(instance, []), roster(instance, [0, 0, 0, 0, 0, 1, 0]))
        self.assertTrue(report['valid'])
        self.assertEqual(report['cost_by_component']['S5'], 1)
        self.assertEqual(report['cost_by_component']['S6'], 1)  # 1 history + 1 current < min 3
        self.assertEqual(report['cost_by_component']['S7'], 1)  # 1 history + 1 current > max 1

    def test_rerostering_freezes_past_and_counts_skill_change(self):
        instance = tiny(skills=['Nurse', 'HeadNurse'])
        previous = roster(instance, [0, 0, 1, 0, 0])
        answer = _bind(instance, [], previous, '2027-02-02')
        current = deepcopy(previous)
        current[2]['skill'] = 'HeadNurse'
        report = evaluate_modeling_answer(answer, current)
        self.assertTrue(report['valid'])
        self.assertEqual(report['cost_by_component']['CHANGES'], 5)
        current[0].update(shift='Night', skill='Nurse')
        self.assertFalse(evaluate_modeling_answer(answer, current)['valid'])
        with self.assertRaises(ValueError):
            _bind(instance, [], previous, None)

    def test_past_absence_is_not_silently_discarded(self):
        instance = tiny()
        previous = roster(instance, [1, 0, 0, 0, 0])
        answer = _bind(instance, [request(kind='unavailability', day=1)], previous, '2027-02-02')
        report = evaluate_modeling_answer(answer, previous)
        self.assertFalse(report['valid'])
        self.assertIn('UNAVAILABILITY', {r.get('component_id') for r in report['errors']})

    def test_semantic_hash_excludes_wording_but_includes_parameters(self):
        instance = load_instance('inrc2_30n_28d')
        stream = read_json(ROOT / 'evaluation/inrc2_30n_28d.json')['initial_requests']
        before = deepcopy(instance)
        state = random.getstate()
        first = _bind(instance, stream)
        self.assertEqual(random.getstate(), state)
        self.assertEqual(instance, before)
        instance['initial_requests'][1]['text'] = '다른 말투'
        instance['nurses'][0]['name'] = '다른 표시 이름'
        self.assertEqual(first['case_id'], _bind(instance, stream)['case_id'])
        instance['coverage'][0]['minimum'] += 1
        self.assertNotEqual(first['case_id'], _bind(instance, stream)['case_id'])

    def test_curated_answers_are_reproducible_and_unsolved(self):
        for relative, payload in build_answer_resources().items():
            with self.subTest(file=relative):
                if isinstance(payload, str):
                    self.assertEqual((ROOT / relative).read_text(encoding='utf-8'), payload)
                else:
                    self.assertEqual(read_json(ROOT / relative), payload)
                if relative.endswith('/manifest.json'):
                    folder = ROOT / relative
                    model = read_json(folder.parent / 'model.json')
                    self.assertEqual(payload['model_sha256'], _hash(model))
                    self.assertEqual(payload['solution']['status'], 'not_computed')
                    self.assertIsNone(payload['solution']['objective'])
                    self.assertFalse((folder.parent / 'schedule.json').exists())


if __name__ == '__main__':
    unittest.main()
