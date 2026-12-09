"""Protocol selection and an explicitly saved UI preference, independent of SQLite schema."""
import json
import os
from pathlib import Path
import sqlite3
from tempfile import NamedTemporaryFile

from .docking_repository import DEFAULT_DATABASE, protocol_document
from .artifact_names import filename
from .interactive_context import (Back, ProtocolInput, ask, confirm, help_context,
                                  input_path, registered_protocols, show_table)


def builtin_protocol(campaign=''):
    document = {'method': 'HPEPDOCK', 'scoring_function': 'ITScore', 'verification_status': 'UNVERIFIED'}
    if campaign:
        document['campaign_id'] = campaign
    return document


def preference_path(database):
    path = Path(database)
    historical = path.with_name(path.name + '.protocol-default.json')
    if historical.is_file():
        return historical
    name = filename(dataset='COMPARTILHADA', algorithm='SEM_MODELO', representation='SEM_REPRESENTACAO',
        stage='preferencias', content='protocolo_padrao', details='ponteiro', run_id='operacional',
        configuration={'database': str(path.resolve())}, extension='json')
    return path.with_name(name)


def read_default(database, rows):
    path = preference_path(database)
    if not path.exists():
        return None, False
    try:
        saved = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(saved, dict) or saved.get('version') != 1:
            raise ValueError('formato de preferência incompatível')
        selected = next((row for row in rows if row['protocol_id'] == saved.get('protocol_id')
            and row['protocol_fingerprint'] == saved.get('protocol_fingerprint') and row['scope'] == saved.get('scope')), None)
        if selected is None:
            raise ValueError('o ID, fingerprint ou escopo não corresponde ao banco atual')
        return selected, False
    except (OSError, ValueError, TypeError) as error:
        print(f'Padrão salvo indisponível: {error}. Escolha explicitamente um protocolo; arquivo: {path}')
        return None, True


def save_default(database, row):
    """Atomically save only a protocol identity pointer; never alter experimental definitions."""
    path = preference_path(database)
    payload = {'version': 1, 'protocol_id': row['protocol_id'],
               'protocol_fingerprint': row['protocol_fingerprint'], 'scope': row['scope']}
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent,
                                prefix=path.name + '.', suffix='.tmp', delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(payload, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def _show_protocols(database, rows, selected, stale=False):
    print(f'\nProtocolos cadastrados no banco {database}: {len(rows)}')
    if rows:
        display = [{**row, 'target_name': 'não informado' if row['target_name'] == 'unknown' else row['target_name'],
                    'default': 'sim' if selected and row['protocol_id'] == selected['protocol_id'] else ''} for row in rows]
        show_table(display, [('protocol_id', 'ID'), ('target_name', 'Alvo'), ('method', 'Método'),
            ('scoring_function', 'Pontuação'), ('verification_status', 'Verificação'), ('scope', 'Escopo/campanha'), ('default', 'Padrão')])
    else:
        print('Nenhum protocolo cadastrado. Use o padrão HPEPDOCK ou informe um JSON; a importação confirmada fará o cadastro.')
    print('P — HPEPDOCK / ITScore / UNVERIFIED (alvo e receptor não presumidos).')
    if selected:
        print(f"Padrão escolhido pelo usuário: ID {selected['protocol_id']} — {selected['target_name']} / {selected['method']} / {selected['verification_status']}.")
    elif stale:
        print('Nenhum padrão ativo: a preferência salva exige nova escolha explícita.')
    else:
        print('Padrão inicial: P — HPEPDOCK/ITScore não verificado.')
    print('L — Listar novamente; D ID — definir um cadastrado como padrão; 0 — Voltar; ? — Ajuda.')
    print('Reutilizar a definição armazenada preserva seus campos; não acrescenta evidência de comparabilidade.')


def choose_protocol(database=None, *, optional=False, prefer_single=False):
    effective_database = Path(database) if database is not None else DEFAULT_DATABASE
    while True:
        try:
            rows = registered_protocols(effective_database)
        except (OSError, ValueError, sqlite3.Error) as error:
            if not optional:
                raise
            print(f'Não foi possível listar protocolos do banco {effective_database}: {error}. JSON manual ou ausência de protocolo continuam disponíveis.')
            rows = []
        selected, stale = read_default(effective_database, rows)
        _show_protocols(effective_database, rows, selected, stale)
        default = None if optional or stale else str(selected['protocol_id']) if selected else 'P'
        if prefer_single and len(rows) == 1 and not optional and not stale and not selected:
            default = str(rows[0]['protocol_id'])
            print(f"Único protocolo cadastrado: ID {default}. Enter o seleciona para esta análise, preservando campos e evidências.")
        if optional:
            print('Nesta validação, Enter ou N mantém a ausência de declaração de protocolo.')
        with help_context('Escolha um ID exibido ou JSON existente. Enter usa o padrão em operações obrigatórias; '
                          'P oferece HPEPDOCK não verificado e permite declarar a campanha. D ID salva somente a preferência de interface, após confirmação. '
                          'Não presume comparabilidade, receptor ou equivalência entre campanhas.'):
            value = ask('Protocolo (ID, P, JSON ou comando; 0=voltar)', default=default)
        if value == '0':
            raise Back
        if optional and value.lower() in ('', 'n'):
            return None
        if not value:
            print('Escolha explicitamente um ID cadastrado, P ou um JSON existente.')
            continue
        if value.lower() == 'l':
            continue
        if value.lower().startswith('d '):
            identifier = value[2:].strip()
            row = next((item for item in rows if str(item['protocol_id']) == identifier), None)
            if row is None:
                print('ID não cadastrado. Use um ID da lista; nenhum padrão foi alterado.')
                continue
            document = json.loads(row['parameters_json'])
            protocol_document(document)
            print(f"Padrão proposto: ID {row['protocol_id']} / {row['target_name']} / {row['method']} / {row['scope']} / {row['verification_status']}.")
            print('Altera somente a preferência de seleção. Não modifica protocolos, avaliações ou comparabilidade no SQLite.')
            if confirm('Salvar este protocolo como padrão para este banco'):
                try:
                    save_default(effective_database, row)
                    print(f'Padrão salvo em {preference_path(effective_database)}.')
                except OSError as error:
                    print(f'Não foi possível salvar o padrão: {error}. Escolha um protocolo para esta operação.')
            else:
                print('Alteração do padrão cancelada.')
            continue
        if value.lower() == 'p':
            print('HPEPDOCK/ITScore não verificado. Sem campanha declarada, resultados exigem revisão para reutilização automática.')
            campaign = ask('Identificador da campanha (vazio=sem reutilização automática)')
            return ProtocolInput(builtin_protocol(campaign))
        row = next((item for item in rows if str(item['protocol_id']) == value), None)
        if row:
            document = json.loads(row['parameters_json'])
            protocol_document(document)
            return ProtocolInput(document)
        if value.isdigit():
            print('ID não cadastrado. Escolha um ID exibido, P ou um JSON existente; L reapresenta a lista.')
            continue
        path = input_path(value)
        try:
            document = json.loads(path.read_text(encoding='utf-8-sig'))
            protocol_document(document)
            return ProtocolInput(document, path)
        except (OSError, ValueError, TypeError) as error:
            print(f'JSON de protocolo inválido ou inexistente: {error}. Escolha um ID, P ou outro caminho.')
