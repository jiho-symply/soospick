"""INRC-II hard-constraint validation, without solving or claiming optimality."""

from collections import Counter
from datetime import date

from .instances import days_between
from .normalization import normalize_requests, resolve_requests


def roster_index(roster, instance):
    """Require one row per nurse/day and exactly one skill for a working shift."""
    errors, assignments = [], {}
    dates = set(days_between(instance['start_date'], instance['end_date']))
    nurses = {n['nurse_id']: n for n in instance['nurses']}
    shifts = {s['shift_id'] for s in instance['shifts']}
    if not isinstance(roster, list):
        return {}, [{'code': 'invalid_roster', 'message': 'roster must be a list'}]
    for i, row in enumerate(roster):
        if not isinstance(row, dict) or any(not isinstance(row.get(k), str) for k in ('nurse_id', 'date', 'shift')):
            errors.append({'code': 'invalid_row', 'row': i})
            continue
        nurse, day, shift = row['nurse_id'], row['date'], row['shift']
        if nurse not in nurses or day not in dates or shift not in shifts:
            errors.append({'code': 'invalid_assignment', 'row': i})
            continue
        skill = row.get('skill')
        if (shift == 'OFF' and skill is not None) or (shift != 'OFF' and skill not in nurses[nurse]['skills']):
            errors.append({'code': 'invalid_assignment_skill', 'row': i})
            continue
        key = nurse, day
        if key in assignments:
            errors.append({'code': 'duplicate_assignment', 'nurse_id': nurse, 'date': day})
        assignments[key] = {'shift': shift, 'skill': skill}
    missing = len(nurses) * len(dates) - len(assignments)
    if missing:
        errors.append({'code': 'missing_assignments', 'count': missing})
    return assignments, errors


def validate_roster(roster, instance, *, previous_roster=None, as_of=None, requests=None):
    """Check H1-H4, frozen past assignments and provided hard event requests.

    Contract/shift run lengths, totals, weekends and preferences remain soft as
    in INRC-II. This function does not calculate S1-S7 or certify feasibility of
    an instance without a supplied roster.
    """
    assignments, errors = roster_index(roster, instance)
    if errors:
        return {'valid': False, 'errors': errors}
    if (previous_roster is None) != (as_of is None):
        raise ValueError('previous_roster and as_of must be provided together')
    if as_of is not None:
        try:
            canonical = date.fromisoformat(as_of).isoformat()
        except (TypeError, ValueError):
            raise ValueError('as_of must be an ISO date')
        if canonical != as_of or not instance['start_date'] <= as_of <= instance['end_date']:
            raise ValueError('as_of must be within the 28-day horizon')
        reference, problems = roster_index(previous_roster, instance)
        if problems:
            return {'valid': False, 'errors': [{'code': 'invalid_previous_roster', 'details': problems}]}
        for (nurse, day), assignment in assignments.items():
            if day < as_of and assignment != reference[nurse, day]:
                errors.append({'code': 'frozen_assignment_changed', 'nurse_id': nurse, 'date': day})
    active = []
    if requests is not None:
        result = normalize_requests(requests, {'instance': instance})
        if result['status'] != 'ok':
            return {'valid': False, 'errors': [{'code': 'invalid_requests', 'details': result}]}
        try:
            active = resolve_requests(result['requests'])
        except ValueError as error:
            return {'valid': False, 'errors': [{'code': 'invalid_request_history', 'message': str(error)}]}
    changes = Counter()
    for request in active:
        if request['kind'] == 'coverage_change':
            for day in request['dates']:
                for shift in request['shifts']:
                    changes[day, shift, request['skill']] += request['delta']
        elif request['kind'] == 'unavailability':
            for day in request['dates']:
                if assignments[request['nurse_id'], day]['shift'] in request['shifts']:
                    errors.append({'code': 'unavailability', 'request_id': request['request_id'],
                                   'nurse_id': request['nurse_id'], 'date': day})
    counts = Counter((day, a['shift'], a['skill']) for (_, day), a in assignments.items() if a['shift'] != 'OFF')
    for row in instance['coverage']:
        key = row['date'], row['shift'], row['skill']
        required = row['minimum'] + changes[key]
        if required < 0:
            errors.append({'code': 'invalid_coverage_change', 'date': key[0], 'shift': key[1], 'skill': key[2]})
        if counts[key] < required:
            errors.append({'code': 'understaffed', 'date': key[0], 'shift': key[1], 'skill': key[2],
                           'required': required, 'actual': counts[key]})
    dates = days_between(instance['start_date'], instance['end_date'])
    forbidden = {tuple(p) for p in instance['rules']['forbidden_successions']}
    history = {r['nurse_id']: r for r in instance['history']}
    for nurse in (n['nurse_id'] for n in instance['nurses']):
        previous = history[nurse]['last_shift']
        for day in dates:
            shift = assignments[nurse, day]['shift']
            if (previous, shift) in forbidden:
                errors.append({'code': 'forbidden_succession', 'nurse_id': nurse, 'date': day})
            previous = shift
    return {'valid': not errors, 'errors': errors}
