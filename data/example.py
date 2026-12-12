"""Preview source-backed inputs; no schedule creation or simulated solver."""

import argparse
import json
from pathlib import Path

from . import get_observation, load_instance, generate_scenario


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scenario', default='single_sick')
    parser.add_argument('--as-of', help='Observation date; defaults to day 1')
    parser.add_argument('--roster-file', help='Actual full-horizon roster JSON from your agent/solver')
    parser.add_argument('--instance', default='inrc2_30n_28d')
    parser.add_argument('--seed', type=int, default=42)
    args = parser.parse_args()
    scenario = generate_scenario(args.instance, args.scenario, args.seed)
    instance = load_instance(scenario['instance_id'])
    roster = json.loads(Path(args.roster_file).read_text(encoding='utf-8')) if args.roster_file else None
    try:
        view = get_observation(scenario, args.as_of or instance['start_date'], roster)
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps({'mode': 'INPUT_PREVIEW_NO_ROSTER_CREATED', 'instance_id': instance['instance_id'],
                      'common_scenario_id': args.scenario, 'seed': args.seed,
                      'source_dataset': instance['provenance']['dataset'], 'source_weeks': instance['provenance']['week_ids'],
                      'as_of': view['as_of'], 'nurses': len(instance['nurses']),
                      'working_shift_ids': [s['shift_id'] for s in instance['shifts'] if s['shift_id'] != 'OFF'],
                      'visible_requests': len(view['requests']), 'new_events': view['new_events'],
                      'fixed_assignments': len(view['fixed_assignments']),
                      'modifiable_dates': len(view['modifiable_dates'])}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
