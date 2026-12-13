"""Independent, standard-library modeling answer keys. Never invokes a solver.

Run ``python -m data.modeling`` to build the three registered initial answers,
or ``python -m data.modeling --check`` to check reproducibility without writing.
No imports from agent/, bench/ or solvers/ are used.
"""

import argparse
import hashlib
import json
from collections import Counter
from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path

from .instances import ROOT, days_between, load_instance, read_json, work_shifts
from .normalization import normalize_requests, resolve_requests
from .validation import roster_index

FORMULATION_VERSION = '1.0.0'
ANSWER_SCHEMA = 'modeling-answer/1.0'
CHANGE_WEIGHT = 5  # project rerostering policy, not an INRC-II S1-S7 weight


def _component(key, label, kind, applies, parameters, formulas, source):
    return dict(component_id=key, label=label, kind=kind, applies_when=applies,
                parameters=parameters, formulas=formulas, source=source)


COMPONENTS = [
    _component('LINK', '배정과 근무 여부 연결', 'definition', 'always', ['nurses', 'dates', 'shifts', 'skills_by_nurse'],
               ['y[n,t,s] = sum(k in K[n]) x[n,t,s,k]', 'w[n,t] = sum(s in S) y[n,t,s]', 'o[n,t] = 1-w[n,t] (expression, not a variable)'], 'project formulation'),
    _component('H1', '하루 한 근무 및 한 담당 자격', 'hard', 'always', ['nurses', 'dates'],
               ['sum(s in S, k in K[n]) x[n,t,s,k] <= 1'], 'INRC2.pdf §2.1, §2.5 H1'),
    _component('H2', '최소 인원', 'hard', 'always', ['minimum', 'coverage_delta'],
               ['sum(n: k in K[n]) x[n,t,s,k] >= minimum[t,s,k] + delta[t,s,k]'], 'INRC2.pdf §2.5 H2'),
    _component('H3', '금지 근무 전환과 첫날 이력', 'hard', 'always', ['forbidden_successions', 'history.last_shift'],
               ['y[n,t,a]+y[n,t+1,b] <= 1 for (a,b) in F', 'y[n,0,b] = 0 if (history[n].last_shift,b) in F'], 'INRC2.pdf §2.5 H3, Appendix B.3'),
    _component('H4', '보유 자격만 담당', 'domain', 'always', ['skills_by_nurse'],
               ['x[n,t,s,k] exists only for k in K[n]; missing x is identically 0'], 'INRC2.pdf §2.1, §2.5 H4'),
    _component('S1', '목표 인원 부족', 'soft', 'always', ['target', 'coverage_delta', 'weights.optimal_coverage'],
               ['p_cov[t,s,k] >= target_effective[t,s,k]-sum(n: k in K[n]) x[n,t,s,k]', 'p_cov >= 0', 'cost = weight * sum(p_cov)'], 'INRC2.pdf §2.5 S1'),
    _component('S2_SHIFT', '같은 근무 연속 길이', 'soft', 'always', ['shift_types', 'history.consecutive_same_shift', 'weights.consecutive_same_shift'],
               ['RUN(y[n,:,s], carry=(history.last_shift==s ? history.consecutive_same_shift : 0), L=shift.min_consecutive, U=shift.max_consecutive)', 'cost = weight * sum(over + short)'], 'INRC2.pdf §2.5 S2, Appendix B.1'),
    _component('S2_WORK', '연속 근무 길이', 'soft', 'always', ['contracts', 'history.consecutive_work', 'weights.consecutive_work'],
               ['RUN(w[n,:], carry=history.consecutive_work, L=contract.min_consecutive_work, U=contract.max_consecutive_work)', 'cost = weight * sum(over + short)'], 'INRC2.pdf §2.5 S2, Appendix B.1'),
    _component('S3', '연속 휴무 길이', 'soft', 'always', ['contracts', 'history.consecutive_off', 'weights.consecutive_off'],
               ['RUN(1-w[n,:], carry=history.consecutive_off, L=contract.min_consecutive_off, U=contract.max_consecutive_off)', 'cost = weight * sum(over + short)'], 'INRC2.pdf §2.5 S3, Appendix B.2'),
    _component('S4', '희망 휴무와 근무 기피', 'soft', 'active preference requests', ['active_requests', 'weights.preferences'],
               ['cost = weight * sum(r: preference, t in r.dates, s in r.shifts) y[r.nurse_id,t,s]'], 'INRC2.pdf §2.5 S4'),
    _component('S5', '완전한 주말', 'soft', 'contract.complete_weekends', ['weekends', 'contracts', 'weights.complete_weekends'],
               ['p_complete[n,j] >= w[n,Sat(j)]-w[n,Sun(j)]', 'p_complete[n,j] >= w[n,Sun(j)]-w[n,Sat(j)]', 'cost = weight * sum(p_complete)'], 'INRC2.pdf §2.5 S5'),
    _component('S6', '총 배정 횟수', 'soft', 'always', ['contracts', 'history.total_assignments', 'weights.total_assignments'],
               ['A[n] = history.total_assignments + sum(t) w[n,t]', 'p_total_low[n] >= contract.min_assignments-A[n]', 'p_total_high[n] >= A[n]-contract.max_assignments', 'cost = weight * sum(p_total_low+p_total_high)'], 'INRC2.pdf §2.5 S6'),
    _component('S7', '근무 주말 수', 'soft', 'always', ['weekends', 'contracts', 'history.total_working_weekends', 'weights.working_weekends'],
               ['v[n,j] >= w[n,Sat(j)]; v[n,j] >= w[n,Sun(j)]', 'v[n,j] <= w[n,Sat(j)]+w[n,Sun(j)]', 'p_weekend[n] >= history.total_working_weekends+sum(j) v[n,j]-contract.max_working_weekends', 'cost = weight * sum(p_weekend)'], 'INRC2.pdf §2.5 S7'),
    _component('UNAVAILABILITY', '병가와 휴가 및 특정 근무 불가', 'hard', 'active unavailability requests', ['active_requests'],
               ['y[r.nurse_id,t,s] = 0 for t in r.dates, s in r.shifts'], 'project extension'),
    _component('COVERAGE_CHANGE', '필요 인원 변경', 'parameter_update', 'active coverage_change requests', ['active_requests', 'coverage'],
               ['delta[t,s,k] = sum(r affecting t,s,k) r.delta', 'minimum_effective = minimum+delta (must be nonnegative)', 'target_effective = max(0,target+delta)'], 'project extension'),
    _component('FREEZE_PAST', '과거 배정 고정', 'hard', 'previous_roster and as_of provided', ['previous_roster', 'as_of'],
               ['x[n,t,s,k] = 1{previous[n,t]==(s,k)} for date(t)<as_of'], 'project extension'),
    _component('CHANGES', '기준 근무표의 변경 비용', 'soft', 'rerostering', ['previous_roster', 'as_of', 'change_weight'],
               ['change[n,t] = w[n,t] if previous[n,t].shift==OFF', 'change[n,t] = 1-x[n,t,previous.shift,previous.skill] otherwise', 'cost = change_weight * sum(date(t)>=as_of) change[n,t]'], 'project policy; default weight 5'),
    _component('REPLACE', '기존 요청 대체', 'preprocessing', 'replace request in stream', ['request_history'],
               ['retire target_request_id; activate replacement under replacing request_id; then compose constraints/objective'], 'project request lifecycle'),
    _component('CANCEL', '기존 요청 취소', 'preprocessing', 'cancel request in stream', ['request_history'],
               ['retire active target_request_id; preserve other requests; then compose constraints/objective'], 'project request lifecycle'),
]

WEIGHT_COMPONENTS = {'optimal_coverage': 'S1', 'consecutive_same_shift': 'S2_SHIFT',
                     'consecutive_work': 'S2_WORK', 'consecutive_off': 'S3', 'preferences': 'S4',
                     'complete_weekends': 'S5', 'total_assignments': 'S6', 'working_weekends': 'S7'}


def _hash(value):
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')
    return hashlib.sha256(encoded).hexdigest()


def component_catalog():
    return {'schema_version': ANSWER_SCHEMA, 'formulation_version': FORMULATION_VERSION,
            'components': deepcopy(COMPONENTS),
            'run_definition': {
                'state': 'r[t] = z[t] ? r[t-1]+1 : 0; r[-1]=carry; z[-1]=1{carry>0}',
                'maximum_violation': 'over[t] = 1{r[t]>U}',
                'minimum_violation': 'short[t] = max(0,L-r[t-1]) if z[t-1]=1 and z[t]=0 else 0',
                'terminal_policy': 'No minimum-length charge for a run still open at the end of the 28-day horizon.',
                'linearization': 'FORMULATION.md §4; compile_model() emits all coefficients and explicit penalty variables.'},
            'excluded_extensions': ['change_cap', 'fairness', 'arbitrary objective weight overrides'],
            'exclusion_reason': 'Not requested by registered base instances; requires an explicit, separately versioned gold policy.'}


def _bind(instance, stream, previous_roster=None, as_of=None):
    """Bind an explicit canonical stream; shared by public API and small test fixtures."""
    if (previous_roster is None) != (as_of is None):
        raise ValueError('previous_roster and as_of must be provided together')
    dates = days_between(instance['start_date'], instance['end_date'])
    if as_of is not None and as_of not in dates:
        raise ValueError('as_of must be in this horizon')
    normalized = normalize_requests(stream, {'instance': instance})
    if normalized['status'] != 'ok':
        raise ValueError('Invalid canonical request stream: %r' % normalized)
    active = resolve_requests(normalized['requests'])
    for r in active:
        if r['kind'] == 'planning_instruction' and set(r['policy_refs']) - {
                'coverage', 'forbidden_successions', 'contracts', 'shift_types',
                'single_assignment_per_day', 'minimum_skill_coverage', 'required_skill_for_assignment'}:
            raise ValueError('Additional operating policies need a separately annotated gold specification')
    previous = None
    if previous_roster is not None:
        _, errors = roster_index(previous_roster, instance)
        if errors:
            raise ValueError('Invalid reference roster: %r' % errors[:3])
        previous = [{k: r.get(k) for k in ('nurse_id', 'date', 'shift', 'skill')}
                    for r in sorted(previous_roster, key=lambda r: (r['nurse_id'], r['date']))]
    shifts = work_shifts(instance)
    nurses = [{k: deepcopy(n[k]) for k in ('nurse_id', 'contract_id', 'skills')} for n in instance['nurses']]
    delta = Counter()
    for r in active:
        if r['kind'] == 'coverage_change':
            for d in r['dates']:
                for s in r['shifts']:
                    delta[d, s, r['skill']] += r['delta']
    coverage = []
    for c in instance['coverage']:
        adjustment = delta[c['date'], c['shift'], c['skill']]
        if c['minimum'] + adjustment < 0:
            raise ValueError('Coverage change produces a negative minimum')
        coverage.append({**deepcopy(c), 'delta': adjustment, 'minimum_effective': c['minimum'] + adjustment,
                         'target_effective': max(0, c['target'] + adjustment)})
    weekends = []
    for d in dates:
        sunday = (date.fromisoformat(d) + timedelta(days=1)).isoformat()
        if date.fromisoformat(d).weekday() == 5 and sunday in dates:
            weekends.append([d, sunday])
    parameters = {'nurses': nurses, 'dates': dates, 'shifts': shifts, 'skills': deepcopy(instance['skills']),
                  'coverage': coverage, 'contracts': deepcopy(instance['contracts']),
                  'shift_types': deepcopy(instance['shift_types']), 'history': deepcopy(instance['history']),
                  'forbidden_successions': deepcopy(instance['rules']['forbidden_successions']),
                  'weekends': weekends, 'active_requests': active,
                  'previous_roster': previous, 'as_of': as_of}
    weights = {k: instance['source_objective']['weights'][k] for k in WEIGHT_COMPONENTS}
    if any(type(v) is not int or v <= 0 for v in weights.values()):
        raise ValueError('This reference formulation requires positive integer S1-S7 weights')
    if previous is not None:
        weights['changes'] = CHANGE_WEIGHT
    base = ['LINK', 'H1', 'H2', 'H3', 'H4', 'S1', 'S2_SHIFT', 'S2_WORK', 'S3', 'S4', 'S5', 'S6', 'S7']
    selected = set(base)
    mappings = []
    for r in normalized['requests']:
        kind = r['kind']
        components = {'planning_instruction': base, 'preference': ['S4'],
                      'unavailability': ['UNAVAILABILITY'], 'coverage_change': ['COVERAGE_CHANGE', 'H2', 'S1'],
                      'replace': ['REPLACE'], 'cancel': ['CANCEL']}[kind]
        selected.update(components)
        if kind == 'replace':
            replacement_component = 'S4' if r['replacement']['kind'] == 'preference' else 'UNAVAILABILITY'
            selected.add(replacement_component)
            components = list(components) + [replacement_component]
        is_active = any(a['request_id'] == r['request_id'] for a in active)
        action = {'operation': 'retain_source_policy', 'policy_refs': r.get('policy_refs', [])}
        individual = r['replacement'] if kind == 'replace' else r
        if individual['kind'] in ('preference', 'unavailability'):
            names = ['y|%s|%s|%s' % (individual['nurse_id'], d, s)
                     for d in individual['dates'] for s in individual['shifts']]
            action = ({'operation': 'add_objective_terms', 'terms': [[name, weights['preferences']] for name in names]}
                      if individual['kind'] == 'preference' else
                      {'operation': 'fix_variables', 'variables': names, 'value': 0})
        elif kind == 'coverage_change':
            action = {'operation': 'adjust_coverage', 'cells': [
                {'date': d, 'shift': s, 'skill': r['skill'], 'delta': r['delta']}
                for d in r['dates'] for s in r['shifts']], 'affects': ['minimum_effective', 'target_effective']}
        elif kind == 'cancel':
            action = {'operation': 'retire_request', 'target_request_id': r['target_request_id']}
        if kind == 'replace':
            action = {'operation': 'replace_request', 'target_request_id': r['target_request_id'],
                      'new_request_id': r['request_id'], 'replacement_action': action}
        mappings.append({'request_id': r['request_id'], 'kind': kind, 'components': list(components),
                         'active_after_resolution': is_active,
                         'binding': deepcopy(r), 'modeling_action': action})
    if previous is not None:
        selected.update(['FREEZE_PAST', 'CHANGES'])
    semantics = {'parameters': parameters, 'weights': weights, 'formulation_version': FORMULATION_VERSION,
                 'component_catalog_sha256': _hash(component_catalog())}
    return {'schema_version': ANSWER_SCHEMA, 'formulation_version': FORMULATION_VERSION,
            'instance_id': instance['instance_id'], 'problem': 'rerostering' if previous is not None else 'rostering',
            'case_id': instance['instance_id'] + '_' + _hash(semantics)[:16],
            'semantic_input_sha256': _hash(semantics),
            'component_catalog': '../../modeling/components.json',
            'component_catalog_sha256': _hash(component_catalog()),
            'variable_families': {
                'x[n,t,s,k]': {'domain': 'binary', 'indices': 'n in nurses; t in dates; s in shifts; k in nurse.skills',
                               'meaning': 'assign nurse n to exactly one skill role k on shift s at t'},
                'y[n,t,s]': {'domain': 'binary', 'meaning': 'nurse works shift s at t'},
                'w[n,t]': {'domain': 'binary', 'meaning': 'nurse works any shift at t'},
                'run[n,stream,t]': {'domain': 'integer [0,carry+H]', 'meaning': 'current run length; stream is a shift, work or off'},
                'over[n,stream,t]': {'domain': 'binary', 'meaning': 'one newly excessive run day'},
                'short[n,stream,t]': {'domain': 'integer [0,L]', 'meaning': 'shortage of a run that closes before t'},
                'weekend[n,j]': {'domain': 'binary', 'meaning': 'works at least one day of weekend j'},
                'penalty': {'domain': 'nonnegative integer, explicit finite bounds in expanded model',
                            'meaning': 'coverage shortfall, incomplete weekend, total and weekend excess/shortfall'},
                'change[n,t]': {'domain': 'binary; rerostering only', 'meaning': 'shift or assigned skill differs from reference'}},
            'components': [c['component_id'] for c in COMPONENTS if c['component_id'] in selected],
            'parameters': parameters, 'request_history': normalized['requests'], 'request_mapping': mappings,
            'objective': {'sense': 'minimize', 'aggregation': 'weighted_sum', 'weights': weights,
                          'component_by_weight': {**WEIGHT_COMPONENTS, **({'changes': 'CHANGES'} if previous else {})}},
            'boundary_policy': {'left': 'Carry run lengths, last shift and cumulative counters from history.',
                                'right': 'Open terminal runs incur excess-day charges, but no minimum-run closure charge.',
                                'past': 'All hard constraints remain in force; frozen assignments cannot override an absence.'},
            'solution_status': {'feasibility': 'not_certified', 'optimality': 'not_computed', 'schedule': None}}


def build_modeling_answer(instance_id, *, additional_requests=None, previous_roster=None, as_of=None):
    """Compose gold from initial interpretations plus disclosed canonical events.

    Does not interpret raw text, infer optional operating policies, or solve.
    For events, pass only requests already disclosed at as_of; the caller owns
    disclosure filtering. Custom temporal answers are returned, not auto-saved.
    """
    instance = load_instance(instance_id)
    initial = read_json(ROOT / 'evaluation' / (instance_id + '.json'))['initial_requests']
    return _bind(instance, initial + deepcopy(additional_requests or []), previous_roster, as_of)


def compile_model(answer):
    """Expand an answer to explicit integer variables, linear rows and objective.

    All penalties are explicit variables. No backend-specific soft-row behavior
    or external compiler is needed. Keep this large expansion in memory unless
    a caller deliberately exports it for solver diagnostics.
    """
    if answer['component_catalog_sha256'] != _hash(component_catalog()):
        raise ValueError('Component catalog does not match this compiler version')
    p, weights = answer['parameters'], answer['objective']['weights']
    variables, rows, costs = {}, [], []

    def var(name, lo=0, hi=1):
        if name in variables:
            raise ValueError('Duplicate variable: ' + name)
        variables[name] = {'type': 'integer', 'lb': lo, 'ub': hi}
        return name

    def row(terms, sense, rhs, group):
        combined = Counter()
        for name, coefficient in terms:
            if name not in variables:
                raise ValueError('Unknown variable: ' + name)
            combined[name] += coefficient
        rows.append({'row_id': '%s:%06d' % (group, len(rows)), 'component_id': group,
                     'terms': [[n, c] for n, c in combined.items() if c], 'sense': sense, 'rhs': rhs})

    def cost(name, weight, component):
        costs.append({'variable': name, 'coefficient': weight, 'component_id': component})

    dates, shifts = p['dates'], p['shifts']
    H = len(dates)
    contracts = {c['contract_id']: c for c in p['contracts']}
    history = {h['nurse_id']: h for h in p['history']}
    x, y, w = {}, {}, {}
    for n in p['nurses']:
        nid = n['nurse_id']
        for d in dates:
            cell = []
            for s in shifts:
                same = []
                for k in n['skills']:
                    name = var('x|%s|%s|%s|%s' % (nid, d, s, k))
                    x[nid, d, s, k] = name
                    same.append((name, 1))
                    cell.append((name, 1))
                y[nid, d, s] = var('y|%s|%s|%s' % (nid, d, s))
                row(same + [(y[nid, d, s], -1)], '==', 0, 'LINK')
            w[nid, d] = var('w|%s|%s' % (nid, d))
            row([(w[nid, d], 1)] + [(y[nid, d, s], -1) for s in shifts], '==', 0, 'LINK')
            row(cell, '<=', 1, 'H1')
    for c in p['coverage']:
        d, s, k = c['date'], c['shift'], c['skill']
        terms = [(x[n['nurse_id'], d, s, k], 1) for n in p['nurses'] if k in n['skills']]
        row(terms, '>=', c['minimum_effective'], 'H2')  # keep even 0 >= positive
        shortage = var('cov|%s|%s|%s' % (d, s, k), hi=c['target_effective'])
        row(terms + [(shortage, 1)], '>=', c['target_effective'], 'S1')
        cost(shortage, weights['optimal_coverage'], 'S1')
    for n in p['nurses']:
        nid = n['nurse_id']
        for a, b in p['forbidden_successions']:
            if history[nid]['last_shift'] == a:
                row([(y[nid, dates[0], b], 1)], '==', 0, 'H3')
            for before, after in zip(dates, dates[1:]):
                row([(y[nid, before, a], 1), (y[nid, after, b], 1)], '<=', 1, 'H3')
    for r in p['active_requests']:
        if r['kind'] in ('preference', 'unavailability'):
            for d in r['dates']:
                for s in r['shifts']:
                    name = y[r['nurse_id'], d, s]
                    if r['kind'] == 'preference':
                        cost(name, weights['preferences'], 'S4')
                    else:
                        row([(name, 1)], '==', 0, 'UNAVAILABILITY')

    def runs(nid, tag, seq, carry, low, high, weight, component, off=False):
        # Independent counter recurrence, rather than the agent's sliding windows.
        M = carry + H + 1
        prior_length = None
        for t, d in enumerate(dates):
            current = var('run|%s|%s|%s' % (nid, tag, d), hi=carry + H)
            over = var('over|%s|%s|%s' % (nid, tag, d))
            short = var('short|%s|%s|%s' % (nid, tag, d), hi=low)
            zc, zcoef = (1, -1) if off else (0, 1)
            pc = carry if t == 0 else 0
            previous = [] if t == 0 else [(prior_length, 1)]
            row([(current, 1), (seq[t], -M * zcoef)], '<=', M * zc, component)
            row([(current, 1)] + [(v, -c) for v, c in previous], '<=', 1 + pc, component)
            row([(current, 1)] + [(v, -c) for v, c in previous] + [(seq[t], -M * zcoef)],
                '>=', 1 - M + pc + M * zc, component)
            row([(current, 1), (over, -M)], '<=', high, component)
            pzc = int(carry > 0) if t == 0 else zc
            pz = [] if t == 0 else [(seq[t - 1], zcoef)]
            row([(short, 1)] + previous + [(v, -low * c) for v, c in pz] + [(seq[t], low * zcoef)],
                '>=', -pc + low * pzc - low * zc, component)
            cost(over, weight, component)
            cost(short, weight, component)
            prior_length = current

    for n in p['nurses']:
        nid = n['nurse_id']
        c, h = contracts[n['contract_id']], history[nid]
        for st in p['shift_types']:
            s = st['shift_id']
            runs(nid, s, [y[nid, d, s] for d in dates], h['consecutive_same_shift'] if h['last_shift'] == s else 0,
                 st['min_consecutive'], st['max_consecutive'], weights['consecutive_same_shift'], 'S2_SHIFT')
        work = [w[nid, d] for d in dates]
        runs(nid, 'work', work, h['consecutive_work'], c['min_consecutive_work'], c['max_consecutive_work'],
             weights['consecutive_work'], 'S2_WORK')
        runs(nid, 'off', work, h['consecutive_off'], c['min_consecutive_off'], c['max_consecutive_off'],
             weights['consecutive_off'], 'S3', off=True)
        weekends = []
        for j, (sa, su) in enumerate(p['weekends']):
            v = var('weekend|%s|%d' % (nid, j))
            weekends.append((v, 1))
            row([(v, 1), (w[nid, sa], -1)], '>=', 0, 'LINK')
            row([(v, 1), (w[nid, su], -1)], '>=', 0, 'LINK')
            row([(v, 1), (w[nid, sa], -1), (w[nid, su], -1)], '<=', 0, 'LINK')
            if c['complete_weekends']:
                incomplete = var('complete|%s|%d' % (nid, j))
                row([(incomplete, 1), (w[nid, sa], -1), (w[nid, su], 1)], '>=', 0, 'S5')
                row([(incomplete, 1), (w[nid, sa], 1), (w[nid, su], -1)], '>=', 0, 'S5')
                cost(incomplete, weights['complete_weekends'], 'S5')
        low = var('total_low|' + nid, hi=c['min_assignments'])
        high = var('total_high|' + nid, hi=h['total_assignments'] + H)
        row([(v, 1) for v in work] + [(low, 1)], '>=', c['min_assignments'] - h['total_assignments'], 'S6')
        row([(v, 1) for v in work] + [(high, -1)], '<=', c['max_assignments'] - h['total_assignments'], 'S6')
        cost(low, weights['total_assignments'], 'S6')
        cost(high, weights['total_assignments'], 'S6')
        excess = var('weekend_over|' + nid, hi=h['total_working_weekends'] + len(weekends))
        row(weekends + [(excess, -1)], '<=', c['max_working_weekends'] - h['total_working_weekends'], 'S7')
        cost(excess, weights['working_weekends'], 'S7')
    if p['previous_roster'] is not None:
        prev = {(r['nurse_id'], r['date']): r for r in p['previous_roster']}
        for n in p['nurses']:
            nid = n['nurse_id']
            for d in dates:
                old = prev[nid, d]
                if d < p['as_of']:
                    for s in shifts:
                        for k in n['skills']:
                            row([(x[nid, d, s, k], 1)], '==', int((s, k) == (old['shift'], old['skill'])), 'FREEZE_PAST')
                else:
                    changed = var('change|%s|%s' % (nid, d))
                    if old['shift'] == 'OFF':
                        row([(changed, 1), (w[nid, d], -1)], '==', 0, 'CHANGES')
                    else:
                        row([(changed, 1), (x[nid, d, old['shift'], old['skill']], 1)], '==', 1, 'CHANGES')
                    cost(changed, weights['changes'], 'CHANGES')
    return {'schema_version': 'explicit-integer-linear-model/1.0', 'case_id': answer['case_id'],
            'variables': variables, 'constraints': rows,
            'objective': {'sense': 'minimize', 'constant': 0, 'terms': costs}}


def _complete_values(answer, roster):
    """Construct minimal-cost auxiliaries for a fixed roster without optimization."""
    p = answer['parameters']
    shape = {'start_date': p['dates'][0], 'end_date': p['dates'][-1], 'nurses': p['nurses'],
             'shifts': [{'shift_id': s} for s in p['shifts'] + ['OFF']]}
    cells, errors = roster_index(roster, shape)
    if errors:
        raise ValueError('Invalid roster structure: %r' % errors[:3])
    values = {}
    contracts = {c['contract_id']: c for c in p['contracts']}
    history = {h['nurse_id']: h for h in p['history']}
    for n in p['nurses']:
        nid = n['nurse_id']
        c, h = contracts[n['contract_id']], history[nid]
        working = []
        for d in p['dates']:
            a = cells[nid, d]
            working.append(int(a['shift'] != 'OFF'))
            values['w|%s|%s' % (nid, d)] = working[-1]
            for s in p['shifts']:
                values['y|%s|%s|%s' % (nid, d, s)] = int(a['shift'] == s)
                for k in n['skills']:
                    values['x|%s|%s|%s|%s' % (nid, d, s, k)] = int((a['shift'], a['skill']) == (s, k))
        streams = [(st['shift_id'], [int(cells[nid, d]['shift'] == st['shift_id']) for d in p['dates']],
                    h['consecutive_same_shift'] if h['last_shift'] == st['shift_id'] else 0,
                    st['min_consecutive'], st['max_consecutive']) for st in p['shift_types']]
        streams += [('work', working, h['consecutive_work'], c['min_consecutive_work'], c['max_consecutive_work']),
                    ('off', [1 - v for v in working], h['consecutive_off'], c['min_consecutive_off'], c['max_consecutive_off'])]
        for tag, seq, carry, low, high in streams:
            length = carry
            for d, on in zip(p['dates'], seq):
                short = max(0, low - length) if length > 0 and not on else 0
                length = length + 1 if on else 0
                values['run|%s|%s|%s' % (nid, tag, d)] = length
                values['over|%s|%s|%s' % (nid, tag, d)] = int(length > high)
                values['short|%s|%s|%s' % (nid, tag, d)] = short
        wk_count = 0
        for j, (sa, su) in enumerate(p['weekends']):
            a, b = int(cells[nid, sa]['shift'] != 'OFF'), int(cells[nid, su]['shift'] != 'OFF')
            values['weekend|%s|%d' % (nid, j)] = max(a, b)
            wk_count += max(a, b)
            if c['complete_weekends']:
                values['complete|%s|%d' % (nid, j)] = abs(a - b)
        total = h['total_assignments'] + sum(working)
        values['total_low|' + nid] = max(0, c['min_assignments'] - total)
        values['total_high|' + nid] = max(0, total - c['max_assignments'])
        values['weekend_over|' + nid] = max(0, h['total_working_weekends'] + wk_count - c['max_working_weekends'])
    counts = Counter((d, a['shift'], a['skill']) for (_, d), a in cells.items())
    for c in p['coverage']:
        key = c['date'], c['shift'], c['skill']
        values['cov|%s|%s|%s' % key] = max(0, c['target_effective'] - counts[key])
    if p['previous_roster'] is not None:
        for r in p['previous_roster']:
            if r['date'] >= p['as_of']:
                values['change|%s|%s' % (r['nurse_id'], r['date'])] = int(
                    cells[r['nurse_id'], r['date']] != {'shift': r['shift'], 'skill': r['skill']})
    return values


def evaluate_modeling_answer(answer, roster):
    """Check a roster against expanded gold equations and return objective breakdown.

    A valid result means this roster satisfies hard equations, not that it is optimal.
    Penalty auxiliaries are minimized analytically for the supplied roster.
    """
    model = compile_model(answer)
    values = _complete_values(answer, roster)
    errors = []
    for name, v in model['variables'].items():
        value = values[name]
        if not v['lb'] <= value <= v['ub']:
            errors.append({'variable': name, 'code': 'bound_violation'})
    for row in model['constraints']:
        lhs = sum(values[n] * c for n, c in row['terms'])
        valid = {'==': lhs == row['rhs'], '<=': lhs <= row['rhs'], '>=': lhs >= row['rhs']}[row['sense']]
        if not valid:
            errors.append({'row_id': row['row_id'], 'component_id': row['component_id'],
                           'lhs': lhs, 'sense': row['sense'], 'rhs': row['rhs']})
    costs = Counter({v: 0 for v in WEIGHT_COMPONENTS.values()})
    for term in model['objective']['terms']:
        costs[term['component_id']] += values[term['variable']] * term['coefficient']
    return {'valid': not errors, 'errors': errors, 'objective': sum(costs.values()),
            'cost_by_component': dict(costs), 'optimality': 'not_assessed'}


def _summary(answer, counts):
    p = answer['parameters']
    lines = ['# ' + answer['instance_id'] + ' 모델링 답지', '',
             '이 문서는 공통 수식에 이 인스턴스의 실제 값을 연결한 답지입니다. 최적 스케줄은 아직 계산하지 않았습니다.', '',
             '- 공통 수식: [FORMULATION.md](../../modeling/FORMULATION.md)',
             '- 전체 파라미터와 요청별 연결: [model.json](model.json)',
             '- 모델 해시와 검증 상태: [manifest.json](manifest.json)', '',
             '| 항목 | 값 |', '|---|---|',
             '| 기간 | %s ~ %s |' % (p['dates'][0], p['dates'][-1]),
             '| 간호사 / 날짜 / 근무조 / 자격 | %d / %d / %d / %d |' % (len(p['nurses']), len(p['dates']), len(p['shifts']), len(p['skills'])),
             '| 전개한 정수 변수 / 선형 제약 | %d / %d |' % (counts['variables'], counts['constraints']), '',
             '## 선택된 구성요소', '', ', '.join(answer['components']), '',
             '## 목적함수 가중치', '', '| 구성요소 | 가중치 |', '|---|---:|']
    lines += ['| %s | %d |' % (WEIGHT_COMPONENTS.get(k, 'CHANGES'), v) for k, v in answer['objective']['weights'].items()]
    lines += ['', '## 월초 요청 → 수식', '',
              '아래 날짜와 근무조는 자연어 표현이 아닌 정규화된 정답 값입니다. 모든 요청은 model.json에 포함됩니다.', '',
              '| 요청 | 종류 | 대상 | 날짜 | 근무조 | 모델링 |', '|---|---|---|---|---|---|']
    for m in answer['request_mapping']:
        r = m['binding']
        lines.append('| %s | %s | %s | %s | %s | %s |' % (r['request_id'], r['kind'], r.get('nurse_id', '병동 전체'),
                     ', '.join(r.get('dates', [])) or '전체 기간', ', '.join(r.get('shifts', [])) or '전체 근무조', ', '.join(m['components'])))
    lines += ['', 'S4의 각 행은 `%d × Σ y[해당 간호사, 해당 날짜, 요청한 근무조]` 목적항입니다.' % answer['objective']['weights']['preferences'],
              'H1~H4 및 S1~S7의 계약·수요·이력 조건도 함께 포함됩니다. 자연어에 반복해서 쓰지 않아도 기본 조건을 생략하지 않습니다.', '',
              '## 실제 수식 적용 예', '']
    example = next((m for m in answer['request_mapping'] if m['kind'] == 'preference'), None)
    if example:
        terms = example['modeling_action']['terms']
        lines += ['요청 `%s`는 다음 목적항을 추가합니다. 변수 이름의 날짜는 절대 날짜입니다.' % example['request_id'], '',
                  '```text', ' + '.join('%d * %s' % (weight, name) for name, weight in terms), '```', '']
    demand = next((c for c in p['coverage'] if c['minimum_effective'] > 0), None)
    if demand:
        names = ['x[%s,%s,%s,%s]' % (n['nurse_id'], demand['date'], demand['shift'], demand['skill'])
                 for n in p['nurses'] if demand['skill'] in n['skills']]
        lines += ['최소 인원(H2)의 한 행:', '', '```text',
                  ' + '.join(names) + ' >= %d' % demand['minimum_effective'], '```', '']
    return '\n'.join(lines)


def build_answer_resources():
    """Only curated modeling specifications; no schedules or solver logs."""
    resources = {'evaluation/modeling/components.json': component_catalog()}
    index = {'schema_version': ANSWER_SCHEMA, 'formulation_version': FORMULATION_VERSION, 'instances': {}}
    for iid in read_json(ROOT / 'catalog.json')['instances']:
        answer = build_modeling_answer(iid)
        expanded = compile_model(answer)
        counts = {'variables': len(expanded['variables']), 'constraints': len(expanded['constraints']),
                  'constraints_by_component': dict(Counter(r['component_id'] for r in expanded['constraints']))}
        folder = 'evaluation/gold/' + iid + '/'
        manifest = {'schema_version': ANSWER_SCHEMA, 'instance_id': iid, 'case_id': answer['case_id'],
                    'formulation_version': FORMULATION_VERSION, 'semantic_input_sha256': answer['semantic_input_sha256'],
                    'model_sha256': _hash(answer), 'expanded_model_sha256': _hash(expanded),
                    'component_catalog_sha256': answer['component_catalog_sha256'], 'model_size': counts,
                    'compiler_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    'validation': {'method': 'independent data-only counter formulation; see data/tests/test_modeling.py',
                                   'human_review': 'not_recorded', 'solver_run': 'not_performed'},
                    'solution': {'status': 'not_computed', 'schedule_path': None, 'objective': None,
                                 'best_bound': None, 'gap': None, 'solver': None}}
        resources[folder + 'model.json'] = answer
        resources[folder + 'manifest.json'] = manifest
        resources[folder + 'MODEL.md'] = _summary(answer, counts)
        index['instances'][iid] = {'model': folder + 'model.json', 'manifest': folder + 'manifest.json',
                                   'readable_answer': folder + 'MODEL.md'}
    resources['evaluation/modeling/catalog.json'] = index
    return resources


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Verify generated answer keys without writing')
    args = parser.parse_args()
    mismatches = []
    resources = build_answer_resources()
    for relative, payload in resources.items():
        path = ROOT / relative
        serialized = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False, indent=2) + '\n'
        if args.check:
            if not path.exists() or path.read_text(encoding='utf-8') != serialized:
                mismatches.append(relative)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(serialized, encoding='utf-8')
    if mismatches:
        parser.exit(1, 'Missing/stale modeling answers: ' + ', '.join(mismatches) + '\n')
    print(('Verified' if args.check else 'Generated') + ' %d modeling answer resources; no solver was run.' % len(resources))


if __name__ == '__main__':
    main()
