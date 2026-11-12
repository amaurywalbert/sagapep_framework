"""Reproducible software demo. Synthetic scores apply ONLY to demo_synthetic."""
import argparse
from collections import Counter
import json
from pathlib import Path

import pandas as pd

from sagapep.artifact_names import artifact_path, begin_artifacts, publish_artifacts
from sagapep.dataset_builder import generate_dataset, read_pending
from sagapep.dataset_finalize import dataset_status, finalize_dataset, import_results
from sagapep.dataset_sampling import SamplingConfig


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path, help='New, nonexistent directory.')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    begin_artifacts(args.output, dataset=['lhs_article','random_article','demo_synthetic'], stage='demo',run_id=args.output.name)
    root = args.output / 'data'
    summary = {'scope': 'Synthetic software demonstration; no docking performed.', 'datasets': {}}
    for method in ('lhs', 'random'):
        identifier = method + '_article'
        generate_dataset(identifier, SamplingConfig(method=method, preset='article-296'), root)
        _, manifest, sequences = read_pending(root, identifier)
        summary['datasets'][identifier] = {'count': len(sequences), 'unique': len(set(sequences)),
            'distribution': dict(Counter(map(len, sequences))), 'state': manifest['state'],
            'collisions': manifest['collisions'], 'regenerations': manifest['regenerations']}
    identifier = 'demo_synthetic'
    generate_dataset(identifier, SamplingConfig(method='random', size=6, min_residues=1, max_residues=3), root)
    sequences = read_pending(root, identifier)[2]
    protocol = {'method': 'synthetic_fixture', 'scoring_function': 'synthetic_fixture',
        'target_name': 'synthetic fixture only', 'campaign_id': 'demo-synthetic',
        'verification_status': 'UNVERIFIED', 'reference_definition': 'rank1'}
    (artifact_path(args.output, 'synthetic_protocol.json', write=True, context={'dataset':'demo_synthetic'})).write_text(json.dumps(protocol, indent=2), encoding='utf-8')
    database = artifact_path(args.output, 'synthetic.sqlite', write=True, context={'dataset':'demo_synthetic'})
    for index, block in enumerate((sequences[:2], sequences[2:]), 1):
        source = artifact_path(args.output, f'synthetic_scores_{index}.csv', write=True, context={'dataset':'demo_synthetic'})
        pd.DataFrame({'peptide': block, 'docking_score': [-10. - i for i in range(len(block))],
                      'job_id': f'synthetic_job_{index}'}).to_csv(source, index=False)
        import_results(identifier, [source], database, root, protocol=protocol)
        status = dataset_status(identifier, root, database=database)
        summary[f'after_import_{index}'] = {k: v for k, v in status.items() if k != 'sequences'}
    final = finalize_dataset(identifier, database, root)
    summary['synthetic_final_csv'] = str(final.resolve())
    summary['synthetic_final_rows'] = pd.read_csv(final).to_dict('records')
    (artifact_path(args.output, 'summary.json', write=True, context={'dataset':'demo_synthetic'})).write_text(json.dumps(summary, indent=2), encoding='utf-8')
    publish_artifacts(args.output, dataset=['lhs_article','random_article','demo_synthetic'], stage='demo')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
