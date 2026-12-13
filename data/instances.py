"""INRC-II-derived 28-day instances and provenance-aware resource loading."""

import json
from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path

from .inrc2 import WEEKDAYS, read_history, read_scenario, read_week, source_record
from .wording import date_text, request_text, shift_text

ROOT = Path(__file__).resolve().parent
VERSION = '2.0'
SHIFT_LABELS = {'Early': '얼리', 'Day': '데이', 'Late': '이브닝', 'Night': '나이트'}


def read_json(path):
    with path.open(encoding='utf-8') as stream:
        return json.load(stream)


def _registered_path(group, identifier):
    catalog = read_json(ROOT / 'catalog.json')
    if not isinstance(identifier, str) or identifier not in catalog[group]:
        raise ValueError('Unknown %s ID: %r' % (group, identifier))
    return ROOT / catalog[group][identifier]


def load_instance(instance_id):
    return read_json(_registered_path('instances', instance_id))


def days_between(start, end):
    first, last = date.fromisoformat(start), date.fromisoformat(end)
    return [(first + timedelta(days=i)).isoformat() for i in range((last - first).days + 1)]


def work_shifts(instance):
    return [s['shift_id'] for s in instance['shifts'] if s['shift_id'] != 'OFF']


def audit_instance(instance):
    """Verify a registered instance against its declared original source files.

    No schedule is generated. Events belong in separate scenarios and do not
    modify the audited base. Compare every field, including hashes and mapping.
    """
    if not isinstance(instance, dict):
        return {'valid': False, 'errors': [{'code': 'invalid_instance'}]}
    try:
        manifest = read_json(ROOT / 'source_manifest.json')
        config = next(c for c in manifest['instances'] if c['instance_id'] == instance.get('instance_id'))
        expected, _ = _build_instance(config, manifest['calendar_start'])
    except (StopIteration, ValueError, OSError, KeyError, TypeError) as error:
        return {'valid': False, 'errors': [{'code': 'source_unavailable_or_invalid', 'message': str(error)}]}
    changed = sorted(k for k in set(instance) | set(expected) if instance.get(k) != expected.get(k) or (k in instance) != (k in expected))
    errors = [{'code': 'source_mismatch', 'field': k} for k in changed]
    return {'valid': not errors, 'errors': errors}


def _build_instance(config, start_date):
    """Copy actual source values; map four selected weeks to 28 calendar days."""
    import re
    dataset = config['dataset']
    if not isinstance(dataset, str) or not re.fullmatch(r'n\d{3}w4', dataset):
        raise ValueError('Expected an INRC-II four-week dataset ID')
    if not isinstance(config.get('instance_id'), str) or not re.fullmatch(r'[A-Za-z0-9_-]+', config['instance_id']):
        raise ValueError('instance_id must be a plain resource identifier')
    first = date.fromisoformat(start_date)
    if first.weekday() != 0:
        raise ValueError('The 28-day calendar must start on Monday')
    if len(config['week_ids']) != 4 or any(type(i) is not int or not 0 <= i <= 9 for i in config['week_ids']):
        raise ValueError('Exactly four valid week IDs are required')
    if type(config['history_id']) is not int or config['history_id'] not in range(3):
        raise ValueError('history_id must be 0, 1 or 2')
    folder = ROOT / 'INRC2' / dataset
    scenario_path = folder / ('Sc-' + dataset + '.txt')
    history_path = folder / ('H0-%s-%d.txt' % (dataset, config['history_id']))
    source = read_scenario(scenario_path)
    if source['scenario_id'] != dataset or source['weeks'] != 4:
        raise ValueError('Source scenario does not match dataset selection')
    history = read_history(history_path, source)
    shifts = [s['shift_id'] for s in source['shift_types']]
    nurses = [{**deepcopy(n), 'name': '간호사%03d' % (i + 1)} for i, n in enumerate(source['nurses'])]
    source_files = {p.name: source_record(p, ROOT) for p in (scenario_path, history_path)}
    coverage, requests, canonical, mappings = [], [], [], []
    requests.append({'request_id': 'R000', 'received_on': start_date, 'speaker': {'role': 'head_nurse'},
                     'origin': 'project_instruction',
                     'text': '첨부한 4주 자료 보고 근무표 짜주세요. 날짜마다 근무조별로 필요한 자격과 최소 인원은 꼭 맞추고, 금지된 근무 전환도 지켜주세요. 계약에 있는 총 배정, 연속근무, 연속휴무, 주말 조건이랑 희망 휴무는 원본대로 soft 조건으로 반영해주세요. 한 사람이 자격을 여러 개 갖고 있어도 같은 근무에서 여러 자격의 인원을 동시에 채운 것으로 세면 안 돼요.'})
    canonical.append({'request_id': 'R000', 'kind': 'planning_instruction',
                      'policy_refs': ['coverage', 'forbidden_successions', 'contracts', 'shift_types']})
    for position, week_id in enumerate(config['week_ids']):
        path = folder / ('WD-%s-%d.txt' % (dataset, week_id))
        week = read_week(path, source)
        source_files[path.name] = source_record(path, ROOT)
        for weekday in range(7):
            day = (first + timedelta(days=position * 7 + weekday)).isoformat()
            mapping = {'date': day, 'week_position': position, 'source_file': source_record(path, ROOT)['path'],
                       'source_week_id': week_id, 'source_weekday': WEEKDAYS[weekday]}
            mappings.append(mapping)
            for row in week['requirements']:
                coverage.append({'date': day, 'shift': row['shift'], 'skill': row['skill'], **row['days'][weekday]})
        for raw in week['requests']:
            weekday = WEEKDAYS.index(raw['weekday'])
            day = (first + timedelta(days=position * 7 + weekday)).isoformat()
            rid = 'R%03d' % len(requests)
            selected_shifts = shifts if raw['shift'] == 'Any' else [raw['shift']]
            identity = [config['instance_id'], rid]
            when = date_text([day], start_date, identity)
            text = request_text('day_off' if raw['shift'] == 'Any' else 'shift_off',
                                identity, when=when,
                                shift=shift_text(raw['shift'], SHIFT_LABELS.get(raw['shift'], raw['shift']), identity))
            requests.append({'request_id': rid, 'received_on': start_date, 'speaker': {'role': 'nurse', 'nurse_id': raw['nurse_id']},
                             'text': text, 'origin': 'inrc2_shift_off_request',
                             'source': {'path': path.relative_to(ROOT).as_posix(), 'week_position': position, **raw}})
            canonical.append({'request_id': rid, 'kind': 'preference', 'nurse_id': raw['nurse_id'],
                              'dates': [day], 'shifts': list(selected_shifts), 'strength': 'soft'})
    instance = {
        'schema_version': VERSION, 'instance_id': config['instance_id'], 'start_date': start_date,
        'end_date': (first + timedelta(days=27)).isoformat(), 'horizon_days': 28, 'timezone': 'Asia/Seoul',
        'provenance': {
            'type': 'inrc2_derived', 'dataset': dataset, 'scenario_id': source['scenario_id'],
            'history_id': config['history_id'], 'week_ids': config['week_ids'],
            'source_files': list(source_files.values()), 'numeric_transformations': [],
            'adaptations': ['Four selected source weeks mapped to a Monday-start 28-day calendar',
                            'All original weekly preferences available at initial monthly planning',
                            'Display names anonymized; original benchmark nurse IDs retained',
                            'Preferences verbalized in Korean without changing their soft meaning'],
            'real_hospital_observations': False,
        },
        'nurses': nurses, 'skills': deepcopy(source['skills']),
        'shifts': [{'shift_id': s, 'label': SHIFT_LABELS.get(s, s)} for s in shifts] + [{'shift_id': 'OFF', 'label': '비근무'}],
        'shift_types': deepcopy(source['shift_types']), 'contracts': deepcopy(source['contracts']),
        'coverage': coverage, 'calendar_mapping': mappings, 'history': history,
        'rules': {'single_assignment_per_day': True, 'minimum_skill_coverage': True,
                  'required_skill_for_assignment': True, 'forbidden_successions': deepcopy(source['forbidden_successions'])},
        'source_objective': {'id': 'INRC2_S1_S7', 'weights': {'optimal_coverage': 30, 'consecutive_same_shift': 15,
                            'consecutive_work': 30, 'consecutive_off': 30, 'preferences': 10,
                            'complete_weekends': 30, 'total_assignments': 20, 'working_weekends': 30},
                             'status': 'source_specification_only_not_solved',
                             'source_document': 'INRC2.pdf section 2.5'},
        'initial_requests': requests,
    }
    evaluation = {'schema_version': VERSION, 'instance_id': config['instance_id'], 'initial_requests': canonical,
                  'feasibility': 'not_certified', 'schedule_solution': 'not_provided'}
    return instance, evaluation
