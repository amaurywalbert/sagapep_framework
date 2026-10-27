"""Docking user workflows; writes always delegate to the existing CLI/repository services."""
import json
import sqlite3
from pathlib import Path

from .docking_repository import DockingRepository, STATES, sequence
from .external_import import read_csv
from .interactive_context import (Back, Field, ask, choose_experiment, choose_protocol,
    choose_record, confirm, database_choice, form, help_context, once, path_choice, run_cli, show_table)

STATE_HELP = ('PLANNED=reservado; SUBMITTED=envio manual realizado; COMPLETED=resultado válido do mesmo job; '
              'FAILED=falhou; REVIEW_REQUIRED=precisa de revisão. Exportar FASTA não registra envio.')


def overview(database):
    if not Path(database).is_file():
        print(f'Banco inexistente: {database}. Consultar não cria arquivo; use menu 7 → 8 para inicializar.')
        return None
    with DockingRepository(database, readonly=True) as repo, repo.transaction(write=False):
        counts = repo.counts()
        states = {row['status']: row['n'] for row in repo.rows('SELECT status,count(*) n FROM submissions GROUP BY status')}
        pairs = repo.rows('''SELECT DISTINCT p.sequence,e.protocol_id FROM docking_evaluations e JOIN peptides p USING(peptide_id)''')
        protocols = {p['protocol_id']: p for p in repo.rows('SELECT * FROM docking_protocols')}
        review = sum(repo.reference(pair['sequence'], protocols[pair['protocol_id']])[1] == 'REVIEW_REQUIRED' for pair in pairs)
        print(f"Banco: {database}\nPeptídeos distintos: {counts['peptides']}; avaliações: {counts['docking_evaluations']}; poses: {counts['docking_poses']}; protocolos: {counts['docking_protocols']}.")
        print(f"Submissões pendentes: {sum(states.get(s, 0) for s in ('PLANNED','SUBMITTED','REVIEW_REQUIRED'))}; concluídas: {states.get('COMPLETED', 0)}; pares sequência/protocolo que exigem revisão: {review}.")
        return {'counts': counts, 'states': states, 'review_required': review}


def choose_state(*, registering=False):
    allowed = ('PLANNED', 'SUBMITTED') if registering else STATES
    print(STATE_HELP)
    while True:
        state = ask('Estado (' + '/'.join(allowed) + ')').upper()
        if state == '0':
            raise Back
        if state in allowed:
            return state
        print('Escolha um dos estados exibidos; nenhum estado será presumido.')


def required_reason():
    while True:
        reason = ask('Justificativa para auditoria')
        if reason:
            return reason
        print('A justificativa é obrigatória.')


def query_bank(database):
    if overview(database) is None:
        return
    print('1 — Apenas resumo; 2 — Filtrar resultados; 3 — Detalhes e histórico; 4 — Exportar consulta; 0 — Voltar')
    choice = ask('Consulta', default='1')
    if choice in ('0', '1'):
        return
    if choice not in ('2', '3', '4'):
        print('Escolha inválida.')
        return
    filters = []
    for key, label in [('sequence', 'Sequência exata'), ('target', 'Proteína-alvo'), ('protocol-id', 'ID do protocolo'), ('status', 'Estado de submissão')]:
        if key == 'protocol-id':
            from .interactive_context import registered_protocols
            show_table(registered_protocols(database), [('protocol_id', 'ID'), ('target_name', 'Alvo'), ('verification_status', 'Verificação')])
        while True:
            value = ask(label + ' (vazio=todos)')
            if not value:
                break
            try:
                if key == 'sequence':
                    sequence(value)
                elif key == 'protocol-id' and (not value.isdigit() or int(value) not in {r['protocol_id'] for r in registered_protocols(database)}):
                    raise ValueError('Escolha um ID de protocolo exibido.')
                elif key == 'status' and value.upper() not in STATES:
                    raise ValueError('Estados: ' + ', '.join(STATES))
                if key == 'status':
                    value = value.upper()
                break
            except ValueError as error:
                print(error)
        if value:
            filters += ['--' + key, value]
    if choice == '3':
        from .docking_services import repository_info
        # Explicit detailed mode includes provenance/history, but never raw JSON by default.
        with DockingRepository(database, readonly=True) as repo:
            info = repository_info(repo)
        show_table(info['imports'], [('import_id', 'Importação'), ('source_filename', 'Arquivo'), ('import_status', 'Estado'), ('imported_at', 'Data')])
        show_table(info['replicas'], [('sequence', 'Sequência'), ('protocol_id', 'Protocolo'), ('n_evaluations', 'Réplicas'), ('selected_evaluation_id', 'Referência selecionada')])
        show_table(info['candidate_origins'], [('sequence', 'Sequência'), ('experiment_id', 'Experimento'), ('model_id', 'Modelo'), ('rank', 'Top 10'), ('predicted_score', 'Previsão')])
    if choice == '4':
        output = path_choice('Raiz para exportar consulta', kind='output', default='results/docking_queries')
        if not confirm(f'Exportar consulta em nova pasta de {output}'):
            return
        filters += ['--output', output]
    run_cli(['docking-info', '--database', database, *filters])


def collect_sequences():
    while True:
        values = ask('Sequências canônicas separadas por espaço').split()
        try:
            if not values:
                raise ValueError('Informe ao menos uma sequência.')
            return list(dict.fromkeys(sequence(s) for s in values))
        except ValueError as error:
            print(error)


def import_results(database):
    from .interactive import _external_files, _external_number
    def advanced():
        if not confirm('Configurar mapeamento ou quantidade esperada de poses'):
            return {}
        return {'mapping': path_choice('Mapeamento de sequências CSV', optional=True),
                'expected-poses': _external_number('Poses esperadas (vazio=não especificado)', integer=True, maximum=100)}
    def build(v):
        argv = ['docking-import', '--database', v['database'], '--files', *v['files'], '--protocol', v['protocol']]
        for key, value in v['advanced'].items():
            if value is not None:
                argv += ['--' + key, value]
        return argv
    form('Importar resultados — arquivos idênticos são registrados sem duplicar avaliações/poses',
         [Field('database', 'Banco de destino', once(database, database_choice)),
          Field('files', 'Arquivos selecionados', lambda: _external_files(allow_directories=True)),
          Field('protocol', 'Protocolo', lambda: choose_protocol(database)), Field('advanced', 'Parâmetros avançados', advanced)], build,
         preview=lambda v: print(f"Quantidade de arquivos: {len(v['files'])}"),
         change='Modifica o banco com transações por arquivo; arquivos já confirmados permanecem em caso de falha posterior.')
    if Path(database).is_file():
        overview(database)


def plan_submissions(database):
    form('Planejar novas submissões', [Field('experiment', 'Experimento', choose_experiment),
        Field('protocol', 'Protocolo pretendido', lambda: choose_protocol(database)),
        Field('output', 'Raiz de saída', lambda: path_choice('Raiz de saída', kind='output', default='results/docking_plans'))],
        lambda v: ['docking-plan', '--database', database, '--experiment', v['experiment'], '--protocol', v['protocol'], '--output', v['output']],
        change='Somente leitura do banco; exporta diagnóstico, FASTA geral e TXT por modelo em pasta nova. Não registra envios.')


def register_submissions(database):
    print('1 — Candidatos de um experimento; 2 — Sequências individuais; 0 — Voltar')
    mode = ask('Origem dos peptídeos')
    if mode == '0':
        return
    if mode not in ('1', '2'):
        print('Escolha 1 ou 2.')
        return
    def selection():
        if mode == '2':
            return {'sequences': collect_sequences()}
        from .docking_services import candidates
        exp = choose_experiment()
        origins = candidates(exp)
        show_table(origins, [('peptide', 'Sequência'), ('model_id', 'Modelo'), ('rank', 'Rank'), ('predicted_score', 'Previsão')])
        if confirm('Selecionar apenas algumas das sequências exibidas'):
            values = collect_sequences()
            valid = {o['peptide'] for o in origins}
            while set(values) - valid:
                print('Informe somente sequências do Top 10 exibido.')
                values = collect_sequences()
        else:
            values = list(dict.fromkeys(o['peptide'] for o in origins))
        return {'experiment': exp, 'sequences': values}
    def build(v):
        argv = ['docking-submit', '--database', database, '--protocol', v['protocol'], '--sequences', *v['selection']['sequences'],
                '--status', v['state'], '--reason', v['reason']]
        if v['selection'].get('experiment'):
            argv += ['--experiment', v['selection']['experiment']]
        if v['job']:
            argv += ['--external-job-id', v['job']]
        return argv
    form('Registrar planejamento ou envio manual', [Field('selection', 'Candidatos', selection),
        Field('protocol', 'Protocolo', lambda: choose_protocol(database)),
        Field('state', 'Estado declarado', lambda: choose_state(registering=True)),
        Field('job', 'Job externo', lambda: ask('Job externo (vazio=não informado)')),
        Field('reason', 'Justificativa', required_reason)], build,
        change='Modifica registros persistidos. SUBMITTED declara envio manual já realizado; não executa docking.')


def update_submissions(database):
    if overview(database) is None:
        return
    with DockingRepository(database, readonly=True) as repo:
        rows = repo.rows('''SELECT s.*,p.sequence,d.target_name,j.external_job_id FROM submissions s
            JOIN peptides p USING(peptide_id) JOIN docking_protocols d USING(protocol_id)
            LEFT JOIN docking_jobs j ON j.job_id=s.job_id ORDER BY submission_id''')
    selected = choose_record(rows, 'submission_id', [('submission_id', 'ID'), ('sequence', 'Sequência'),
        ('protocol_id', 'Protocolo'), ('target_name', 'Alvo'), ('external_job_id', 'Job'), ('status', 'Estado'), ('updated_at', 'Data')], 'Submissão')
    print(STATE_HELP)
    print(f"A partir de {selected['status']}: PLANNED, SUBMITTED, FAILED ou REVIEW_REQUIRED. COMPLETED exige resultado válido do mesmo job. O job já associado não pode ser trocado.")
    show_table([selected], [('submission_id', 'ID atual'), ('sequence', 'Sequência'), ('status', 'Estado atual'), ('external_job_id', 'Job atual')])
    def build(v):
        argv = ['docking-status', '--database', database, '--submission-id', selected['submission_id'], '--status', v['state'], '--reason', v['reason']]
        if v['job']:
            argv += ['--external-job-id', v['job']]
        return argv
    form('Atualização da submissão selecionada', [Field('state', 'Novo estado', choose_state),
        Field('job', 'Job externo', lambda: ask('Job externo (vazio=manter o atual)')),
        Field('reason', 'Justificativa', required_reason)], build,
        change='Modifica o estado e acrescenta histórico. As validações do repositório permanecem obrigatórias.')


def select_reference(database):
    if overview(database) is None:
        return
    with DockingRepository(database, readonly=True) as repo:
        pairs = repo.rows('''SELECT DISTINCT p.sequence,e.protocol_id,d.target_name FROM docking_evaluations e
            JOIN peptides p USING(peptide_id) JOIN docking_protocols d USING(protocol_id) ORDER BY p.sequence,e.protocol_id''')
        pair = choose_record(pairs, 'protocol_id', [('sequence', 'Sequência'), ('protocol_id', 'Protocolo'), ('target_name', 'Alvo')], 'Par sequência/protocolo')
        rows = repo.rows('''SELECT e.*,p.sequence,j.external_job_id,r.evaluation_id AS selected_evaluation_id
            FROM docking_evaluations e JOIN peptides p USING(peptide_id) JOIN docking_jobs j ON j.job_id=e.job_id
            LEFT JOIN reference_selections r ON r.peptide_id=e.peptide_id AND r.protocol_id=e.protocol_id
            WHERE p.sequence=? AND e.protocol_id=? ORDER BY e.evaluation_id''', (pair['sequence'], pair['protocol_id']))
    print('Nenhuma avaliação será escolhida pelo melhor score. Referência automática única e escolha explícita são distintas.')
    selected = choose_record(rows, 'evaluation_id', [('evaluation_id', 'Evaluation ID'), ('sequence', 'Sequência'), ('protocol_id', 'Protocolo'),
        ('external_job_id', 'Job'), ('reference_score', 'Score rank 1'), ('n_poses', 'Poses'), ('created_at', 'Data'), ('selected_evaluation_id', 'Escolha explícita atual')], 'Avaliação de referência')
    form('Selecionar avaliação de referência', [Field('evaluation', 'Avaliação escolhida', lambda: selected),
        Field('reason', 'Justificativa científica', required_reason)],
        lambda v: ['docking-select-reference', '--database', database, '--evaluation-id', v['evaluation']['evaluation_id'], '--reason', v['reason']],
        change='Modifica a referência e preserva o histórico. Não altera avaliações anteriores nem snapshots já produzidos.')


def backup_export(database):
    print('1 — Backup SQLite consistente: cópia restaurável de todo o banco pela API de backup.')
    print('2 — Exportar tabelas CSV: dados para análise e auditoria; não substitui o backup restaurável.\n0 — Voltar')
    mode = ask('Operação')
    if mode == '0':
        return
    if mode not in ('1', '2'):
        print('Escolha 1 ou 2.')
        return
    command = 'docking-backup' if mode == '1' else 'docking-export'
    form('Backup ou exportação', [Field('output', 'Destino proposto', lambda: path_choice('Raiz de saída', kind='output', default='results/docking_backups'))],
         lambda v: [command, '--database', database, '--output', v['output']],
         change='Não modifica o banco original. Cria uma pasta exclusiva, sem sobrescrever saídas anteriores.')


def initialize(database):
    if Path(database).is_file():
        try:
            with DockingRepository(database, readonly=True) as repo:
                print('Verificação somente leitura:', repo.integrity())
            overview(database)
            print('Banco válido; nenhuma escrita foi executada.')
            return
        except (ValueError, sqlite3.Error) as error:
            print(f'Banco requer atenção: {error}. Faça backup antes de uma migração. Bancos incompatíveis não serão convertidos automaticamente.')
    else:
        print(f'Banco ainda não existe: {database}')
    if confirm('Executar docking-init para criar/migrar o esquema neste caminho'):
        argv = ['docking-init', '--database', database]
        if Path(database).is_file():
            backup = path_choice('Raiz do backup obrigatório antes da migração', kind='output', default='results/docking_backups')
            argv += ['--backup-dir', backup]
        run_cli(argv)


BANK_HELP = {
    '1': 'Consulta somente leitura. Resumo real do banco, filtros, detalhes e exportação opcional de consulta.',
    '2': 'Importa arquivos HPEPDOCK/CSV usando protocolo declarado. Modifica o banco após confirmação; importação idempotente e transacional por arquivo.',
    '3': 'Lê Top 10 do experimento e protocolo; gera CSV/FASTA em pasta nova. Não modifica o banco nem registra envios.',
    '4': 'Registra PLANNED ou envio manual SUBMITTED. Exige sequências, protocolo, justificativa e confirmação. Não executa docking.',
    '5': 'Lista submissões antes de escolher ID; atualiza estado com justificativa. COMPLETED depende de resultado válido.',
    '6': 'Lista sequência, protocolo e todas as avaliações antes da escolha explícita. Modifica a referência com histórico; nunca escolhe o melhor score.',
    '7': 'Backup consistente gera SQLite restaurável; exportação gera CSV para análise. Ambos criam nova pasta sem modificar o banco.',
    '8': 'Verifica integridade somente leitura. Criar ou migrar com docking-init exige confirmação; abrir consultas não cria banco.'}


def bank_menu():
    actions = {'1': query_bank, '2': import_results, '3': plan_submissions, '4': register_submissions,
               '5': update_submissions, '6': select_reference, '7': backup_export, '8': initialize}
    while True:
        print('\n7 — Banco de peptídeos e docking\n1 — Consultar banco e estatísticas\n2 — Importar resultados HPEPDOCK/CSV\n3 — Planejar novas submissões\n4 — Registrar peptídeos planejados ou enviados\n5 — Consultar e atualizar submissões\n6 — Selecionar avaliação de referência\n7 — Backup e exportação\n8 — Inicializar ou verificar banco\n0 — Voltar\n? — Ajuda')
        try:
            with help_context('Gerencie dados de docking. Validação científica está exclusivamente no menu 6. ' + STATE_HELP):
                choice = ask('Operação', default='0')
            if choice == '0':
                return
            if choice not in actions:
                print('Escolha uma operação de 1 a 8 ou 0 para voltar.')
                continue
            with help_context(BANK_HELP[choice]):
                database = database_choice()
                actions[choice](database)
        except Back:
            print('Operação cancelada; voltando ao banco de docking.')
        except (OSError, ValueError, KeyError, TypeError, sqlite3.Error) as error:
            print(f'Operação não concluída: {error}. Confira os dados; nenhuma escolha será presumida.')
