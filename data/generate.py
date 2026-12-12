"""Build/check source-backed INRC-II instances and project event extensions."""

import argparse
import json

from .instances import ROOT, VERSION, _build_instance, read_json
from .scenarios import TEMPLATES, COMMON_SCENARIOS

# Exact files produced by the superseded synthetic implementation. Never prune
# arbitrary data/ files or anything under the user's original INRC2/ directory.
LEGACY_FILES = [f'{folder}/ward12_2027_{month}.json' for folder in ('instances', 'evaluation') for month in ('02', '03', '04')]
LEGACY_FILES += ['scenarios/sequential_changes.json', 'scenarios/clarification_needed.json']
LEGACY_FILES += ['evaluation/' + name + '.json' for name in ('single_sick', 'advance_notice', 'sequential_changes', 'compound_disruption', 'clarification_needed', 'infeasible_shortage')]


def build_resources():
    manifest = read_json(ROOT / 'source_manifest.json')
    if manifest['horizon_days'] != 28 or manifest['schema_version'] != VERSION:
        raise ValueError('Only schema 2.0 / 28-day source instances are supported')
    resources, instances, oracles = {}, {}, {}
    catalog = {'schema_version': VERSION, 'instances': {}, 'scenarios': {}}
    for config in manifest['instances']:
        instance, oracle = _build_instance(config, manifest['calendar_start'])
        identifier = instance['instance_id']
        if identifier in instances:
            raise ValueError('Duplicate instance ID')
        resources['instances/' + identifier + '.json'] = instance
        resources['evaluation/' + identifier + '.json'] = oracle
        instances[identifier], oracles[identifier] = instance, oracle
        catalog['instances'][identifier] = 'instances/' + identifier + '.json'
    for definition in COMMON_SCENARIOS:
        identifier = definition['scenario_id']
        resources['scenarios/' + identifier + '.json'] = {'schema_version': VERSION, **definition}
        catalog['scenarios'][identifier] = 'scenarios/' + identifier + '.json'
    resources['event_templates.json'] = {'schema_version': VERSION, 'origin': 'project_extension', 'templates': TEMPLATES}
    resources['catalog.json'] = catalog
    return resources


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Compare against source without writing')
    args = parser.parse_args()
    resources = build_resources()
    mismatches = []
    for relative, payload in resources.items():
        path = ROOT / relative
        serialized = json.dumps(payload, ensure_ascii=False, indent=2) + '\n'
        if args.check:
            if not path.exists() or path.read_text(encoding='utf-8') != serialized:
                mismatches.append(relative)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(serialized, encoding='utf-8')
    for relative in LEGACY_FILES:
        path = ROOT / relative
        if path.exists():
            if args.check:
                mismatches.append(relative + ' (obsolete synthetic resource)')
            else:
                path.unlink()
    if mismatches:
        parser.exit(1, 'Missing/stale/obsolete resources: ' + ', '.join(mismatches) + '\n')
    print(('Verified' if args.check else 'Generated') + ' %d INRC-II-backed resources under data/' % len(resources))


if __name__ == '__main__':
    main()
