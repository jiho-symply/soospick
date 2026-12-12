"""List/export instance x common scenario x seed combinations for inspection.

Runner-only preview: contains future event dates/text. Does not run an agent,
create rosters, or measure performance. CSV/JSON exports stay inside data/.
"""

import argparse
import csv
import json
from itertools import product
from pathlib import Path

from . import generate_scenario, load_expectations, load_instance
from .instances import ROOT, read_json


def collect_cases(seeds, instance_ids=None, scenario_ids=None):
    catalog = read_json(ROOT / 'catalog.json')
    instances = list(catalog['instances']) if instance_ids is None else list(instance_ids)
    scenarios = list(catalog['scenarios']) if scenario_ids is None else list(scenario_ids)
    if not seeds or any(type(seed) is not int for seed in seeds) or len(set(seeds)) != len(seeds):
        raise ValueError('Provide distinct integer seeds')
    if len(set(instances)) != len(instances) or len(set(scenarios)) != len(scenarios):
        raise ValueError('Instance and scenario IDs must be distinct')
    cases = []
    for iid, sid, seed in product(instances, scenarios, seeds):
        case = generate_scenario(iid, sid, seed)
        instance = load_instance(iid)
        gold = load_expectations(case)
        targets = sorted({e['message']['speaker']['nurse_id'] for e in case['events']
                          if e['message']['speaker'].get('nurse_id')})
        summary = {
            'case_id': case['scenario_id'], 'instance_id': iid, 'nurse_count': len(instance['nurses']),
            'common_scenario_id': sid, 'seed': seed,
            'announced_on': '; '.join(sorted({e['announced_on'] for e in case['events']})),
            'event_count': len(case['events']), 'target_nurses': '; '.join(targets),
            'feasibility': gold['feasibility'],
            'event_texts': '\n'.join(e['event_id'] + ': ' + e['message']['text'] for e in case['events']),
        }
        cases.append({'summary': summary, 'scenario': case})
    return cases


def _export_path(value):
    path = Path(value).resolve()
    if ROOT != path.parent and ROOT not in path.parents:
        raise ValueError('Preview exports must be saved inside data/')
    if path.exists():
        raise ValueError('Export already exists; choose a new filename: ' + str(path))
    return path


def main():
    catalog = read_json(ROOT / 'catalog.json')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seeds', type=int, nargs='+', default=[0, 1, 42])
    parser.add_argument('--instances', nargs='+', choices=list(catalog['instances']))
    parser.add_argument('--scenarios', nargs='+', choices=list(catalog['scenarios']))
    parser.add_argument('--csv', help='Write one row per case, UTF-8 BOM for Excel')
    parser.add_argument('--json', help='Write summaries and complete generated events')
    args = parser.parse_args()
    try:
        cases = collect_cases(args.seeds, args.instances, args.scenarios)
        paths = {kind: _export_path(value) for kind, value in [('csv', args.csv), ('json', args.json)] if value}
        if len(set(paths.values())) != len(paths):
            raise ValueError('CSV and JSON must use different output files')
    except ValueError as error:
        parser.error(str(error))
    print('Instance         Scenario               Seed  Public date  Events  Target nurses')
    for item in cases:
        r = item['summary']
        print(f"{r['instance_id']:<16} {r['common_scenario_id']:<22} {r['seed']:>5}  {r['announced_on']}  {r['event_count']:>6}  {r['target_nurses']}")
    print(f'Total: {len(cases)} cases (future events included; input preview, not experiment results)')
    for kind, path in paths.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        if kind == 'csv':
            with path.open('x', encoding='utf-8-sig', newline='') as stream:
                writer = csv.DictWriter(stream, fieldnames=list(cases[0]['summary']))
                writer.writeheader()
                writer.writerows(c['summary'] for c in cases)
        else:
            with path.open('x', encoding='utf-8') as stream:
                json.dump(cases, stream, ensure_ascii=False, indent=2)
                stream.write('\n')
        print('Saved: ' + str(path))


if __name__ == '__main__':
    main()
