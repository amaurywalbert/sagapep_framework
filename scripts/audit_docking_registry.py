"""Reproducible multi-package audit; creates only a new results directory.

Uses an explicitly UNVERIFIED audit scope, never a claim about training equivalence.
Run from an environment where sagapep is installed (python -m pip install -e .).
"""
import argparse
from pathlib import Path

from sagapep.artifacts import file_digest, new_experiment, write_json
from sagapep.docking_repository import DockingRepository
from sagapep.external_import import import_poses


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--files', nargs='+', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=Path('results/docking_audits'))
    args = parser.parse_args()
    output = new_experiment(args.output, 'docking_audit')
    document = {'method': 'HPEPDOCK', 'scoring_function': 'ITScore',
                'verification_status': 'UNVERIFIED', 'campaign_id': output.name}
    write_json(output / 'audit_protocol.json', document)
    before = {str(p.resolve()): file_digest(p) for p in args.files}
    per_file, all_sequences, all_poses = [], set(), set()
    with DockingRepository(output / 'audit.sqlite') as repo:
        for path in args.files:
            frame, _ = import_poses([path], separate_jobs=True)
            all_sequences.update(frame.peptide)
            all_poses.update((str(r.job_id), r.peptide, r.rank) for r in frame.itertuples())
            per_file.append({'path': str(path.resolve()), 'sha256': before[str(path.resolve())],
                'sequences': int(frame.peptide.nunique()), 'poses': len(frame),
                'result': repo.import_file(path, document)})
        counts = repo.counts()
        if counts['peptides'] != len(all_sequences) or counts['docking_poses'] != len(all_poses):
            raise AssertionError('Stored counts differ from exact identities in imported packages.')
        for path in args.files:
            if repo.import_file(path, document)['status'] != 'DUPLICATE':
                raise AssertionError('Reimport was not idempotent.')
        after = repo.counts()
        for table in ('peptides', 'docking_jobs', 'docking_evaluations', 'docking_poses'):
            if after[table] != counts[table]:
                raise AssertionError('Reimport changed scientific records.')
        report = {'files': per_file, 'counts_before_reimport': counts, 'counts_after_reimport': after,
            'unique_sequences': len(all_sequences), 'exact_duplicate_sequences_between_packages':
                sum(item['sequences'] for item in per_file) - len(all_sequences),
            'integrity': repo.integrity(), 'originals_unchanged':
                before == {str(p.resolve()): file_digest(p) for p in args.files}}
    if not report['originals_unchanged']:
        raise AssertionError('Original packages changed.')
    write_json(output / 'audit.json', report)
    print(output.resolve())
    print(f"{len(args.files)} packages; {len(all_sequences)} exact sequences; {counts['docking_evaluations']} evaluations; {counts['docking_poses']} poses")


if __name__ == '__main__':
    main()
