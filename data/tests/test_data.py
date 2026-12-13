"""Source correspondence, data quality and event/normalization tests; no solver."""

import hashlib
import json
import random
import unittest
from copy import deepcopy
from datetime import date, timedelta

import data
from data import (audit_instance, generate_scenario, get_observation, load_expectations, load_instance,
                  load_scenario, normalize_requests, resolve_requests, validate_roster)
from data.generate import LEGACY_FILES, build_resources
from data.inrc2 import WEEKDAYS, read_history, read_scenario, read_week
from data.instances import ROOT, days_between, read_json, work_shifts


def structural_roster(instance):
    # Shape-only test input, explicitly NOT a feasible schedule or data artifact.
    return [{'nurse_id': n['nurse_id'], 'date': d, 'shift': 'OFF', 'skill': None}
            for d in days_between(instance['start_date'], instance['end_date']) for n in instance['nurses']]


def bound(name, instance_id='inrc2_30n_28d', seed=42):
    return generate_scenario(instance_id, name, seed)


class SourceBackedDataTests(unittest.TestCase):
    def setUp(self):
        self.instance = load_instance('inrc2_30n_28d')
        self.catalog = read_json(ROOT / 'catalog.json')

    def test_all_instances_are_28_days_and_source_backed(self):
        expected_sizes = {'inrc2_30n_28d': 30, 'inrc2_40n_28d': 40, 'inrc2_50n_28d': 50}
        for iid, size in expected_sizes.items():
            with self.subTest(instance=iid):
                instance = load_instance(iid)
                self.assertEqual(instance['schema_version'], '2.0')
                self.assertEqual(instance['horizon_days'], 28)
                self.assertEqual((date.fromisoformat(instance['end_date']) - date.fromisoformat(instance['start_date'])).days + 1, 28)
                self.assertEqual(len(instance['nurses']), size)
                self.assertEqual(instance['provenance']['type'], 'inrc2_derived')
                self.assertEqual(instance['provenance']['numeric_transformations'], [])
                self.assertTrue(audit_instance(instance)['valid'])

    def test_nurses_contracts_shift_types_and_history_match_originals(self):
        for iid in self.catalog['instances']:
            x = load_instance(iid)
            folder = ROOT / 'INRC2' / x['provenance']['dataset']
            source = read_scenario(folder / ('Sc-' + x['provenance']['dataset'] + '.txt'))
            self.assertEqual(x['contracts'], source['contracts'])
            self.assertEqual(x['shift_types'], source['shift_types'])
            self.assertEqual(x['skills'], source['skills'])
            self.assertEqual([{k: n[k] for k in ('nurse_id', 'contract_id', 'skills')} for n in x['nurses']], source['nurses'])
            self.assertEqual(x['rules']['forbidden_successions'], source['forbidden_successions'])
            self.assertEqual(x['history'], read_history(folder / ('H0-%s-%d.txt' % (source['scenario_id'], x['provenance']['history_id'])), source))
        # Independent literal anchors from Sc-n030w4.txt, not generated values.
        full = next(c for c in self.instance['contracts'] if c['contract_id'] == 'FullTime')
        self.assertEqual((full['min_assignments'], full['max_assignments']), (15, 22))
        self.assertEqual((full['min_consecutive_work'], full['max_consecutive_work']), (3, 5))
        self.assertEqual(work_shifts(self.instance), ['Early', 'Day', 'Late', 'Night'])
        first = self.instance['history'][0]
        self.assertEqual(first, {'nurse_id': 'HN_0', 'total_assignments': 0, 'total_working_weekends': 0,
                                'last_shift': 'Night', 'consecutive_same_shift': 2, 'consecutive_work': 5, 'consecutive_off': 0})

    def test_every_coverage_value_matches_selected_source_week_and_weekday(self):
        for iid in self.catalog['instances']:
            x = load_instance(iid)
            folder = ROOT / 'INRC2' / x['provenance']['dataset']
            source = read_scenario(folder / ('Sc-' + x['provenance']['dataset'] + '.txt'))
            weeks = {p: read_week(ROOT / p, source) for p in {m['source_file'] for m in x['calendar_mapping']}}
            mapped = {m['date']: m for m in x['calendar_mapping']}
            self.assertEqual(len(mapped), 28)
            self.assertEqual(len(x['coverage']), 28 * len(work_shifts(x)) * len(x['skills']))
            for row in x['coverage']:
                mapping = mapped[row['date']]
                weekday = WEEKDAYS.index(mapping['source_weekday'])
                raw = next(r for r in weeks[mapping['source_file']]['requirements'] if r['shift'] == row['shift'] and r['skill'] == row['skill'])
                self.assertEqual((row['minimum'], row['target']), (raw['days'][weekday]['minimum'], raw['days'][weekday]['target']))
                self.assertEqual(date.fromisoformat(row['date']).weekday(), weekday)
        # Literal first-week Wednesday anchor: WD-n030w4-6 Early/Nurse (1,2).
        row = next(r for r in self.instance['coverage'] if r['date'] == '2027-02-03' and r['shift'] == 'Early' and r['skill'] == 'Nurse')
        self.assertEqual((row['minimum'], row['target']), (1, 2))

    def test_original_preference_counts_and_semantics_preserved(self):
        for iid in self.catalog['instances']:
            x = load_instance(iid)
            oracle = read_json(ROOT / 'evaluation' / (iid + '.json'))
            canonical = {r['request_id']: r for r in oracle['initial_requests']}
            source = read_scenario(ROOT / x['provenance']['source_files'][0]['path'])
            count = 0
            for position, wid in enumerate(x['provenance']['week_ids']):
                path = ROOT / 'INRC2' / x['provenance']['dataset'] / ('WD-%s-%d.txt' % (source['scenario_id'], wid))
                raw = read_week(path, source)
                selected = [r for r in x['initial_requests'] if r.get('source', {}).get('week_position') == position]
                self.assertEqual(len(selected), len(raw['requests']))
                count += len(raw['requests'])
                for message, original in zip(selected, raw['requests']):
                    expected = canonical[message['request_id']]
                    self.assertEqual(expected['kind'], 'preference')
                    self.assertEqual(expected['strength'], 'soft')
                    self.assertEqual(expected['nurse_id'], original['nurse_id'])
                    day = date.fromisoformat(x['start_date']) + timedelta(days=position * 7 + WEEKDAYS.index(original['weekday']))
                    self.assertEqual(expected['dates'], [day.isoformat()])
                    self.assertEqual(expected['shifts'], work_shifts(x) if original['shift'] == 'Any' else [original['shift']])
            self.assertEqual(len(x['initial_requests']), count + 1)

    def test_source_hashes_and_audit_detect_numeric_tampering(self):
        for iid in self.catalog['instances']:
            x = load_instance(iid)
            for record in x['provenance']['source_files']:
                self.assertEqual(hashlib.sha256((ROOT / record['path']).read_bytes()).hexdigest(), record['sha256'])
        changed = deepcopy(self.instance)
        changed['coverage'][0]['minimum'] += 1
        self.assertIn({'code': 'source_mismatch', 'field': 'coverage'}, audit_instance(changed)['errors'])
        changed = deepcopy(self.instance)
        changed['contracts'][0]['max_assignments'] = 99
        self.assertFalse(audit_instance(changed)['valid'])
        changed = deepcopy(self.instance)
        changed['provenance']['source_files'][0]['sha256'] = 'incorrect'
        self.assertFalse(audit_instance(changed)['valid'])

    def test_source_demands_pass_necessary_staff_capacity_checks(self):
        # Necessary conditions only; this deliberately does not claim that a
        # feasible 28-day schedule exists or solve a scheduling problem.
        from collections import Counter
        for iid in self.catalog['instances']:
            instance = load_instance(iid)
            totals, by_skill = Counter(), Counter()
            for row in instance['coverage']:
                totals[row['date']] += row['minimum']
                by_skill[row['date'], row['skill']] += row['minimum']
            self.assertTrue(all(total <= len(instance['nurses']) for total in totals.values()))
            qualified = {skill: sum(skill in n['skills'] for n in instance['nurses']) for skill in instance['skills']}
            self.assertTrue(all(total <= qualified[skill] for (_, skill), total in by_skill.items()))

    def test_no_generated_rosters_or_old_synthetic_instances(self):
        self.assertFalse(hasattr(data, 'load_reference_roster'))
        for path in LEGACY_FILES:
            self.assertFalse((ROOT / path).exists())
        for relative, payload in build_resources().items():
            self.assertNotIn('reference_roster', json.dumps(payload))
            self.assertNotIn('reference_status', json.dumps(payload))
            self.assertEqual(read_json(ROOT / relative), payload, relative)

    def test_registered_loaders_and_independent_copies(self):
        self.instance['nurses'].clear()
        self.assertEqual(len(load_instance('inrc2_30n_28d')['nurses']), 30)
        for loader in (load_instance, load_scenario, load_expectations):
            with self.assertRaises(ValueError):
                loader('../../README')
        with self.assertRaises(ValueError):
            load_instance('ward12_2027_03')

    def test_seed_replay_and_global_random_independence(self):
        specs = [{'template_id': 'sick_day'}, {'template_id': 'demand_increase'}]
        before = random.getstate()
        first = generate_scenario(self.instance['instance_id'], specs, 42)
        self.assertEqual(random.getstate(), before)
        self.assertEqual(first, generate_scenario(self.instance['instance_id'], specs, 42))
        self.assertNotEqual(first, generate_scenario(self.instance['instance_id'], specs, 43))
        self.assertEqual(specs, [{'template_id': 'sick_day'}, {'template_id': 'demand_increase'}])
        self.assertTrue(all(8 <= int(e['announced_on'][-2:]) <= 14 for e in first['events']))
        self.assertTrue(all(e['origin'] == 'project_extension' for e in first['events']))

    def test_custom_expectations_separate_and_no_event_control(self):
        scenario = generate_scenario(self.instance['instance_id'], [{'template_id': 'sick_day'}], 17)
        oracle = load_expectations(scenario)
        self.assertEqual(oracle['events']['E001']['status'], 'ok')
        self.assertNotIn('parsed_requests', json.dumps(scenario))
        scenario['events'][0]['message']['text'] = 'Changed manually'
        with self.assertRaises(ValueError):
            load_expectations(scenario)
        control = generate_scenario(self.instance['instance_id'], [], 42)
        view = get_observation(control, '2027-02-20', structural_roster(self.instance))
        self.assertEqual(len(view['requests']), len(self.instance['initial_requests']))
        self.assertEqual(view['new_events'], [])

    def test_no_future_or_gold_disclosure_and_annotations_stripped(self):
        scenario = bound('single_sick', 'inrc2_40n_28d')
        instance = load_instance(scenario['instance_id'])
        roster = structural_roster(instance)
        scenario['secret_oracle'] = 'DO_NOT_DISCLOSE'
        scenario['events'][0]['message']['expected_answer'] = 'DO_NOT_DISCLOSE'
        initial = get_observation(scenario, '2027-02-01')
        self.assertEqual(len(initial['requests']), len(instance['initial_requests']))
        view = get_observation(scenario, '2027-02-09', roster)
        serialized = json.dumps(view)
        self.assertNotIn('DO_NOT_DISCLOSE', serialized)
        self.assertNotIn('generation_specs', serialized)
        self.assertNotIn('E002', serialized)
        self.assertNotIn('source', view['instance']['initial_requests'][1])
        self.assertNotIn('scenario_id', view)
        self.assertEqual(len(view['fixed_assignments']), 8 * 40)
        self.assertEqual(len(view['modifiable_dates']), 20)
        view['current_roster'][0]['shift'] = 'CHANGED'
        self.assertEqual(roster[0]['shift'], 'OFF')

    def test_advance_notice_skipped_dates_and_simultaneous_events(self):
        scenario = generate_scenario(self.instance['instance_id'], [{'template_id': 'bereavement', 'on_day': 10, 'effective_day': 11}], 42)
        instance = load_instance(scenario['instance_id'])
        roster = structural_roster(instance)
        before = get_observation(scenario, '2027-02-09', roster)
        on_day = get_observation(scenario, '2027-02-10', roster)
        after = get_observation(scenario, '2027-02-15', roster)
        self.assertEqual(len(before['requests']), len(instance['initial_requests']))
        self.assertTrue(on_day['new_events'][0]['message']['text'])
        self.assertEqual(load_expectations(scenario)['events']['E001']['requests'][0]['dates'],
                         ['2027-02-11', '2027-02-12', '2027-02-13'])
        self.assertEqual(len(after['requests']), len(instance['initial_requests']) + 1)
        self.assertEqual(after['new_events'], [])
        combined = generate_scenario(self.instance['instance_id'], [{'template_id': 'sick_day', 'on_day': 11}, {'template_id': 'demand_increase', 'on_day': 11}], 42)
        view = get_observation(combined, '2027-02-11', roster)
        self.assertEqual([e['event_id'] for e in view['new_events']], ['E001', 'E002'])
        end = get_observation(scenario, '2027-02-28', roster)
        self.assertEqual(end['modifiable_dates'], ['2027-02-28'])

    def test_observation_requires_actual_roster_and_rejects_wrong_dates(self):
        scenario = bound('single_sick')
        with self.assertRaises(ValueError):
            get_observation(scenario, '2027-02-10')
        with self.assertRaises(ValueError):
            get_observation(scenario, '2027-03-01', structural_roster(self.instance))
        with self.assertRaises(ValueError):
            get_observation(scenario, '2027-02-10', structural_roster(self.instance)[:-1])

    def test_invalid_generation_settings(self):
        cases = [{'template_id': []}, {'template_id': 'unknown'}, {'template_id': 'sick_day', 'on_day': True},
                 {'template_id': 'sick_multi', 'on_day': 27}, {'template_id': 'sick_day', 'on_day': 10, 'effective_day': 9},
                 {'template_id': 'sick_day', 'nurse_id': 'N99'}, {'template_id': 'sick_day', 'duration': 0},
                 {'template_id': 'sick_day', 'ambiguous_date': 'false'}, {'template_id': 'demand_increase', 'delta': -1},
                 {'template_id': 'demand_increase', 'shift': 'N'}, {'template_id': 'demand_increase', 'skill': 'Senior'},
                 {'template_id': 'request_cancel', 'target_request_id': 'missing'}]
        for spec in cases:
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                generate_scenario(self.instance['instance_id'], [spec], 1)

    def test_all_templates_and_expectations_revalidate(self):
        for template in read_json(ROOT / 'event_templates.json')['templates']:
            scenario = generate_scenario(self.instance['instance_id'], [{'template_id': template['template_id']}], 42)
            oracle = load_expectations(scenario)
            for event in scenario['events']:
                expected = oracle['events'][event['event_id']]
                actual = normalize_requests(expected['parsed_requests'], {'instance': self.instance, 'received_on': event['announced_on']})
                self.assertEqual(actual['status'], expected['status'])
                self.assertEqual(actual['requests'], expected['requests'])

    def test_every_common_scenario_applies_to_every_instance_and_seed(self):
        self.assertEqual(len(self.catalog['scenarios']), 4)
        for iid in self.catalog['instances']:
            instance = load_instance(iid)
            ids = {n['nurse_id'] for n in instance['nurses']}
            for sid in self.catalog['scenarios']:
                definition = load_scenario(sid)
                self.assertNotIn('instance_id', definition)
                self.assertNotIn('nurse_id', json.dumps(definition))
                for seed in (0, 1, 42, 2026, 999):
                    with self.subTest(instance=iid, scenario=sid, seed=seed):
                        before = random.getstate()
                        case = generate_scenario(iid, sid, seed)
                        self.assertEqual(random.getstate(), before)
                        self.assertEqual(case, generate_scenario(iid, sid, seed))
                        self.assertEqual(case['instance_id'], iid)
                        self.assertEqual(case['common_scenario_id'], sid)
                        self.assertEqual(len({e['announced_on'] for e in case['events']}), 1)
                        oracle = load_expectations(case)
                        for e in case['events']:
                            self.assertTrue(8 <= int(e['announced_on'][-2:]) <= 14)
                            nurse = e['message']['speaker'].get('nurse_id')
                            if nurse is not None:
                                self.assertIn(nurse, ids)
                            expected = oracle['events'][e['event_id']]
                            self.assertEqual(expected['status'], 'ok')
                        if sid == 'infeasible_shortage':
                            self.assertEqual(oracle['feasibility'], 'proven_infeasible')
                        if sid == 'compound_disruption':
                            self.assertEqual(len(case['events']), 2)
                        if sid == 'advance_notice':
                            expected = oracle['events']['E001']['requests'][0]
                            gap = (date.fromisoformat(expected['dates'][0]) - date.fromisoformat(case['events'][0]['announced_on'])).days
                            self.assertEqual(gap, 1)
                            self.assertEqual(len(expected['dates']), 3)
        with self.assertRaises(ValueError):
            load_scenario('sequential_changes')

    def test_normalization_aliases_relative_dates_and_ambiguity(self):
        request = {'request_id': 'x', 'kind': 'unavailability', 'dates': [24, '2027-02-24'],
                   'shifts': ['나이트', 'night'], 'nurse_id': '간호사001', 'strength': 'hard'}
        result = normalize_requests([request], {'instance': self.instance})
        self.assertEqual(result['status'], 'ok')
        self.assertEqual(result['requests'][0]['nurse_id'], 'HN_0')
        self.assertEqual(result['requests'][0]['shifts'], ['Night'])
        self.assertEqual(result['requests'][0]['dates'], ['2027-02-24'])
        request.pop('nurse_id')
        request['dates'] = ['내일']
        result = normalize_requests([request], {'instance': self.instance, 'received_on': '2027-02-09', 'speaker': {'nurse_id': 'HN_1'}})
        self.assertEqual(result['requests'][0]['dates'], ['2027-02-10'])
        for shift, expected in [('얼리', 'Early'), ('데이', 'Day'), ('이브닝', 'Late')]:
            result = normalize_requests([{**request, 'shifts': [shift]}], {'instance': self.instance, 'as_of': '2027-02-09', 'speaker': {'nurse_id': 'HN_1'}})
            self.assertEqual(result['requests'][0]['shifts'], [expected])
        request['nurse_id'] = 'HN_0'
        request['shifts'] = ['D']
        self.assertEqual(normalize_requests([request], {'instance': self.instance, 'as_of': '2027-02-09'})['status'], 'needs_clarification')
        self.assertEqual(normalize_requests('24일 쉬고 싶어요', {'instance': self.instance})['status'], 'invalid')

    def test_coverage_requires_skill(self):
        missing = {'request_id': 'c', 'kind': 'coverage_change', 'dates': [10], 'shifts': ['Night'], 'delta': 1}
        self.assertEqual(normalize_requests([missing], {'instance': self.instance})['status'], 'needs_clarification')
        missing['skill'] = 'Nurse'
        self.assertEqual(normalize_requests([missing], {'instance': self.instance})['status'], 'ok')

    def test_request_replacement_cancellation(self):
        original = {'request_id': 'R-test', 'kind': 'preference', 'nurse_id': 'HN_0',
                    'dates': ['2027-02-24'], 'shifts': ['Night'], 'strength': 'soft'}
        replacement = {**original, 'request_id': 'E001', 'dates': ['2027-02-22']}
        changed = {'request_id': 'E001', 'kind': 'replace', 'target_request_id': 'R-test', 'replacement': replacement}
        self.assertEqual(resolve_requests([original, changed]), [replacement])
        cancelled = {'request_id': 'E002', 'kind': 'cancel', 'target_request_id': 'E001'}
        self.assertEqual(resolve_requests([original, changed, cancelled]), [])
        with self.assertRaises(ValueError):
            resolve_requests([original, changed, {**cancelled, 'target_request_id': 'R-test'}])

    def test_roster_shape_single_skill_and_frozen_assignments(self):
        roster = structural_roster(self.instance)
        invalid = deepcopy(roster)
        invalid[0].update(shift='Early', skill=['HeadNurse', 'Nurse'])
        self.assertFalse(validate_roster(invalid, self.instance)['valid'])
        duplicate = roster + [roster[0]]
        self.assertIn('duplicate_assignment', {e['code'] for e in validate_roster(duplicate, self.instance)['errors']})
        changed = deepcopy(roster)
        changed[0].update(shift='Early', skill='HeadNurse')
        codes = {e['code'] for e in validate_roster(changed, self.instance, previous_roster=roster, as_of='2027-02-10')['errors']}
        self.assertIn('frozen_assignment_changed', codes)
        first = deepcopy(roster)
        first[0].update(shift='Early', skill='Nurse')
        codes = {e['code'] for e in validate_roster(first, self.instance)['errors']}
        self.assertIn('forbidden_succession', codes)  # History HN_0 Night -> Early.

    def test_multiskill_staff_cannot_double_count(self):
        roster = structural_roster(self.instance)
        # HN_0 has several skills but is assigned to one role, so cannot satisfy
        # an additional HeadNurse demand merely by owning that qualification.
        for row in roster:
            if row['nurse_id'] == 'HN_0' and row['date'] == '2027-02-03':
                row.update(shift='Early', skill='Nurse')
        errors = validate_roster(roster, self.instance)['errors']
        self.assertTrue(any(e['code'] == 'understaffed' and e['date'] == '2027-02-03' and e['shift'] == 'Early' and e['skill'] == 'HeadNurse' for e in errors))

    def test_original_contract_lengths_are_soft_not_hard(self):
        roster = structural_roster(self.instance)
        for row in roster:
            if row['nurse_id'] == 'HN_0':
                row.update(shift='Night', skill='HeadNurse')
        codes = {e['code'] for e in validate_roster(roster, self.instance)['errors']}
        self.assertNotIn('consecutive_work', codes)
        self.assertNotIn('consecutive_nights', codes)
        self.assertIn('understaffed', codes)

    def test_infeasible_shortage_proof_uses_original_skill_demand(self):
        scenario = bound('infeasible_shortage')
        oracle = load_expectations(scenario)
        instance = load_instance(scenario['instance_id'])
        proof = oracle['proof']
        qualified = {n['nurse_id'] for n in instance['nurses'] if proof['skill'] in n['skills']}
        requests = [r for e in oracle['events'].values() for r in e['requests']]
        self.assertEqual({r['nurse_id'] for r in requests}, qualified)
        self.assertTrue(all(r['dates'] == [proof['date']] and set(r['shifts']) == set(work_shifts(instance)) for r in requests))
        self.assertGreater(proof['minimum_required'], 0)
        self.assertEqual(proof['minimum_required'], sum(r['minimum'] for r in instance['coverage'] if r['date'] == proof['date'] and r['skill'] == proof['skill']))
        self.assertEqual(oracle['feasibility'], 'proven_infeasible')


if __name__ == '__main__':
    unittest.main()
