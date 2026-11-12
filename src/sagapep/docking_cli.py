"""CLI adapters; the interactive menu delegates to these same commands."""
from .artifact_names import artifact_path, begin_artifacts
import json
from pathlib import Path

from .docking_repository import DEFAULT_DATABASE, STATES, DockingRepository
from .docking_services import (backup_repository, candidates, export_repository,
                               plan_docking, repository_info)


def add_commands(commands):
    for name, help_text in (
        ('init', 'Criar ou migrar o esquema, sem apagar registros.'),
        ('import', 'Importar resultados incrementalmente.'),
        ('plan', 'Planejar docking sem modificar o banco.'),
        ('info', 'Consultar banco, réplicas, importações e pendências.'),
        ('submit', 'Registrar planejamento ou submissão efetivamente realizada.'),
        ('status', 'Atualizar explicitamente o estado de uma submissão.'),
        ('select-reference', 'Escolher uma avaliação de referência para réplicas.'),
        ('backup', 'Backup consistente pela API SQLite.'),
        ('export', 'Exportar todas as tabelas com manifesto de hashes.')):
        command = commands.add_parser('docking-' + name, help=help_text)
        command.add_argument('--database', type=Path, default=DEFAULT_DATABASE)
        if name == 'init':
            command.add_argument('--backup-dir', type=Path, help='Obrigatório para migrar banco existente; backup antes da transação.')
        if name in ('import', 'submit'):
            command.add_argument('--min-residues', type=int, choices=(1, 2), default=2)
        if name in ('import', 'plan', 'submit'):
            command.add_argument('--protocol', required=True, type=Path)
        if name == 'import':
            command.add_argument('--files', required=True, nargs='+', type=Path,
                help='Arquivos ou diretórios; diretórios incluem subpastas e somente formatos de docking suportados.')
            command.add_argument('--mapping', type=Path)
            command.add_argument('--expected-poses', type=int, choices=range(1, 101), metavar='1..100')
        if name in ('plan', 'submit'):
            command.add_argument('--experiment', type=Path, required=name == 'plan')
        if name == 'plan':
            command.add_argument('--output', type=Path, default=Path('results/docking_plans'))
        if name == 'info':
            command.add_argument('--sequence')
            command.add_argument('--protocol-id', type=int)
            command.add_argument('--target')
            command.add_argument('--status', choices=STATES)
            command.add_argument('--output', type=Path, help='Raiz para nova exportação JSON da consulta.')
        if name == 'submit':
            command.add_argument('--sequences', nargs='+', help='Sequências exatas; ou use --experiment para o Top 10.')
            command.add_argument('--status', choices=STATES, default='SUBMITTED')
            command.add_argument('--external-job-id')
            command.add_argument('--reason', required=True)
        if name == 'status':
            command.add_argument('--submission-id', type=int, required=True)
            command.add_argument('--status', required=True, choices=STATES)
            command.add_argument('--external-job-id')
            command.add_argument('--reason', required=True)
        if name == 'select-reference':
            command.add_argument('--evaluation-id', type=int, required=True)
            command.add_argument('--reason', required=True)
        if name in ('backup', 'export'):
            command.add_argument('--output', type=Path, required=True, help='Raiz; recebe uma pasta nova e exclusiva.')


def execute(args):
    command = args.module.removeprefix('docking-')
    if command == 'plan':
        result = plan_docking(args.experiment, args.database, args.protocol, args.output)
        print(f"Planejamento: {result['output_dir']}")
        print(f"FASTA de novas submissões: {result['output_dir'] / 'docking_pending.fasta'}")
        print(f"Peptídeos pendentes distintos: {result['pending_count']}.")
        count = len(result['pending_by_model'])
        print(f"Arquivos TXT gerados: {count} modelo{'s' if count != 1 else ''} com candidatos pendentes.")
        if not result['pending_by_model']:
            print('Nenhum modelo possui peptídeos pendentes de docking. Não foi necessário gerar arquivos TXT.')
            return
        print(f"TXT por modelo: {result['output_dir'] / 'docking_pending_by_model'}")
        if len(result['pending_by_model']) <= 10:
            print('Candidatos pendentes por modelo:')
            for item in result['pending_by_model']:
                label = json.dumps(item['model_id'], ensure_ascii=False)[1:-1]
                print(f"{label}: {item['n_sequences']}")
        else:
            print(f"Contagens por modelo: {result['report']}")
        return
    if command == 'import':
        from .docking_inputs import expand_docking_inputs
        files = expand_docking_inputs(args.files)
    readonly = command in ('info', 'backup', 'export')
    with DockingRepository(args.database, readonly=readonly, migration_backup=getattr(args, 'backup_dir', None)) as repo:
        if command == 'init':
            result = repo.integrity()
        elif command == 'import':
            result = []
            for path in files:
                item = repo.import_file(path, args.protocol, mapping_path=args.mapping, expected_poses=args.expected_poses, min_residues=args.min_residues)
                result.append({'file': str(path), **item})
                print(json.dumps(result[-1], ensure_ascii=False))
            return
        elif command == 'info':
            result = repository_info(repo, peptide=args.sequence, protocol_id=args.protocol_id, target=args.target, state=args.status)
            if args.output:
                from .artifacts import new_experiment, write_json
                output = new_experiment(args.output, 'docking_query')
                begin_artifacts(output, dataset='COMPARTILHADA', stage='consulta', run_id=output.name)
                write_json(artifact_path(output, 'query.json', write=True, verify=False), result)
                from .artifact_names import publish_artifacts
                publish_artifacts(output, dataset='multibase', stage='docking_consulta',
                    run_id=output.name, configuration={'query': result, 'database': str(args.database)})
                print(f'Consulta exportada: {output}')
        elif command == 'submit':
            origins = candidates(args.experiment) if args.experiment else []
            peptides = args.sequences or list(dict.fromkeys(o['peptide'] for o in origins))
            chosen = set(peptides or [])
            ids = repo.register_submissions(peptides, args.protocol, status=args.status,
                external_job_id=args.external_job_id, reason=args.reason,
                origins=[o for o in origins if o['peptide'] in chosen], min_residues=args.min_residues)
            result = {'submission_ids': ids}
        elif command == 'status':
            repo.update_submission(args.submission_id, args.status, args.reason, external_job_id=args.external_job_id)
            result = {'submission_id': args.submission_id, 'status': args.status}
        elif command == 'select-reference':
            repo.select_reference(args.evaluation_id, args.reason)
            result = {'selected_evaluation_id': args.evaluation_id}
        elif command == 'backup':
            result = {'backup': str(backup_repository(repo, args.output))}
        else:
            result = {'export': str(export_repository(repo, args.output))}
        print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
