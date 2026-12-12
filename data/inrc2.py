"""Strict readers for the local INRC-II text format (no solver required)."""

import hashlib
import re
from pathlib import Path

WEEKDAYS = ('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun')


def _lines(path):
    return [line.strip() for line in Path(path).read_text(encoding='utf-8-sig').splitlines() if line.strip()]


def source_record(path, root):
    path = Path(path)
    return {'path': path.relative_to(root).as_posix(), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}


def _header(lines, name):
    matches = [(i, line.split('=', 1)[1].strip()) for i, line in enumerate(lines) if line.startswith(name + ' =')]
    if len(matches) != 1:
        raise ValueError('Missing/duplicate section: ' + name)
    return matches[0]


def _pairs(text):
    return [tuple(map(int, p)) for p in re.findall(r'\((\d+)\s*,\s*(\d+)\)', text)]


def read_scenario(path):
    lines = _lines(path)
    _, identifier = _header(lines, 'SCENARIO')
    _, weeks = _header(lines, 'WEEKS')
    i, count = _header(lines, 'SKILLS')
    skills = lines[i + 1:i + 1 + int(count)]
    i, count = _header(lines, 'SHIFT_TYPES')
    shifts = []
    for line in lines[i + 1:i + 1 + int(count)]:
        bounds = _pairs(line)
        if len(bounds) != 1:
            raise ValueError('Invalid shift bounds: ' + line)
        shifts.append({'shift_id': line.split()[0], 'min_consecutive': bounds[0][0], 'max_consecutive': bounds[0][1]})
    i = lines.index('FORBIDDEN_SHIFT_TYPES_SUCCESSIONS')
    forbidden = []
    for line in lines[i + 1:i + 1 + len(shifts)]:
        tokens = line.split()
        if len(tokens[2:]) != int(tokens[1]):
            raise ValueError('Invalid succession count')
        forbidden.extend([[tokens[0], following] for following in tokens[2:]])
    i, count = _header(lines, 'CONTRACTS')
    contracts = []
    for line in lines[i + 1:i + 1 + int(count)]:
        bounds = _pairs(line)
        tokens = re.sub(r'\([^)]*\)', '', line).split()
        if len(bounds) != 3 or len(tokens) != 3 or tokens[2] not in ('0', '1'):
            raise ValueError('Invalid contract: ' + line)
        contracts.append({'contract_id': tokens[0], 'min_assignments': bounds[0][0], 'max_assignments': bounds[0][1],
                          'min_consecutive_work': bounds[1][0], 'max_consecutive_work': bounds[1][1],
                          'min_consecutive_off': bounds[2][0], 'max_consecutive_off': bounds[2][1],
                          'max_working_weekends': int(tokens[1]), 'complete_weekends': tokens[2] == '1'})
    i, count = _header(lines, 'NURSES')
    nurses = []
    for line in lines[i + 1:]:
        tokens = line.split()
        if len(tokens[3:]) != int(tokens[2]):
            raise ValueError('Invalid nurse skill count')
        nurses.append({'nurse_id': tokens[0], 'contract_id': tokens[1], 'skills': tokens[3:]})
    if len(nurses) != int(count) or len({n['nurse_id'] for n in nurses}) != len(nurses):
        raise ValueError('Invalid nurse count/IDs')
    shift_ids, contract_ids = {s['shift_id'] for s in shifts}, {c['contract_id'] for c in contracts}
    if any(a not in shift_ids or b not in shift_ids for a, b in forbidden):
        raise ValueError('Unknown shift in succession')
    if any(n['contract_id'] not in contract_ids or not set(n['skills']) <= set(skills) for n in nurses):
        raise ValueError('Unknown nurse contract/skill')
    return {'scenario_id': identifier, 'weeks': int(weeks), 'skills': skills, 'shift_types': shifts,
            'forbidden_successions': forbidden, 'contracts': contracts, 'nurses': nurses}


def read_history(path, scenario):
    lines = _lines(path)
    if lines[0] != 'HISTORY' or lines[2] != 'NURSE_HISTORY':
        raise ValueError('Invalid history header')
    week, identifier = lines[1].split()
    if identifier != scenario['scenario_id'] or int(week) != 0:
        raise ValueError('Expected matching initial history')
    records = []
    for line in lines[3:]:
        nurse, assignments, weekends, last, same, work, off = line.split()
        records.append({'nurse_id': nurse, 'total_assignments': int(assignments), 'total_working_weekends': int(weekends),
                        'last_shift': 'OFF' if last == 'None' else last,
                        'consecutive_same_shift': int(same), 'consecutive_work': int(work), 'consecutive_off': int(off)})
    if {r['nurse_id'] for r in records} != {n['nurse_id'] for n in scenario['nurses']} or len(records) != len(scenario['nurses']):
        raise ValueError('History nurse IDs do not match scenario')
    valid_shifts = {s['shift_id'] for s in scenario['shift_types']} | {'OFF'}
    if any(r['last_shift'] not in valid_shifts or min(r[k] for k in r if k not in ('nurse_id', 'last_shift')) < 0 for r in records):
        raise ValueError('Invalid history value')
    return records


def read_week(path, scenario):
    lines = _lines(path)
    if lines[:3] != ['WEEK_DATA', scenario['scenario_id'], 'REQUIREMENTS']:
        raise ValueError('Week/scenario mismatch')
    boundary, count = _header(lines, 'SHIFT_OFF_REQUESTS')
    requirements = []
    for line in lines[3:boundary]:
        shift, skill = line.split()[:2]
        bounds = _pairs(line)
        if len(bounds) != 7 or any(lo > hi for lo, hi in bounds):
            raise ValueError('Invalid weekly requirements')
        requirements.append({'shift': shift, 'skill': skill, 'days': [{'minimum': a, 'target': b} for a, b in bounds]})
    expected = {(s['shift_id'], k) for s in scenario['shift_types'] for k in scenario['skills']}
    if len(requirements) != len(expected) or {(r['shift'], r['skill']) for r in requirements} != expected:
        raise ValueError('Incomplete/duplicate skill coverage')
    nurses = {n['nurse_id'] for n in scenario['nurses']}
    requests = []
    for line in lines[boundary + 1:]:
        nurse, shift, weekday = line.split()
        if nurse not in nurses or weekday not in WEEKDAYS or shift not in {s['shift_id'] for s in scenario['shift_types']} | {'Any'}:
            raise ValueError('Invalid source request')
        requests.append({'nurse_id': nurse, 'shift': shift, 'weekday': weekday})
    if len(requests) != int(count):
        raise ValueError('Source request count mismatch')
    return {'requirements': requirements, 'requests': requests}
