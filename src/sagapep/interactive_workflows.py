"""Interactive orchestration over the existing CLI. Scientific services remain unchanged."""
from dataclasses import asdict
import json
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory

from .config import FrameworkConfig
from .artifact_names import artifact_path
from .interactive_context import (Back, ExitMenu, Field, ask, choose_experiment, choose_protocol,
    confirm, database_choice, experiment_summary, form, help_context, input_path, once, path_choice, run_cli, show_table)

MAIN_LABELS = ('Executar pipeline completo', 'Preparar dados e descritores', 'Treinar modelos surrogate',
    'Executar AG com modelos treinados', 'Experimento padrão', 'Validar surrogates (HPEPDOCK, CSV ou SQLite)',
    'Gerenciar banco de peptídeos e docking', 'Construir e gerenciar datasets')
MAIN_HELP = {
    '1': 'Pipeline personalizado: CSV, modelos, descritores e AG. Gera artefatos; treina e otimiza somente após confirmação.',
    '2': 'Prepara CSV e descritores auditados. Requer dados e colunas; grava cache e auditoria após confirmação.',
    '3': 'Treina surrogates com os descritores escolhidos; não executa AG. Requer CSV/colunas e gera catálogo após confirmação.',
    '4': 'Executa AG com modelos congelados. Mostra catálogo e seleção 2+2, IDs ou todos do treinamento compatível. Não retreina.',
    '5': 'Pipeline com parâmetros padrão da biblioteca para o CSV informado. Pode ser demorado; exige confirmação.',
    '6': 'Valida previsões salvas usando arquivos ou SQLite. Não treina nem executa docking; comparabilidade exige evidência documentada.',
    '7': 'Consulta e gerencia docking persistente. Mostra registros antes de IDs; alterações exigem confirmação. Validação está somente no menu 6.',
    '8': 'Gera Random/LHS sem scores, acompanha resultados externos e finaliza datasets completos com auditoria.'}


def external_options(*, database=False):
    from .interactive import _external_number
    options = {}
    if not confirm('Configurar parâmetros avançados (padrão: catálogo irmão, poses não especificadas, K=10, limiar ausente, saída results/external_validations)'):
        return options
    if not database:
        options['mapping'] = path_choice('Mapeamento externo de sequências (CSV)', optional=True)
    options.update({'catalog': path_choice('Catálogo de modelos', kind='catalog', optional=True),
        'expected-poses': _external_number('Quantidade esperada de poses (vazio=não especificada)', integer=True, maximum=100),
        'k': _external_number('K para Precision@K (vazio=10)', integer=True),
        'relevance-threshold': _external_number('Limiar de relevância (vazio=não especificado)'),
        'output': path_choice('Diretório de saída', kind='output', optional=True)})
    return options


def option_args(options):
    return [item for key, value in options.items() if value is not None and value is not False
            for item in (('--' + key,) if value is True else ('--' + key, value))]


def preparation_representations():
    from .config import ALL_DESCRIPTORS
    from .interactive import _select_descriptor_sets
    print('Representação da preparação:\n1 — Todos os descritores tradicionais (padrão)\n'
          '2 — Selecionar representações existentes\n3 — ESM-2 8M (com ou sem scores)\n0 — Voltar')
    while True:
        value = ask('Representações', default='1')
        if value == '0':
            raise Back
        if value == '1':
            return tuple((d,) for d in ALL_DESCRIPTORS)
        if value == '2':
            return _select_descriptor_sets()
        if value == '3':
            return (('esm2_vinicius',),)
        print('Escolha 1, 2, 3 ou 0.')


def training_profile_choice():
    print('Protocolo de treinamento:\n1 — Histórico (padrão)\n2 — vinicius_random_search (90/10, CV 10×10, 300 s por busca)\n0 — Voltar')
    while True:
        value = ask('Protocolo', default='1')
        if value == '0':
            raise Back
        if value in ('1', '2'):
            return 'historical' if value == '1' else 'vinicius_random_search'
        print('Escolha 1, 2 ou 0.')


def preparation_esm_options(representations):
    from .representations import is_esm2
    if not any(is_esm2(s) for s in representations):
        return {}
    from .esm2 import ESM2Options
    from .interactive import _ask_int
    defaults = ESM2Options()
    print(f'ESM-2: checkpoint facebook/esm2_t6_8M_UR50D; CPU; lote {defaults.batch_size}; '
          f'cache compartilhado {defaults.cache_dir}; pesos {defaults.model_cache_dir}; '
          '50 tokens sem truncar; última camada; pooling pela máscara incluindo especiais com máscara 1.')
    if not confirm('Personalizar dispositivo, lote e caches (Enter mantém os padrões)'):
        return {}
    while True:
        options = {'device': ask('Dispositivo cpu/auto/cuda/cuda:N', default='cpu'),
            'batch_size': _ask_int('Tamanho do lote', default=32, minimum=1),
            'cache_dir': str(input_path(ask('Cache compartilhado de embeddings', default=defaults.cache_dir))),
            'model_cache_dir': str(input_path(ask('Cache dos pesos/tokenizer', default=defaults.model_cache_dir))),
            'local_files_only': confirm('Usar somente pesos locais')}
        try:
            ESM2Options(**options)
            return {'esm-' + k.replace('_', '-'): v for k, v in options.items()}
        except ValueError as error:
            print(f'Configuração ESM-2 inválida: {error}')


def analysis_choice():
    print('Modo de análise:\n1 — Exploratória completa (padrão)\n2 — Validação científica confirmada')
    print('Exploratória calcula métricas e gráficos disponíveis; confirmada exige comparabilidade documentada. Nenhum modo executa docking ou treinamento.')
    while True:
        value = ask('Escolha (0=voltar)', default='1')
        if value == '0':
            raise Back
        if value in ('1', '2'):
            return 'exploratory' if value == '1' else 'strict'
        print('Escolha 1 ou 2.')


def validation_preview(v):
    print('Previsões congeladas; nenhum treinamento ou docking será executado.')
    print('Defaults: catálogo irmão do experimento; Poses esperadas: não especificadas; K: 10; limiar não especificado; Diretório de saída: results/external_validations.')
    choice = v.get('protocol')
    if v.get('analysis_mode', 'exploratory') == 'exploratory':
        print('EXPLORATORY — diferenças numéricas e rankings serão calculados; não comprovam equivalência de escala ou validade preditiva. As métricas oficiais continuam exigindo comparabilidade documentada.')
        return
    if not choice or choice.document.get('comparable_to_training') is not True:
        print('O docking será importado e auditado, mas métricas dependentes da comprovação de comparabilidade com o treinamento permanecerão indefinidas.')


def advanced_validation():
    from .interactive import _external_files
    fields = [Field('experiment', 'Experimento', choose_experiment), Field('files', 'Arquivos de docking', _external_files),
        Field('protocol', 'Protocolo de comparabilidade (opcional)', lambda: choose_protocol(optional=True)),
        Field('analysis_mode', 'Modo de análise', analysis_choice),
        Field('options', 'Parâmetros avançados', external_options)]
    def build(v):
        argv = ['validate-external', '--experiment', v['experiment'], '--files', *v['files']]
        if v['protocol']:
            argv += ['--protocol', v['protocol']]
        return argv + ['--analysis-mode', v['analysis_mode']] + option_args(v['options'])
    form('Validação por arquivos — resumo', fields, build, preview=validation_preview)


def database_validation():
    database = database_choice()
    from .interactive_docking import overview
    overview(database)
    def preview(v):
        validation_preview(v)
        try:
            from .docking_repository import DockingRepository
            from .external_import import read_csv
            frame = read_csv(artifact_path(v['experiment'], 'ga_evaluations.csv'))
            sequences = sorted(set(frame.peptide))
            with DockingRepository(database, readonly=True) as repo, repo.transaction(write=False):
                protocol = repo.protocol(v['protocol'].document)
                statuses = [repo.reference(s, protocol)[1] for s in sequences]
                available = {s for s, state in zip(sequences, statuses) if state == 'AVAILABLE'}
                pairs = frame.loc[frame.peptide.isin(available)].drop_duplicates(['model_id', 'peptide'])
                scopes = {}
                for sequence in available:
                    evaluation, _ = repo.reference(sequence, protocol)
                    pose = repo.rows('SELECT data_json FROM docking_poses WHERE evaluation_id=? AND rank=1',
                                     (evaluation['evaluation_id'],))
                    scopes[sequence] = json.loads(pose[0]['data_json']).get('model_id', '') if pose else None
                from pandas import to_numeric
                import numpy as np
                scope = pairs.peptide.map(scopes)
                pairs = pairs.loc[(scope.eq('') | scope.eq(pairs.model_id)) &
                                  np.isfinite(to_numeric(pairs.predicted_score, errors='coerce'))]
            print(f"Cobertura prévia: {statuses.count('AVAILABLE')}/{len(sequences)} sequências com referência recuperável; {statuses.count('REVIEW_REQUIRED')} exigem revisão.")
            print(f'Modelos associados: {pairs.model_id.nunique()}; pares modelo/sequência recuperáveis: {len(pairs)} (prévia; a execução audita integridade e escopo).')
            if 'REVIEW_REQUIRED' in statuses:
                print('Réplicas ambíguas precisam de escolha no menu 7 → 6. Nenhum melhor score é selecionado automaticamente.')
        except (OSError, ValueError, AttributeError, KeyError, sqlite3.Error) as error:
            print(f'Cobertura prévia indisponível: {error}. A CLI verificará o contrato completo.')
    form('Validação pelo SQLite — resumo', [Field('experiment', 'Experimento', choose_experiment),
        Field('protocol', 'Protocolo', lambda: choose_protocol(database, prefer_single=True)),
        Field('analysis_mode', 'Modo de análise', analysis_choice),
        Field('options', 'Parâmetros avançados', lambda: external_options(database=True))],
        lambda v: ['validate-external', '--experiment', v['experiment'], '--database', database,
                   '--protocol', v['protocol'], '--analysis-mode', v['analysis_mode'], *option_args(v['options'])], preview=preview)


def quick_validation():
    from .external_import import import_poses
    from .external_discovery import find_experiments
    while True:
        path = path_choice('Arquivo de retorno HPEPDOCK (.tar.gz ou .out)')
        try:
            print('Buscando experimento por sequências exatas em results...')
            poses, _ = import_poses([path])
            matches = find_experiments(poses, Path('results'))
            if not matches:
                raise ValueError('Nenhum experimento completo corresponde ao retorno. Use o modo avançado para informar experimento ou mapeamento.')
            print('Experimentos compatíveis; nenhum será escolhido pela data:')
            show_table([{'number': i, **experiment_summary(p)} for i, p in enumerate(matches, 1)],
                       [('number', 'Nº'), ('experiment_id', 'Experimento'), ('models', 'Modelos'), ('created_at', 'Data'), ('path', 'Pasta')])
            if len(matches) == 1:
                selected = matches[0]
            else:
                while True:
                    value = ask('Número do experimento; 0=voltar')
                    if value == '0':
                        return
                    if value.isdigit() and 1 <= int(value) <= len(matches):
                        selected = matches[int(value) - 1]
                        break
                    print('Informe um dos números exibidos.')
            form('Validação rápida descritiva', [Field('experiment', 'Experimento associado', once(selected, choose_experiment)),
                Field('file', 'Arquivo de docking', once(path, lambda: path_choice('Arquivo de docking'))),
                Field('analysis_mode', 'Modo de análise', analysis_choice)],
                lambda v: ['validate-external', '--experiment', v['experiment'], '--files', v['file'],
                           '--analysis-mode', v['analysis_mode']], preview=validation_preview)
            return
        except (ValueError, OSError) as error:
            print(f'Validação externa não concluída: {error}')
        if not confirm('Escolher outro arquivo'):
            return


def external_menu():
    from .interactive import _interactive_database_validation
    actions = {'1': quick_validation, '2': advanced_validation, '3': _interactive_database_validation}
    first = True
    while True:
        print('\n6 — Validação externa dos surrogates\n1 — Validar com arquivo HPEPDOCK (modo rápido)\n2 — Validar com arquivos HPEPDOCK/CSV (modo avançado)\n3 — Validar usando o banco SQLite\n0 — Voltar\n? — Ajuda')
        try:
            with help_context('Arquivos ou SQLite fornecem scores para previsões congeladas. Requer experimento e, para métricas comparativas, protocolo documentado. Gera nova pasta; não modifica o banco.'):
                mode = ask('Modo de validação', default='1' if first else '0')
                first = False
                if mode == '0':
                    return
                if mode not in actions:
                    print('Escolha 1, 2, 3 ou 0.')
                    continue
                actions[mode]()
        except Back:
            print('Validação cancelada; voltando aos modos de validação.')
        except (OSError, ValueError, KeyError, TypeError, sqlite3.Error) as error:
            print(f'Validação externa não concluída: {error}')


def catalog_arguments(catalog, data_options):
    from .data import prepare_data
    from .config import DataConfig
    from .registry import ModelCatalog
    # A temporary preparation uses exactly the same data contract as the CLI.
    with TemporaryDirectory() as tmp:
        dataset = prepare_data(DataConfig(**data_options), Path(tmp), ())
        service = ModelCatalog(catalog)
        report = service.diagnose(dataset.fingerprint, dataset=dataset)
        print(f"Dataset selecionado: {dataset.config.dataset_id}; fingerprint: {dataset.fingerprint}")
        print(f"Python ativo: {report['python']}; scikit-learn: {report['versions']['scikit-learn']}")
        print(f"Modelos cadastrados: {report['registered']}; associados ao dataset: {report['associated']}; compatíveis pelos metadados: {report['compatible']}.")
        print(f"Exclusões por critério (contagens podem se sobrepor): {report['exclusions']}")
        eligible = [r['metadata'] for r in report['models'] if r['compatible']]
        show_table(eligible, [('model_id', 'ID compatível'), ('algorithm', 'Algoritmo'), ('representation', 'Atributos'), ('training_id', 'Treinamento'), ('rmse_mean', 'RMSE CV')])
        rejected = [dict(r['metadata'], reasons=', '.join(x['criterion'] for x in r['reasons'])) for r in report['models']
                    if not r['compatible'] and r['metadata'].get('dataset_id') == dataset.config.dataset_id]
        if rejected:
            show_table(rejected, [('model_id', 'ID incompatível'), ('reasons', 'Motivos')])
        if report['exclusions'].get('sklearn_version'):
            print(service.compatibility_message(report))
        for row in report['trainings']:
            protocol = row['validation_protocol']
            row['evaluation'] = f"CV {protocol.get('n_splits', '?')}x{protocol.get('n_repeats', '?')}; teste={protocol.get('test_fraction', '?')}; seed={protocol.get('seed', '?')}"
        show_table(report['trainings'], [('training_id', 'Treinamento compatível'), ('created_at', 'Data'),
            ('count', 'Modelos'), ('algorithms', 'Algoritmos'), ('representations', 'Representações'), ('evaluation', 'Avaliação')])
        return _catalog_selection(service, dataset, report)


def _catalog_selection(service, dataset, report):
    print('1 - Seleção automática (2 melhores simples + 2 melhores híbridos)\n2 - Selecionar modelos por ID\n3 - Todos os modelos do treinamento compatível\n0 - Voltar')
    print('Compatibilidade é decidida pelo catálogo existente: dataset, extrator, versões e treinamento. Seleção automática não mistura treinamentos.')
    while True:
        choice = ask('Seleção', default='1')
        if choice == '0':
            return None
        if choice not in ('1', '2', '3'):
            print('Escolha 1, 2 ou 3.')
            continue
        ids = []
        training_id = None
        if choice == '2':
            while not ids:
                ids = list(dict.fromkeys(p.strip() for p in ask('IDs dos modelos separados por vírgula (catálogo acima)').split(',') if p.strip()))
                if not ids:
                    print('Informe pelo menos um ID de modelo.')
        if choice == '3' and len(report['trainings']) > 1:
            from .interactive_context import choose_record
            record = choose_record(report['trainings'], 'training_id', [('training_id', 'Treinamento'),
                ('created_at', 'Data'), ('count', 'Modelos'), ('algorithms', 'Algoritmos'), ('representations', 'Atributos'), ('evaluation', 'Avaliação')], 'Treinamento desejado')
            training_id = record['training_id']
        try:
            selected = service.select(dataset.fingerprint, model_ids=tuple(ids), default=choice == '1',
                                      dataset=dataset, **({'training_id': training_id} if training_id else {}))
            if not selected:
                raise ValueError('Não há modelos compatíveis selecionados.')
            show_table([b.metadata for b in selected], [('model_id', 'ID'), ('algorithm', 'Modelo'), ('representation', 'Representação'), ('training_id', 'Treinamento'), ('rmse_mean', 'RMSE CV')])
            print(f'Quantidade efetiva de modelos selecionados: {len(selected)}; execuções do AG por modelo: {FrameworkConfig().runs}.')
            print('Treinamentos: ' + ', '.join(dict.fromkeys(str(b.metadata.get('training_id', 'não disponível')) for b in selected)))
            print('Seleção automática/todos utiliza um único treinamento compatível.')
        except (OSError, ValueError, TypeError, KeyError) as error:
            print(f'Não foi possível selecionar modelos: {error}. Corrija a seleção ou digite voltar para alterar os dados.')
            continue
        return (['--model-ids', ','.join(ids)] if choice == '2' else
                ['--all-trained', *(['--training-id', training_id] if training_id else [])] if choice == '3' else [])


def data_operation(module):
    from .interactive import _select_models, _select_descriptor_sets, _select_ga_config, _ask_int
    defaults = FrameworkConfig()
    def data_input():
        from .dataset_builder import discover_datasets
        datasets = [dict(r) for r in discover_datasets(include_duplicates=True) if r['state'] in ('READY', 'EXTERNAL_VALID', 'EXTERNAL_WITH_DUPLICATES') or
                    (module == '2' and r['state'] in ('PENDING', 'PARTIAL'))]
        for record in datasets:
            if Path(record['path']).is_dir():
                record['path'] = str(artifact_path(Path(record['path']), 'sequences.csv', write=True, verify=False))
        show_table([{'number': i, **r} for i, r in enumerate(datasets, 1)],
                   [('number', 'Nº'), ('dataset_id', 'Dataset auditado'), ('rows', 'Observações'), ('state', 'Estado'), ('path', 'CSV')])
        value = ask('CSV de entrada (número da lista ou caminho)', default=defaults.data.path)
        selected = datasets[int(value) - 1] if value.isdigit() and 1 <= int(value) <= len(datasets) else None
        path = Path(selected['path']) if selected else input_path(value)
        default_id = selected['dataset_id'] if selected else (path.parent.name
            if path.name == 'sequences.csv' and (artifact_path(path.parent, 'manifest.json')).is_file() else path.stem)
        if selected is None and path.is_file():
            from .dataset_builder import ready_source
            managed = ready_source(path)
            if managed:
                default_id = managed['dataset_id']
        data = {'path': path, 'sequence_column': ask('Coluna de sequência', default=defaults.data.sequence_column),
            'target_column': ask('Coluna-alvo', default=defaults.data.target_column),
            'dataset_id': ask('Identificador da base', default=default_id),
            'objective': ask('Objetivo (minimize/maximize)', default=defaults.data.objective)}
        try:
            from .dataset_builder import audit_dataset
            preview = audit_dataset(path, sequence_column=data['sequence_column'], target_column=data['target_column'],
                                    include_duplicates=True)
            for warning in preview.get('warnings', []):
                print('Auditoria da base: ' + warning)
            if preview['min_length'] == 1:
                data['allow_singletons'] = True
                print(f"Monômeros detectados: {preview['monomers']} sequências. Serão preservados.")
                print('Política de representação: zero_vector. AAC será calculado normalmente; '
                      'AAL, CKSNAP e CKSAAGP terão vetores zerados somente para sequências com um resíduo. '
                      'Todas as representações e híbridos estão disponíveis.')
        except (OSError, ValueError, KeyError, TypeError):
            pass  # the existing CLI still owns errors/cleaning for explicit inputs
        return data
    values = data_input()
    fields = [Field('data', 'Dados e objetivo', lambda: values)]
    selected_representations = ()
    if module == '2':
        def collect_representations():
            nonlocal selected_representations
            selected_representations = preparation_representations()
            return selected_representations
        fields += [Field('descriptors', 'Representações', collect_representations),
                   Field('esm_options', 'Operação ESM-2', lambda: preparation_esm_options(selected_representations))]
    if module in ('1', '3'):
        fields += [Field('models', 'Surrogates', _select_models), Field('descriptors', 'Representações', _select_descriptor_sets)]
    selected_training_profile = 'historical'
    if module == '3':
        def collect_training_profile():
            nonlocal selected_training_profile
            selected_training_profile = training_profile_choice()
            return selected_training_profile
        fields += [Field('training_profile', 'Protocolo de treinamento', collect_training_profile)]
    if module == '1':
        fields += [Field('ga', 'Parâmetros do AG', _select_ga_config),
            Field('runs', 'Execuções por modelo', lambda: _ask_int('Execuções do AG por configuração', default=defaults.runs, minimum=1)),
            Field('seed', 'Seed', lambda: _ask_int('Semente aleatória', default=defaults.seed, minimum=0))]
    if module == '4':
        catalog = input_path(ask('Catálogo de modelos', default=str((Path(defaults.output) / 'models'))))
        selection = catalog_arguments(catalog, {**values, 'path': str(values['path'])})
        if selection is None:
            print('Execução do AG cancelada.')
            return
        def change_selection():
            updated = catalog_arguments(catalog, {**values, 'path': str(values['path'])})
            if updated is None:
                raise Back
            selection[:] = updated
            return selection
        def change_catalog():
            nonlocal catalog
            catalog = input_path(ask('Catálogo de modelos', default=str(catalog)))
            change_selection()
            return catalog
        fields += [Field('catalog', 'Catálogo', once(catalog, change_catalog)),
                   Field('selection', 'Seleção de modelos', once(selection, change_selection))]
    def advanced():
        if not confirm('Configurar parâmetros avançados da operação'):
            return {}
        from .interactive import _external_number
        options = {'output': path_choice('Raiz de saída', kind='output', optional=True)}
        if module != '4':
            print('JSON de configuração é a base; os campos explicitamente escolhidos neste assistente prevalecem sobre ele.')
            options['config'] = path_choice('Configuração JSON base', kind='protocol', optional=True)
        if module in ('2', '3', '4'):
            options['prepared'] = path_choice('Dataset preparado (pasta com dataset.json)', kind='catalog', optional=True)
        if module == '2':
            options['representations'] = ask('Representações CLI (vazio=manter seleção; ex.: AAC;AAL+CKSAAGP:1)') or None
            from .representations import is_esm2
            if any(is_esm2(s) for s in selected_representations):
                options['id-column'] = ask('Coluna de identificador (vazio=autodetectar sequence_id/peptide_id/id/identifier)') or None
        if module in ('1', '3'):
            for flag, label in [('cv-splits', 'Dobras CV'), ('cv-repeats', 'Repetições CV')]:
                options[flag] = _external_number(label + ' (vazio=padrão da CLI)', integer=True)
            options['test-fraction'] = _external_number('Fração reservada para teste (vazio=padrão da CLI)')
            if module == '3' and selected_training_profile == 'vinicius_random_search':
                options['search-seconds'] = _external_number('Orçamento de busca em segundos (vazio=300 no perfil de busca)')
                options['search-threads'] = _external_number('Threads numéricas (vazio=1 no perfil de busca)', integer=True)
                for seed_name in ('split', 'cv', 'sampling', 'estimator'):
                    options[seed_name + '-seed'] = _external_number(seed_name + ' seed (vazio=seed do treinamento)', integer=True, minimum=0)
            while True:
                if module == '3' and selected_training_profile == 'vinicius_random_search':
                    print('Hiperparâmetros: Tabela II; demais parâmetros seguem defaults sklearn. Sem overrides históricos.')
                    break
                raw = ask('Hiperparâmetros por algoritmo em JSON (vazio=padrões)')
                if not raw:
                    break
                try:
                    if not isinstance(json.loads(raw), dict):
                        raise ValueError('Use um objeto JSON por algoritmo.')
                    options['hyperparameters'] = raw
                    break
                except ValueError as error:
                    print(f'Hiperparâmetros inválidos: {error}')
        if module in ('3', '4', '5'):
            options['seed'] = _external_number('Seed (vazio=padrão da CLI)', integer=True, minimum=0)
        if module in ('4', '5'):
            options['runs'] = _external_number('Execuções (vazio=padrão da CLI)', integer=True)
            options['generations'] = _external_number('Gerações (vazio=padrão da CLI)', integer=True)
        if module == '4' and confirm('Personalizar também os parâmetros do AG'):
            options.update({key.replace('_','-'): value for key, value in asdict(_select_ga_config()).items() if key != 'objective' and value is not None})
        return options
    fields += [Field('advanced', 'Parâmetros avançados', advanced)]
    def build(v):
        data = v['data']
        command = {'1': 'pipeline', '2': 'prepare', '3': 'train', '4': 'ga', '5': 'pipeline'}[module]
        argv = [command, '--data', data['path']]
        argv += [item for key in ('sequence_column', 'target_column', 'dataset_id', 'objective') for item in ('--' + key.replace('_', '-'), data[key])]
        if data.get('allow_singletons'):
            argv += ['--allow-singletons']
        if module in ('1', '3'):
            argv += ['--algorithms', ','.join(v['models']), '--representations', ';'.join('+'.join(d) for d in v['descriptors'])]
        if module == '3':
            argv += ['--training-profile', v['training_profile']]
        if module == '2':
            argv += ['--representations', ';'.join('+'.join(d) for d in v['descriptors'])]
            argv += option_args(v['esm_options'])
            if v['esm_options'].get('esm-local-files-only') is False:
                argv += ['--no-esm-local-files-only']
        if module == '1':
            argv += ['--all-trained', '--runs', v['runs'], '--seed', v['seed']]
            argv += [item for key, value in asdict(v['ga']).items() if key != 'objective' and value is not None for item in ('--' + key.replace('_', '-'), value)]
        if module == '4':
            argv += ['--catalog', v['catalog'], *v['selection']]
        return argv + option_args(v['advanced'])
    # A data correction must recollect the actual fields, not return an old captured object.
    first = True
    def collect_data():
        nonlocal first, values
        if first:
            first = False
            return values
        values = data_input()
        if module == '4':
            # A corrected dataset must be previewed with the catalog again, never with stale model choices.
            change_selection()
        return values
    fields[0] = Field('data', 'Dados e objetivo', collect_data)
    def preview(v):
        from .representations import is_esm2
        if module == '3':
            from dataclasses import replace
            from .tuned_training import training_plan
            base = FrameworkConfig.load(v['advanced']['config']) if v['advanced'].get('config') else defaults
            updates = {'profile': v['training_profile'], 'models': v['models'], 'descriptor_sets': v['descriptors']}
            if updates['profile'] != base.training.profile:
                updates['test_fraction'] = .1 if updates['profile'] == 'vinicius_random_search' else 0.
            for flag, field in (('cv-splits', 'n_splits'), ('cv-repeats', 'n_repeats'), ('test-fraction', 'test_fraction'),
                                ('search-seconds', 'search_seconds')):
                if v['advanced'].get(flag) is not None:
                    updates[field] = v['advanced'][flag]
            effective = replace(base.training, **updates)
            if effective.profile == 'vinicius_random_search':
                print('Prévia: ' + json.dumps(training_plan(v['data']['dataset_id'], effective), ensure_ascii=False))
            else:
                print(f'Protocolo histórico: CV {effective.n_splits}×{effective.n_repeats}; teste {effective.test_fraction:g}; sem busca.')
        if module == '2' and any(is_esm2(s) for s in v['descriptors']):
            from .embedding_preparation import sequence_input
            from .config import DataConfig
            try:
                data = {**v['data'], 'path': str(v['data']['path'])}
                rows, _, _ = sequence_input(DataConfig(**data), v['advanced'].get('id-column'))
                base = FrameworkConfig.load(v['advanced']['config']) if v['advanced'].get('config') else defaults
                from .esm2 import ESM2Options
                runtime = asdict(ESM2Options(**base.training.esm2_options))
                for flag, value in v['esm_options'].items():
                    runtime[flag.removeprefix('esm-').replace('-', '_')] = value
                print('Operação ESM-2 efetiva: ' + '; '.join(f'{key}={value}' for key, value in runtime.items()))
                print(f"Base {data['dataset_id']}: {len(rows)} sequências, matriz esperada {len(rows)} × 320; "
                      'checkpoint facebook/esm2_t6_8M_UR50D. Scores são opcionais nesta preparação.')
                print(f"Destino: {v['advanced'].get('output') or base.output}/preparations/<run_id>; "
                      'NPZ bruto, associação CSV e manifestos; dados originais preservados.')
            except (ValueError, OSError, KeyError) as error:
                print(f'Prévia indisponível: {error}; corrija o campo de dados se necessário.')
        elif v['data'].get('allow_singletons'):
            print('Política de monômeros: zero_vector; AAC normal, pares zerados somente em sequências unitárias.')
    form(MAIN_LABELS[int(module) - 1], fields, build, preview=preview,
         change='Grava artefatos em pasta própria após confirmação. Não modifica dados originais; usa os contratos científicos da CLI.')


def main():
    while True:
        print('\nSAGAPEP — Framework de Descoberta de Peptídeos')
        for index, label in enumerate(MAIN_LABELS, 1):
            print(f'{index} — {label}')
        print('0 — Sair\n? — Ajuda')
        try:
            with help_context('Escolha o objetivo científico. Operações 1–5 preparam/treinam/otimizam; 6 valida; 7 gerencia docking. Consultas são somente leitura; alterações e processamento exigem confirmação.'):
                choice = ask('Operação (Enter encerra sem executar)', default='0')
            if choice == '0':
                return
            if choice not in MAIN_HELP:
                print('Escolha um módulo de 1 a 8, 0 para sair ou ? para ajuda.')
                continue
            with help_context(MAIN_HELP[choice]):
                if choice == '6':
                    from .interactive import _interactive_external_validation
                    _interactive_external_validation()
                elif choice == '7':
                    from .interactive import _interactive_docking_bank
                    _interactive_docking_bank()
                elif choice == '8':
                    from .interactive_datasets import dataset_menu
                    dataset_menu()
                else:
                    data_operation(choice)
            print('De volta ao menu principal. Escolha outra tarefa ou 0 para sair.')
        except Back:
            print('Operação cancelada; de volta ao menu principal.')
        except (EOFError, KeyboardInterrupt, ExitMenu):
            print('\nSessão encerrada. Nenhuma nova operação foi iniciada.')
            return
        except (OSError, ValueError, KeyError, TypeError, sqlite3.Error) as error:
            print(f'Operação não concluída: {error}. Volte a escolher a tarefa para corrigir os dados.')
