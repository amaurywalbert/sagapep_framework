"""Dataset forms use the same CLI and confirmation/correction conventions."""
from pathlib import Path

from .dataset_builder import discover_datasets
from .interactive_context import (Back, Field, ask, choose_protocol, database_choice,
    form, help_context, input_path, once, path_choice, run_cli, show_table)


def dataset_menu():
    labels = ('Gerar sequências', 'Listar datasets', 'Consultar status',
              'Exportar sequências pendentes', 'Finalizar dataset',
              'Planejar avaliações', 'Importar resultados')
    root = input_path(ask('Raiz dos datasets', default='data'))

    def choose_dataset():
        records = discover_datasets(root)
        generated = [r for r in records if r['state'] != 'EXTERNAL_VALID']
        show_table([{'number': i, **r} for i, r in enumerate(generated, 1)],
            [('number', 'Nº'), ('dataset_id', 'Dataset'), ('state', 'Estado'), ('rows', 'Sequências')])
        value = ask('Dataset (número ou ID; 0=voltar)')
        if value == '0':
            raise Back
        return generated[int(value) - 1]['dataset_id'] if value.isdigit() and 1 <= int(value) <= len(generated) else value

    while True:
        print('\n8 — Construir e gerenciar datasets')
        for i, label in enumerate(labels, 1):
            print(f'{i} — {label}')
        try:
            with help_context('Random/LHS gera PENDING sem scores. Importar usa SQLite; finalizar exige cobertura completa e referência sem ambiguidade. 0=voltar; cancelar abandona formulário.'):
                choice = ask('Operação (0=voltar)', default='0')
                if choice == '0':
                    return
                if choice == '2':
                    show_table(discover_datasets(root, include_duplicates=True), [('dataset_id', 'Dataset'), ('state', 'Estado'), ('rows', 'Sequências'), ('path', 'Caminho')])
                    continue
                if choice not in ('1', '3', '4', '5', '6', '7'):
                    print('Escolha de 1 a 7, ou 0 para voltar.')
                    continue
                if choice == '1':
                    from .interactive import _ask_int
                    fields = [Field('dataset-id', 'Identificador', lambda: ask('Identificador do dataset')),
                        Field('method', 'Método', lambda: ask('Método (lhs/random)', default='lhs')),
                        Field('preset', 'Preset', lambda: ask('Preset (article-296 ou custom)', default='article-296').replace('custom', '')),
                        Field('seed', 'Semente', lambda: _ask_int('Seed', default=42, minimum=0))]
                    def parameters():
                        print('Para article-296 mantenha 296, 1, 10 e alocação vazia.')
                        return {'size': _ask_int('Quantidade total', default=296, minimum=1),
                            'min-residues': _ask_int('Comprimento mínimo', default=1, minimum=1),
                            'max-residues': _ask_int('Comprimento máximo', default=10, minimum=1),
                            'allocation': ask('Alocação JSON (vazio=uniforme por comprimento)')}
                    fields.append(Field('parameters', 'Quantidades e comprimentos', parameters))
                    def build(v):
                        options = {k: v[k] for k in ('dataset-id', 'method', 'preset', 'seed') if v[k] != ''}
                        options.update({k: value for k, value in v['parameters'].items() if value != ''})
                        return ['dataset-generate', '--root', root] + [item for k, value in options.items() for item in ('--' + k, value)]
                    form('Gerar dataset — resumo', fields, build,
                         change='Grava sequências PENDING, manifesto e relatório. Não executa docking nem registra envio.')
                    continue
                identifier = choose_dataset()
                database = database_choice()
                protocol = choose_protocol(database, optional=choice in ('3', '4'))
                command = {'3': 'status', '4': 'export', '5': 'finalize', '6': 'plan', '7': 'import'}[choice]
                base = ['dataset-' + command, '--root', root, '--dataset-id', identifier, '--database', database]
                if protocol:
                    base += ['--protocol', protocol]
                if choice == '3':
                    run_cli(base)
                    continue
                fields = [Field('dataset-id', 'Dataset', once(identifier, choose_dataset)),
                    Field('database', 'Banco', once(database, database_choice)),
                    Field('protocol', 'Protocolo', once(protocol, lambda: choose_protocol(database, optional=choice == '4')))]
                if choice in ('4', '6'):
                    fields += [Field('output', 'Diretório novo de exportação', lambda: path_choice('Diretório de exportação', kind='output'))]
                if choice == '7':
                    from .interactive import _external_files, _external_number
                    fields += [Field('files', 'Resultados', lambda: _external_files(allow_directories=True)),
                        Field('mapping', 'Mapeamento', lambda: path_choice('Mapeamento CSV', optional=True)),
                        Field('expected-poses', 'Poses esperadas', lambda: _external_number('Poses esperadas (vazio=não especificado)', integer=True, maximum=100))]
                def build_operation(v):
                    argv = ['dataset-' + command, '--root', root]
                    for key, value in v.items():
                        if value is not None:
                            argv += ['--' + key, *(value if isinstance(value, list) else [value])]
                    return argv
                form(labels[int(choice) - 1], fields, build_operation,
                     change='Confirme o dataset, protocolo e destino acima. Grava somente os artefatos/registros desta operação.')
        except Back:
            print('Formulário cancelado; de volta ao menu de datasets.')
