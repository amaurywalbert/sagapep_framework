"""Terminal navigation, contextual choices and read-only previews. No scientific decisions."""
from contextlib import contextmanager, redirect_stdout, ExitStack, nullcontext
from contextvars import ContextVar
from dataclasses import dataclass
from io import StringIO
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from .artifacts import write_json
from .config import FrameworkConfig
from .external_discovery import REQUIRED_ARTIFACTS


class Back(Exception):
    """Cancel the current form and return to its owning menu."""


class ExitMenu(Exception):
    """Exit the interactive session without starting another operation."""


HELP = ContextVar('interactive_help', default='Escolha uma operação. Nenhum processamento começa sem confirmação.')


@contextmanager
def help_context(message):
    token = HELP.set(message)
    try:
        yield
    finally:
        HELP.reset(token)


def ask(prompt, *, default=None):
    while True:
        suffix = f' [{default}]' if default is not None else ''
        value = input(f'{prompt}{suffix}: ').strip()
        if value == '?':
            print(HELP.get())
            print('Navegação: 0 nas listas = voltar; voltar/cancelar em campos = cancelar a operação; sair = encerrar; ? = ajuda.')
            continue
        if value.lower() in ('sair', '/sair'):
            raise ExitMenu
        if value.lower() in ('voltar', 'cancelar', '/voltar'):
            raise Back
        return value or (default if default is not None else '')


def confirm(prompt='Confirmar execução', *, default='n'):
    while True:
        value = ask(prompt + ' (s/n)', default=default).lower()
        if value == '0':
            raise Back
        if value in ('s', 'sim', 'n', 'nao', 'não'):
            return value in ('s', 'sim')
        print('Informe s para sim ou n para não.')


def once(initial, collect):
    """Reuse an already collected field once; corrections invoke its real collector."""
    first = True
    def get():
        nonlocal first
        if first:
            first = False
            return initial
        return collect()
    return get


def input_path(value):
    if len(value) >= 2 and value[0] == value[-1] and value[0] in '\"\'':
        value = value[1:-1]
    return Path(value).expanduser()


def show_table(rows, columns):
    """Small textual tables without a JSON dump; columns are (field,label) pairs."""
    if not rows:
        print('Nenhum registro encontrado.')
        return
    labels = [label for _, label in columns]
    print(' | '.join(labels))
    for row in rows:
        print(' | '.join(str(row.get(key, '') if row.get(key) is not None else '—') for key, _ in columns))


def experiment_summary(path):
    path = Path(path)
    try:
        meta = json.loads((path / 'experiment.json').read_text(encoding='utf-8'))
        return {'path': str(path), 'experiment_id': meta.get('experiment_id', 'não informado'),
                'created_at': meta.get('created_at', 'não informada'), 'models': len(meta.get('model_ids', []))}
    except (OSError, ValueError, TypeError, AttributeError):
        return {'path': str(path), 'experiment_id': 'não disponível', 'created_at': 'não disponível', 'models': 'não disponível'}


def discover_experiments(roots=None):
    roots = roots or (Path(FrameworkConfig().output), Path('results'))
    found = {}
    for root in roots:
        for manifest in sorted(Path(root).glob('**/experiment.json')):
            directory = manifest.parent.resolve()
            if 'database_snapshot' in directory.parts or not all((directory / name).is_file() for name in REQUIRED_ARTIFACTS):
                continue
            try:
                meta = json.loads(manifest.read_text(encoding='utf-8'))
                if not isinstance(meta, dict) or not isinstance(meta.get('model_ids'), list) or not meta.get('experiment_id'):
                    continue
                from .external_import import read_csv
                selected = read_csv(directory / 'selected_surrogates.csv')
                if set(selected.model_id) != set(meta['model_ids']) or selected.model_id.duplicated().any():
                    continue
            except (OSError, ValueError, KeyError, AttributeError, TypeError):
                continue
            found[directory] = experiment_summary(directory)
    return list(found.values())


def choose_experiment(prompt='Experimento AG/pipeline'):
    roots = None
    while True:
        records = discover_experiments(roots)
        print('Experimentos encontrados (nenhum é escolhido pela data):')
        show_table([{'number': i, **row} for i, row in enumerate(records, 1)],
                   [('number', 'Nº'), ('experiment_id', 'Experimento'), ('created_at', 'Data'), ('models', 'Modelos'), ('path', 'Pasta')])
        value = ask(prompt + ' (número, caminho ou r=outra raiz; 0=voltar)')
        if value == '0':
            raise Back
        if value.lower() == 'r':
            root = input_path(ask('Raiz de busca'))
            if root.is_dir():
                roots = (root,)
            else:
                print('Raiz de busca inexistente.')
            continue
        path = Path(records[int(value) - 1]['path']) if value.isdigit() and 1 <= int(value) <= len(records) else input_path(value)
        if validate_path(path, 'experiment'):
            show_table([experiment_summary(path)], [('experiment_id', 'Experimento'), ('created_at', 'Data'), ('models', 'Modelos'), ('path', 'Pasta')])
            return path


def validate_path(path, kind):
    try:
        if kind == 'output':
            if path.exists() and not path.is_dir():
                raise ValueError('O caminho de saída existe e não é uma pasta.')
        elif kind == 'catalog':
            if not path.is_dir():
                raise ValueError('Catálogo de modelos não localizado; informe uma pasta existente.')
        elif kind == 'experiment':
            if not path.is_dir():
                raise ValueError('Pasta de experimento inexistente.')
            missing = [name for name in REQUIRED_ARTIFACTS if not (path / name).is_file()]
            if missing:
                raise ValueError('Pasta de experimento incompatível; arquivos ausentes: ' + ', '.join(missing))
        elif kind == 'docking_input':
            if not path.is_file() and not path.is_dir():
                raise ValueError('Arquivo ou diretório não encontrado.')
        elif not path.is_file():
            raise ValueError('Arquivo não encontrado.')
        if kind in ('protocol', 'experiment'):
            source = path / 'experiment.json' if kind == 'experiment' else path
            if not isinstance(json.loads(source.read_text(encoding='utf-8-sig')), dict):
                raise ValueError('O JSON deve conter um objeto.')
        return True
    except (OSError, ValueError) as error:
        print(f'{error} Informe o caminho novamente.')
        return False


def path_choice(prompt, *, kind='file', optional=False, default=None):
    if kind == 'experiment':
        return choose_experiment(prompt)
    while True:
        value = ask(prompt + (' (opcional; vazio = padrão da CLI)' if optional else ''), default=default)
        if value == '0':
            raise Back
        if not value:
            if optional:
                return None
            print('Informe um caminho.')
            continue
        path = input_path(value)
        if validate_path(path, kind):
            return path


def database_choice():
    from .docking_repository import DEFAULT_DATABASE
    paths = sorted(Path('storage').glob('*.sqlite'))
    if paths:
        show_table([{'number': i, 'path': str(p)} for i, p in enumerate(paths, 1)], [('number', 'Nº'), ('path', 'Banco local')])
    value = ask('Banco SQLite (número ou caminho; 0=voltar)', default=str(DEFAULT_DATABASE))
    if value == '0':
        raise Back
    return paths[int(value) - 1] if value.isdigit() and 1 <= int(value) <= len(paths) else input_path(value)


@dataclass
class ProtocolInput:
    document: dict
    path: Path | None = None

    def __str__(self):
        if self.path:
            return str(self.path)
        return f"Protocolo cadastrado: {self.document.get('target_name', 'alvo não informado')} / {self.document.get('method', 'método não informado')} / {self.document.get('verification_status', 'UNVERIFIED')}"


def registered_protocols(database):
    from .docking_repository import DockingRepository
    if database is None or not Path(database).is_file():
        return []
    with DockingRepository(database, readonly=True) as repo:
        return repo.rows('SELECT * FROM docking_protocols ORDER BY protocol_id')


def choose_protocol(database=None, *, optional=False):
    from .docking_repository import protocol_document
    rows = registered_protocols(database)
    show_table(rows, [('protocol_id', 'ID'), ('target_name', 'Alvo'), ('method', 'Método'),
                     ('verification_status', 'Verificação'), ('scope', 'Escopo'), ('protocol_fingerprint', 'Fingerprint')])
    print('Informe o ID cadastrado ou um JSON existente. Exemplo incompleto: examples/docking_protocol.json.')
    print('Reutilizar a definição armazenada preserva seus campos; não acrescenta evidência de comparabilidade.')
    while True:
        value = ask('Protocolo (ID ou caminho; 0=voltar)' + ('; vazio=sem declaração' if optional else ''))
        if value == '0':
            raise Back
        if not value and optional:
            return None
        stored = next((r for r in rows if str(r['protocol_id']) == value), None)
        if stored:
            return ProtocolInput(json.loads(stored['parameters_json']))
        path = input_path(value)
        if validate_path(path, 'protocol'):
            try:
                document = json.loads(path.read_text(encoding='utf-8-sig'))
                if database is not None:
                    protocol_document(document)
                return ProtocolInput(document, path)
            except (ValueError, TypeError) as error:
                print(f'Protocolo inválido: {error}')
        else:
            print('JSON de protocolo inválido ou inexistente; corrija somente este campo.')


def choose_record(rows, id_key, columns, prompt):
    if not rows:
        print('Nenhum registro disponível para esta operação.')
        raise Back
    show_table([{'number': i, **r} for i, r in enumerate(rows, 1)], [('number', 'Nº'), *columns])
    while True:
        value = ask(prompt + ' (número da linha ou id:ID; 0=voltar)')
        if value == '0':
            raise Back
        if value.startswith('id:'):
            matches = [r for r in rows if str(r[id_key]) == value[3:]]
            if len(matches) == 1:
                return matches[0]
            if len(matches) > 1:
                print('ID ambíguo neste conjunto: selecione a linha exata exibida.')
        elif value.isdigit() and 1 <= int(value) <= len(rows):
            return rows[int(value) - 1]
        elif value.isdigit():
            matches = [r for r in rows if str(r[id_key]) == value]
            if len(matches) == 1:
                return matches[0]
        print('Escolha uma linha exibida ou um ID existente com o prefixo id:.')


def run_cli(argv):
    """Materialize stored protocols only for the duration of an explicitly chosen CLI call."""
    from .cli import main
    with ExitStack() as stack:
        resolved = []
        for value in argv:
            if isinstance(value, ProtocolInput):
                if value.path is None:
                    directory = Path(stack.enter_context(TemporaryDirectory()))
                    path = directory / 'protocol.json'
                    write_json(path, value.document)
                else:
                    path = value.path
                resolved.append(str(path))
            else:
                resolved.append(str(value))
        output = StringIO()
        try:
            # Keep long-running training/GA/validation status visible in the terminal.
            with redirect_stdout(output) if resolved[0].startswith('docking-') else nullcontext():
                main(resolved)
            success = True
        except SystemExit as error:
            success = error.code in (None, 0)
        except (OSError, ValueError, KeyError, TypeError, sqlite3.Error) as error:
            print(f'Operação não concluída: {error}')
            success = False
        text = output.getvalue()
        if resolved[0].startswith('docking-'):
            render_docking_output(resolved[0], text)
        if not success:
            print('Operação não concluída. Os parâmetros foram mantidos para correção.')
        return success


def render_docking_output(command, text):
    if command == 'docking-import':
        items = []
        for line in text.splitlines():
            try:
                items.append(json.loads(line))
            except ValueError:
                print(line)
        print('Importação: ' + ', '.join(f'{label}: {sum(r.get(key, 0) for r in items)}' for key, label in
              [('new_peptides', 'novas sequências'), ('new_evaluations', 'novas avaliações'), ('new_poses', 'novas poses'), ('existing_records', 'poses já existentes')]))
        print(f"Arquivos duplicados: {sum(r.get('status') == 'DUPLICATE' for r in items)}. Conflitos são rejeitados pelo importador; confira o histórico quando houver erro.")
    elif command == 'docking-info':
        try:
            start = text.index('{')
            print(text[:start], end='')
            data = json.loads(text[start:])
            show_table(data['evaluations'], [('evaluation_id', 'Avaliação'), ('sequence', 'Sequência'), ('protocol_id', 'Protocolo'), ('reference_score', 'Rank 1'), ('n_poses', 'Poses')])
            show_table(data['submissions'], [('submission_id', 'Submissão'), ('sequence', 'Sequência'), ('status', 'Estado')])
        except (ValueError, KeyError):
            print(text, end='')
    elif command == 'docking-plan':
        print(text, end='')
        for line in text.splitlines():
            if line.startswith('Planejamento: '):
                directory = Path(line.removeprefix('Planejamento: '))
                from .external_import import read_csv
                plan = read_csv(directory / 'docking_plan.csv')
                manifest = json.loads((directory / 'docking_plan_manifest.json').read_text(encoding='utf-8'))
                print(f"Indicações dos modelos: {len(manifest['origins'])}; sequências distintas: {len(plan)}.")
                for status in ('AVAILABLE', 'SUBMITTED', 'NEW', 'OTHER_PROTOCOL', 'REVIEW_REQUIRED'):
                    print(f'{status}: {int(plan.status.eq(status).sum())}')
                print(f'FASTA de novas submissões: {directory / "docking_pending.fasta"}')
                print('Nenhum envio foi registrado. Próximo passo: revisar o FASTA e registrar o envio manual no menu 7 → 4.')
    else:
        try:
            result = json.loads(text)
            for key, value in result.items():
                print(f'{key}: {value}')
        except ValueError:
            print(text, end='')


@dataclass
class Field:
    key: str
    label: str
    collect: object


def describe(value):
    from dataclasses import asdict, is_dataclass
    labels = {'mapping': 'Mapeamento', 'catalog': 'Catálogo', 'output': 'Diretório de saída',
              'expected-poses': 'Poses esperadas', 'k': 'K', 'relevance-threshold': 'Limiar de relevância',
              'path': 'CSV', 'sequence_column': 'Coluna de sequência', 'target_column': 'Coluna-alvo',
              'dataset_id': 'Base', 'objective': 'Objetivo', 'experiment': 'Experimento', 'sequences': 'Sequências'}
    if is_dataclass(value) and not isinstance(value, ProtocolInput):
        value = asdict(value)
    if isinstance(value, dict):
        return '; '.join(f'{labels.get(k, k)}: {describe(v)}' for k, v in value.items()) or 'Padrões da CLI'
    if isinstance(value, (list, tuple)):
        return '; '.join(describe(v) for v in value)
    return 'não informado (padrão da CLI quando aplicável)' if value is None else str(value)


def form(title, fields, build, *, preview=None, change='Nenhuma alteração no banco; gera artefatos em pasta própria.'):
    values = {field.key: field.collect() for field in fields}
    while True:
        print(f'\n{title}')
        for field in fields:
            print(f'{field.label}: {describe(values[field.key])}')
        if preview:
            preview(values)
        print(change)
        if not confirm():
            print('Operação cancelada; nenhum comando foi executado.')
            return
        if run_cli(build(values)):
            print('Operação concluída. ' + change)
            return
        print('Corrigir um campo sem perder os demais parâmetros:')
        for i, field in enumerate(fields, 1):
            print(f'{i} — {field.label}')
        while True:
            choice = ask('Campo a corrigir; 0=cancelar', default='0')
            if choice == '0':
                return
            if choice.isdigit() and 1 <= int(choice) <= len(fields):
                field = fields[int(choice) - 1]
                values[field.key] = field.collect()
                break
            print('Selecione um dos campos exibidos.')
