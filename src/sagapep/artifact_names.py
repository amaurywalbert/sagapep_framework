"""Canonical role-based paths, checked indexes and historical-layout readers."""
from dataclasses import asdict, is_dataclass
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import time
import unicodedata
from functools import wraps
import inspect
from hashlib import sha256
import posixpath

from .artifacts import digest, file_digest, identifier, now, versions

INDEX = 'artifact_manifest.json'
EXPORTS = '_artifacts'
RESERVED = {'CON', 'PRN', 'AUX', 'NUL', *(f'COM{i}' for i in range(1, 10)), *(f'LPT{i}' for i in range(1, 10))}


def component(value, limit=22):
    original = str(value)
    text = unicodedata.normalize('NFKD', original).encode('ascii', 'ignore').decode()
    text = re.sub(r'[^A-Za-z0-9_-]+', '-', text).strip('-_ .') or 'na'
    text = re.sub(r'[-_]{2,}', '-', text)
    if text.upper() in RESERVED:
        text = 'id-' + text
    if text != original or len(text) > limit:
        text = text[:max(1, limit - 9)] + '-' + digest(original)[:8]
    return text[:limit]


def members(value):
    if isinstance(value, set):
        return sorted(str(v) for v in value)
    if isinstance(value, (list, tuple, set)):
        return list(dict.fromkeys(str(v) for v in value))
    return [str(value)]


def dimension(value, aggregate):
    values = members(value)
    return values[0] if len(values) == 1 else aggregate


def filename(*, dataset, algorithm, representation, stage, details='', run_id, extension,
             configuration=None, content=None):
    """Portable bounded names; full composition/configuration belongs in metadata."""
    algorithm = dimension(algorithm, 'MULTIALGORITMO')
    algorithm = {'SVM': 'SVR', 'AG-SVM': 'AG-SVR', 'sem_modelo': 'SEM_MODELO'}.get(algorithm, algorithm)
    representation = dimension(representation, 'MULTIREPRESENTACAO')
    representation = {'esm2_vinicius': 'ESM2-8M', 'sem_representacao': 'SEM_REPRESENTACAO'}.get(representation, representation)
    representation = re.sub(r'(CKSNAP|CKSAAGP)(?::|_k)(\d+)', r'\1-k\2', representation).replace('+', '-')
    base = dimension(dataset, 'MULTIBASE')
    base = {'compartilhado': 'COMPARTILHADA', 'compartilhada': 'COMPARTILHADA', 'multibase': 'MULTIBASE'}.get(base, base)
    identity = {'dataset': members(dataset), 'algorithm': algorithm, 'representation': representation,
                'stage': stage, 'configuration': configuration or {}}
    fields = [component(base, 18), component(algorithm, 18),
              component(representation, 32), component(stage, 20), component(content or details or 'artefato', 30),
              component(details if content else 'geral', 24), component(run_id, 18) + '-' + digest(identity)[:8]]
    extension = str(extension).lstrip('.')
    if extension and not re.fullmatch(r'[A-Za-z0-9.]+', extension):
        raise ValueError('Extensão de artefato inválida.')
    return '__'.join(fields) + ('.' + extension if extension else '')


def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, suffix='.tmp', mode='w', encoding='utf-8', delete=False) as stream:
        temporary = Path(stream.name)
        try:
            json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            temporary.unlink(missing_ok=True)
            raise
    try:
        _replace_atomic(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _replace_atomic(source, target):
    """Bounded retry for short-lived Windows sharing/antivirus locks."""
    for attempt in range(6):
        try:
            os.replace(source, target)
            return
        except PermissionError:
            if attempt == 5:
                raise
            time.sleep(.01 * (attempt + 1))


def _export(source, destination, *, immutable=False, data=None):
    destination.parent.mkdir(parents=True, exist_ok=True)
    expected = sha256(data).hexdigest() if data is not None else file_digest(source)
    if destination.exists():
        if file_digest(destination) != expected:
            raise ValueError(f'Colisão de nomes identificados: {destination}')
        return expected
    # Cache vectors and model bundles are immutable; links do not duplicate them.
    if immutable:
        try:
            os.link(source, destination)
            return expected
        except FileExistsError:
            if file_digest(destination) != expected:
                raise ValueError(f'Colisão de artefatos: {destination}')
            return expected
        except OSError:
            pass
    with tempfile.NamedTemporaryFile(dir=destination.parent, suffix='.tmp', delete=False) as stream:
        temporary = Path(stream.name)
    try:
        if data is None:
            shutil.copyfile(source, temporary)
        else:
            temporary.write_bytes(data)
        # Within a run exports are single-writer; refuse different existing bytes.
        if destination.exists() and file_digest(destination) != expected:
            raise ValueError(f'Colisão de artefatos: {destination}')
        _replace_atomic(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)
    return expected


def _markdown_export(source, directory):
    """Keep relative links valid when opening a flat identified report export."""
    prefix = posixpath.relpath(source.parent.relative_to(directory).as_posix() or '.', EXPORTS)
    def link(match):
        target = match.group(2)
        bare = target[1:-1] if target.startswith('<') else target
        if bare.startswith(('#', '/')) or re.match(r'^[A-Za-z][A-Za-z0-9+.-]*:', bare):
            return match.group(0)
        rewritten = posixpath.normpath(prefix + '/' + bare)
        if target.startswith('<'):
            rewritten = '<' + rewritten + '>'
        return match.group(1) + rewritten + match.group(3)
    text = source.read_text(encoding='utf-8')
    return re.sub(r'(!?\[[^\]]*\]\()(<[^>]*>|[^)\s]+)([^)]*\))', link, text).encode('utf-8')


def _file_context(source, relative, context, configuration):
    result = dict(context)
    if context['stage'] in {'treinamento', 'pipeline'} and (relative.endswith('_test_predictions.csv') or
            relative.startswith('surrogate_cv_') or 'validation_' in relative or
            relative.endswith(('_summary.csv', '_folds.csv'))):
        result['stage'] = 'avaliacao'
    # Descriptor sidecars already carry the exact ordered representation.
    sidecar = source.with_suffix('.json')
    if source.suffix == '.csv' and sidecar.is_file():
        metadata = json.loads(sidecar.read_text(encoding='utf-8'))
        if isinstance(metadata, dict) and metadata.get('descriptors') and metadata.get('feature_names'):
            result['representation'] = ['+'.join(metadata['descriptors'])]
    for model in configuration.get('model_sources', []):
        if model.get('model_id') and model['model_id'] in Path(relative).stem:
            algorithm = model.get('algorithm', model.get('model'))
            representation = model.get('representation', model.get('descriptors'))
            if algorithm:
                result['algorithm'] = [('AG-' if context['stage'] == 'otimizacao' else '') + algorithm]
            if representation:
                result['representation'] = [representation]
    if relative.endswith('_test_predictions.csv'):
        training = configuration.get('config', {})
        training = training.get('training', training)
        for algorithm in training.get('models', []):
            for descriptors in training.get('descriptor_sets', []):
                label = '+'.join(d.replace(':', '_k') for d in descriptors)
                if relative == f"{algorithm}_{label.replace('+', '_')}_test_predictions.csv":
                    result['algorithm'], result['representation'] = [algorithm], ['+'.join(descriptors)]
    return result


def publish_artifacts(directory, *, dataset, stage, algorithm='sem_modelo',
                      representation='sem_representacao', run_id=None, configuration=None,
                      inputs=(), files=None, parent_run_id=None, dry_run=False, canonical_only=False):
    directory = Path(directory).resolve()
    scoped = _scope(directory)
    if scoped and scoped[0] == directory:
        if files is not None:
            return _seal_selected(directory, scoped[1], files, inputs=inputs,
                                  parent_run_id=parent_run_id, dry_run=dry_run)
        return _seal(directory, scoped[1], inputs=inputs, parent_run_id=parent_run_id, dry_run=dry_run)
    if canonical_only:
        return None
    index = manifest_path(directory)
    if dry_run:
        if not directory.is_dir():
            raise ValueError('Simulação exige um diretório existente.')
    else:
        directory.mkdir(parents=True, exist_ok=True)
    configuration = asdict(configuration) if is_dataclass(configuration) else (configuration or {})
    # Paths and tuples get stable JSON semantics without changing scientific metadata.
    configuration = json.loads(json.dumps(configuration, default=str), parse_constant=lambda value: None)
    if not isinstance(configuration, dict):
        raise ValueError('Configuração do manifesto deve ser um objeto JSON.')
    previous = json.loads((directory / INDEX).read_text(encoding='utf-8')) if (directory / INDEX).exists() else None
    run_id = str(run_id or (previous or {}).get('run_id') or identifier(stage))
    context = dict(dataset=members(dataset), algorithm=members(algorithm), representation=members(representation),
                   stage=stage, run_id=run_id, configuration=configuration)
    children = []
    candidates = list(files) if files is not None else sorted(directory.rglob('*'))
    records = []
    for source in candidates:
        source = Path(source)
        if not source.is_absolute():
            source = directory / source
        if not source.is_file():
            continue
        relative = source.relative_to(directory).as_posix()
        parts = Path(relative).parts
        if EXPORTS in parts or source.name == INDEX or source.name.endswith(('.tmp', '.lock')):
            continue
        if {'.build', 'node_modules', '__pycache__', '.git', '.venv', '.cache'} & set(parts):
            continue
        if any((directory.joinpath(*parts[:i]) / INDEX).exists() for i in range(1, len(parts))):
            continue  # child executions publish their own composition and index
        suffix = '.tar.gz' if source.name.endswith('.tar.gz') else source.suffix
        role = relative[:-len(suffix)] if suffix else relative
        source_checksum = file_digest(source)
        data = _markdown_export(source, directory) if source.suffix == '.md' else None
        checksum = sha256(data).hexdigest() if data is not None else source_checksum
        detail = role.replace('/', '-') + '-' + checksum[:10]
        seed = configuration.get('seed')
        if seed is not None:
            detail = f'seed{seed}-' + detail
        file_context = _file_context(source, relative, context, configuration)
        name = filename(**file_context, details=detail, extension=suffix)
        destination = directory / EXPORTS / name
        if not dry_run:
            _export(source, destination, immutable=source.suffix in {'.joblib', '.npz', '.npy'}, data=data)
        records.append({'role': relative, 'path': destination.relative_to(directory).as_posix(),
                        'compatibility_path': relative, 'sha256': checksum, 'source_sha256': source_checksum,
                        'bytes': len(data) if data is not None else source.stat().st_size,
                        'dataset': file_context['dataset'], 'algorithm': file_context['algorithm'],
                        'representation': file_context['representation'], 'stage': file_context['stage']})
    if files is not None and previous:
        replaced = {r['role'] for r in records}
        records = [r for r in previous['artifacts'] if r['role'] not in replaced] + records
    records.sort(key=lambda row: row['role'])
    for path in sorted(directory.rglob(INDEX)):
        if path.parent != directory and EXPORTS not in path.relative_to(directory).parts:
            data = path.read_bytes()
            checksum = sha256(data).hexdigest()
            name = filename(**context, details='child-' + path.parent.relative_to(directory).as_posix() + '-' + checksum[:10], extension='json')
            snapshot = directory / EXPORTS / name
            if not dry_run:
                _export(path, snapshot, data=data)
            children.append({'path': snapshot.relative_to(directory).as_posix(), 'sha256': checksum,
                'locator': path.relative_to(directory).as_posix(), 'base': path.parent.relative_to(directory).as_posix()})
    content = {'schema_version': 1, **context, 'configuration_hash': digest(configuration),
        'created_at': (previous or {}).get('created_at', now()), 'updated_at': now(),
        'parent_run_id': parent_run_id, 'versions': versions(), 'inputs': list(inputs),
        'artifacts': records, 'children': children,
        'path_base': 'directory_containing_locator_artifact_manifest.json',
        'compatibility': 'contractual paths retained; resolve by role when absent'}
    if dry_run:
        return content
    if previous and {k: v for k, v in previous.items() if k != 'updated_at'} == {k: v for k, v in content.items() if k != 'updated_at'}:
        return directory / INDEX
    atomic_json(directory / INDEX, content)
    name = filename(**context, details='manifesto-' + digest(content)[:10], extension='json')
    _export(directory / INDEX, directory / EXPORTS / name)
    return directory / INDEX


def artifact_path(directory, role, *, verify=True):
    """Read contractual/historical paths first, then identified exports by role."""
    directory, relative = Path(directory), Path(role)
    if relative.is_absolute() or '..' in relative.parts:
        raise ValueError('Papel de artefato deve ser relativo à execução.')
    legacy = directory / relative
    if legacy.exists():
        return legacy
    index = directory / INDEX
    if index.exists():
        manifest = json.loads(index.read_text(encoding='utf-8'))
        matches = [a for a in manifest['artifacts'] if a['role'] == relative.as_posix()]
        if not matches:
            return legacy
        if len(matches) != 1:
            raise ValueError(f'Artefato ausente/ambíguo no manifesto: {role}')
        entry = matches[0]
        target = directory / entry['path']
        if not target.resolve().is_relative_to(directory.resolve()):
            raise ValueError('Caminho fora da execução no manifesto.')
        if verify and target.is_file() and file_digest(target) != entry['sha256']:
            raise ValueError(f'Integridade do artefato alterada: {target}')
        return target
    return legacy


def experiment_directories(root):
    """Discover new indexes and historical locator files exactly once."""
    root = Path(root)
    return sorted({p.parent for pattern in ('experiment.json', INDEX)
                   for p in root.rglob(pattern) if EXPORTS not in p.relative_to(root).parts
                   and 'database_snapshot' not in p.relative_to(root).parts
                   and artifact_path(p.parent, 'experiment.json').is_file()})


def identified_run(stage):
    """Publish completed execution outputs without changing their scientific data."""
    def decorate(function):
        signature = inspect.signature(function)
        @wraps(function)
        def execute(*args, **kwargs):
            bound = signature.bind(*args, **kwargs)
            bound.apply_defaults()
            arguments = bound.arguments
            result = function(*args, **kwargs)
            destination = (result.get('output_dir') or result.get('output')) if isinstance(result, dict) else result
            if not isinstance(destination, (str, Path)) or not Path(destination).is_dir():
                return result
            directory = Path(destination)
            metadata = {}
            for role in ('framework_configuration.json', 'training_configuration.json', 'experiment.json',
                         'external_validation.json', 'docking_plan_manifest.json', 'manifest.json', 'export.json'):
                path = artifact_path(directory, role)
                if path.is_file():
                    metadata[role] = json.loads(path.read_text(encoding='utf-8'))
            dataset = arguments.get('dataset')
            config = arguments.get('config')
            base = getattr(getattr(dataset, 'config', None), 'dataset_id', None)
            base = base or getattr(getattr(config, 'data', None), 'dataset_id', None)
            base = base or arguments.get('identifier')
            experiment = metadata.get('experiment.json', {})
            base = base or experiment.get('dataset', {}).get('dataset_id')
            source_experiment = arguments.get('experiment') or arguments.get('experiment_dir')
            if source_experiment is None:
                source_experiment = metadata.get('external_validation.json', {}).get('experiment')
            sources = []
            if source_experiment:
                path = artifact_path(source_experiment, 'experiment.json')
                if path.is_file():
                    parent = json.loads(path.read_text(encoding='utf-8'))
                    base = base or parent.get('dataset', {}).get('dataset_id')
                    sources.append({'path': str(path.resolve()), 'sha256': file_digest(path),
                                    'experiment_id': parent.get('experiment_id')})
            algorithms = list(getattr(config, 'models', ()))
            representations = ['+'.join(s) for s in getattr(config, 'descriptor_sets', ())]
            models = []
            selected = artifact_path(directory, 'selected_surrogates.csv')
            if not selected.is_file() and source_experiment:
                selected = artifact_path(source_experiment, 'selected_surrogates.csv')
            if selected.is_file():
                import pandas as pd
                frame = pd.read_csv(selected, keep_default_na=False)
                algorithms = list(dict.fromkeys(frame.get('algorithm', frame.get('model', []))))
                representations = list(dict.fromkeys(frame.get('representation', frame.get('descriptors', []))))
                models = frame[[c for c in ('model_id', 'training_id', 'training_artifacts', 'dataset_artifacts',
                                            'representation_contract', 'hyperparameters', 'algorithm', 'model',
                                            'representation', 'descriptors') if c in frame]].to_dict('records')
            if stage == 'otimizacao':
                algorithms = ['AG-' + a for a in algorithms]
            if not algorithms and getattr(config, 'method', None):
                algorithms = [config.method]
            for key in ('data_path', 'database', 'mapping_path', 'protocol_path'):
                value = arguments.get(key)
                if value and Path(value).is_file():
                    sources.append({'role': key, 'path': str(Path(value).resolve()), 'sha256': file_digest(value)})
            if dataset is not None:
                sources.append({'role': 'dataset', 'path': str(dataset.directory.resolve()),
                                'fingerprint': dataset.fingerprint})
                if getattr(dataset, 'embedding_preparation', None):
                    path = artifact_path(dataset.embedding_preparation, 'preparation.json')
                    sources.append({'role': 'raw_embedding_preparation', 'path': str(path.resolve()),
                                    'sha256': file_digest(path)})
            configuration = {'metadata': metadata, 'model_sources': models}
            if config is not None and is_dataclass(config):
                configuration['config'] = asdict(config)
                if hasattr(config, 'seed'):
                    configuration['seed'] = config.seed
            for key in ('seed', 'runs', 'evaluate', 'analysis_mode', 'training_id'):
                if key in arguments:
                    configuration[key] = arguments[key]
            run_id = arguments.get('artifact_run_id') or experiment.get('artifact_run_id')
            run_id = run_id or metadata.get('training_configuration.json', {}).get('artifact_run_id') or directory.name
            publish_artifacts(directory, dataset=base or 'multibase', stage=stage,
                algorithm=algorithms or 'sem_modelo', representation=representations or 'sem_representacao',
                run_id=run_id, configuration=configuration, inputs=sources,
                parent_run_id=(metadata.get('external_validation.json', {}).get('experiment_id') or
                    (list(dict.fromkeys(m['training_id'] for m in models if 'training_id' in m)) or None)))
            return result
        return execute
    return decorate
# Schema 2 extends the same naming/resolution service. Schema 1 is read and the
# explicit legacy export command remains available; new producers call begin_artifacts.
_legacy_resolve = artifact_path
_context_cache = {}
_index_stamps = {}
_negative_scopes = set()
_no_local_index = set()
_resolution_indexes = {}
_dirty_indexes = set()


def _lookups(root, data):
    """Index roles and historical paths once per loaded manifest, never per vector."""
    key = str(root)
    cached = _resolution_indexes.get(key)
    artifacts, legacy = data['artifacts'], data.get('legacy_paths', [])
    if (cached is None or cached['data'] is not data or cached['artifacts'] is not artifacts
            or cached['legacy_source'] is not legacy or cached['count'] != len(artifacts)):
        cached = {'data': data, 'artifacts': artifacts, 'legacy_source': legacy,
                  'legacy': set(legacy), 'roles': {a['role']: a for a in artifacts},
                  'paths': {a['path']: a for a in artifacts}, 'count': len(artifacts)}
        _resolution_indexes[key] = cached
    return cached


def _save_index(path, data):
    atomic_json(path, data)
    _negative_scopes.discard(str(path.parent))
    _dirty_indexes.discard(str(path))
    _context_cache[str(path.parent)] = (path, data)
    _index_stamps[str(path)] = (path.stat().st_mtime_ns, path.stat().st_size)


def manifest_path(directory):
    directory = Path(directory)
    paths = list(directory.glob('*__manifesto__*.json')) if directory.is_dir() else []
    if len(paths) > 1:
        raise ValueError(f'Manifestos canônicos ambíguos em {directory}')
    return paths[0] if paths else directory / INDEX


def _scope(directory):
    directory = Path(directory).resolve()
    if str(directory) in _negative_scopes:
        return None
    for candidate in (directory, *directory.parents):
        cached = _context_cache.get(str(candidate))
        if cached and cached[0].is_file():
            index, data = cached
            stamp = (index.stat().st_mtime_ns, index.stat().st_size)
            if _index_stamps.get(str(index)) != stamp:
                data = json.loads(index.read_text(encoding='utf-8'))
                _context_cache[str(candidate)] = (index, data)
                _index_stamps[str(index)] = stamp
            return candidate, index, data
        if str(candidate) in _no_local_index:
            continue
        index = manifest_path(candidate)
        if index.is_file():
            data = json.loads(index.read_text(encoding='utf-8'))
            if data.get('schema_version') == 2:
                _context_cache[str(candidate)] = (index, data)
                _index_stamps[str(index)] = (index.stat().st_mtime_ns, index.stat().st_size)
                return candidate, index, data
            if candidate == directory:
                break
        else:
            _no_local_index.add(str(candidate))
    _negative_scopes.add(str(directory))
    return None


def begin_artifacts(directory, *, dataset, stage, algorithm='SEM_MODELO',
                    representation='SEM_REPRESENTACAO', run_id=None, configuration=None, parent_run_id=None):
    """Enroll ONLY subsequent writes; never move/rename pre-existing files."""
    directory = Path(directory).resolve()
    _negative_scopes.clear()
    _no_local_index.discard(str(directory))
    directory.mkdir(parents=True, exist_ok=True)
    scoped = _scope(directory)
    existing = scoped[1] if scoped and scoped[0] == directory else manifest_path(directory)
    if existing.is_file():
        data = scoped[2] if scoped and scoped[0] == directory else json.loads(existing.read_text(encoding='utf-8'))
        if data.get('schema_version') == 2:
            updated_context = dict(dataset=members(dataset), algorithm=members(algorithm),
                representation=members(representation), stage=stage, run_id=str(run_id or data['run_id']),
                configuration=json.loads(json.dumps(asdict(configuration) if is_dataclass(configuration) else configuration or {}, default=str), parse_constant=lambda value: None))
            if data.get('write_context', {k:data[k] for k in updated_context}) != updated_context:
                data['write_context'] = updated_context
                _save_index(existing, data)
            _context_cache[str(directory)] = (existing, data)
            return existing
    legacy = [p.relative_to(directory).as_posix() for p in directory.rglob('*') if p.is_file()]
    context = dict(dataset=members(dataset), algorithm=members(algorithm), representation=members(representation),
                   stage=stage, run_id=str(run_id or directory.name),
                   configuration=json.loads(json.dumps(asdict(configuration) if is_dataclass(configuration)
                                                       else configuration or {}, default=str), parse_constant=lambda value: None))
    index = directory / filename(**context, content='manifesto', details='indice',
                                  extension='json')
    data = dict(schema_version=2, **context, configuration_hash=digest(context['configuration']),
                created_at=now(), updated_at=now(), versions=versions(), state='active',
                parent_run_id=parent_run_id, inputs=[], artifacts=[], children=[], legacy_paths=legacy,
                path_base='directory_containing_this_manifest', canonical=True)
    _save_index(index, data)
    _context_cache[str(directory)] = (index, data)
    return index


def _role_context(directory, role, data, override=None):
    base = data.get('write_context', data)
    context = {k: base[k] for k in ('dataset', 'algorithm', 'representation', 'stage', 'run_id', 'configuration')}
    context.update(override or {})
    cfg = context['configuration']
    nested = cfg.get('config', cfg)
    if not isinstance(nested, dict):
        nested = {}
    nested = nested.get('training', nested)
    # Infer explicit individual outputs from the real training grid, including tuning subfolders.
    for algorithm in nested.get('models', []):
        for ds in nested.get('descriptor_sets', []):
            label = '+'.join(d.replace(':', '_k') for d in ds).replace('+', '_')
            signature = f'{algorithm}_{label}'
            if role.startswith(f'searches/{signature}/') or Path(role).name.startswith(signature + '_'):
                context.update(algorithm=[algorithm], representation=['+'.join(ds)])
    if role.startswith('searches/'):
        context['stage'] = 'tuning'
    elif ('surrogate_cv_' in role or role.endswith('_test_predictions.csv')
          or role.endswith(('_summary.csv', '_folds.csv')) or role.startswith('figures/validation_')):
        context['stage'] = 'avaliacao'
    for model in cfg.get('model_sources', []):
        if str(model.get('model_id', '')) and model['model_id'] in role:
            algorithm = model.get('algorithm', model.get('model'))
            if algorithm:
                context['algorithm'] = [('AG-' if context['stage'] == 'otimizacao' else '') + algorithm]
            representation = model.get('representation', model.get('descriptors'))
            if representation:
                context['representation'] = [representation]
    return context


def artifact_path(directory, role, *, verify=True, write=False, context=None, _defer_index=False):
    """One canonical file per logical role; old paths/schema-1 remain readable."""
    directory, relative = Path(directory), Path(role)
    if relative.is_absolute() or '..' in relative.parts:
        raise ValueError('Papel de artefato deve ser relativo à execução.')
    if relative.name == INDEX:
        return manifest_path(directory)
    if not relative.suffix:
        return directory / relative
    if relative.parent != Path('.'):
        nested_scope = _scope(directory / relative.parent)
        if nested_scope and nested_scope[0] != directory.resolve() and nested_scope[0].is_relative_to(directory.resolve()):
            return artifact_path(directory / relative.parent, relative.name, verify=verify, write=write,
                                 context=context, _defer_index=_defer_index)
    scoped = _scope(directory)
    if scoped is None:
        return _legacy_resolve(directory, role, verify=verify)
    root, index, data = scoped
    logical = ((directory.resolve().relative_to(root) / relative).as_posix())
    # Accept an already resolved canonical basename (e.g. portable pending-dataset manifests).
    physical = directory / relative
    lookup = _lookups(root, data)
    entry = lookup['roles'].get(logical) or lookup['paths'].get(logical)
    if entry is not None:
        target = root / entry['path']
        allowed_root = root.parent if entry.get('reference') else root
        if not target.resolve().is_relative_to(allowed_root):
            raise ValueError('Caminho fora da execução no manifesto.')
        if verify and not write and entry.get('sha256') and target.is_file() and file_digest(target) != entry['sha256']:
            raise ValueError(f'Integridade alterada no artefato: {target}')
        return target
    if logical in lookup['legacy'] or (physical.is_file() and not write):
        return physical
    ctx = _role_context(root, logical, data, context)
    suffix = '.tar.gz' if relative.name.endswith('.tar.gz') else relative.suffix
    stem = relative.name[:-len(suffix)] if suffix else relative.name
    details = '-'.join(filter(None, [
        f"seed{ctx['configuration'].get('seed')}" if ctx['configuration'].get('seed') is not None else '',
        logical.rsplit('/', 1)[0] if '/' in logical else '',
        digest(logical[:-len(suffix)] if suffix else logical)[:10]]))
    content = {'model': 'pipeline', 'metadata': 'metadados'}.get(stem, stem)
    for prefix in ('external_validation_', 'surrogate_'):
        if content.startswith(prefix):
            content = content[len(prefix):]
    if stem.endswith('_test_predictions'):
        content = 'predicoes_teste'
    if 'docking_pending_by_model' in relative.parts or 'docking_pending_by_model' in Path(logical).parts:
        content, details = 'pendentes_modelo', stem[:10] + '-' + digest(logical)[:10]
    if re.fullmatch(r'[0-9a-f]{64}', stem) and suffix == '.npz':
        content, details = 'embeddings_brutos', 'vetor-' + stem[:12]
    if ctx['stage'] == 'cache_descritores':
        content = 'atributos' if suffix == '.csv' else 'metadados_atributos'
    if stem.startswith('trial_'):
        content, details = 'tentativa', stem + '-' + details
    name = filename(**ctx, content=content, details=details, extension=suffix)
    target = directory.resolve() / relative.parent / name
    if write:
        entry = {'role': logical, 'path': target.resolve().relative_to(root).as_posix(),
                 'original_name': relative.name, 'original_role': logical, 'sha256': None,
                 'dataset': members(ctx['dataset']), 'algorithm': members(ctx['algorithm']),
                 'representation': members(ctx['representation']), 'stage': ctx['stage']}
        data['artifacts'].append(entry)
        lookup['roles'][logical] = entry
        lookup['paths'][entry['path']] = entry
        lookup['count'] = len(data['artifacts'])
        data['updated_at'] = now()
        data['state'] = 'active'
        if _defer_index:
            _dirty_indexes.add(str(index))
        else:
            _save_index(index, data)
    return target


def _seal_selected(directory, index, files, *, inputs=(), parent_run_id=None, dry_run=False):
    """Publish the requested cache/sidecar batch without walking unrelated files."""
    data = _scope(directory)[2]
    if dry_run:
        return {**data, 'selected_files': [str(p) for p in files]}
    selected = {}
    for role in dict.fromkeys(str(p) for p in files):
        if Path(role).is_absolute():
            role = Path(role).resolve().relative_to(directory).as_posix()
        path = artifact_path(directory, role, verify=False)
        if not path.is_file():
            continue
        lookup = _lookups(directory, data)
        logical_role = Path(role).as_posix()
        record = lookup['roles'].get(logical_role) or lookup['paths'].get(logical_role)
        owner = _scope(path.parent)
        if record is None and owner and owner[0] != directory:
            link_artifact(directory, logical_role, path)
            record = _lookups(directory, data)['roles'][logical_role]
        if record is None:
            # Old physical inputs stay in place. Recover an already-written canonical
            # vector after a process stopped before committing its in-memory batch.
            logical = Path(role)
            if logical.as_posix() in _lookups(directory, data)['legacy']:
                continue
            target = artifact_path(directory, role, write=True, verify=False, _defer_index=True)
            if target != path:
                path.rename(target)
            path = target
            record = _lookups(directory, data)['roles'].get(logical_role)
        if record is not None:
            selected[record['role']] = (record, path)
    changed = str(index) in _dirty_indexes
    for record, path in selected.values():
        if path.suffix == '.md':
            original = path.read_text(encoding='utf-8')
            rewritten = _markdown_text(path, original)
            if original != rewritten:
                path.write_text(rewritten, encoding='utf-8')
        checksum, size = file_digest(path), path.stat().st_size
        if record.get('sha256') != checksum or record.get('bytes') != size:
            record.update(sha256=checksum, source_sha256=checksum, bytes=size)
            changed = True
    incoming_inputs = list(inputs)
    if incoming_inputs and data['inputs'] != incoming_inputs:
        data['inputs'] = incoming_inputs
        changed = True
    if parent_run_id is not None and data.get('parent_run_id') != parent_run_id:
        data['parent_run_id'] = parent_run_id
        changed = True
    if changed:
        data['state'] = 'active' if any(not a.get('sha256') for a in data['artifacts']) else 'complete'
        data['updated_at'] = now()
        _save_index(index, data)
    return index


def _seal(directory, index, *, inputs=(), parent_run_id=None, dry_run=False):
    scoped = _scope(directory)
    data = scoped[2]
    previous = json.loads(index.read_text(encoding='utf-8'))
    # Audit unregistered generated files in a new scope (e.g. legacy adapter reports).
    child_roots = {p.parent for p in directory.rglob('*__manifesto__*.json') if p.parent != directory}
    known = {r['path'] for r in data['artifacts']}
    legacy = _lookups(directory, data)['legacy']
    pending = []
    for path in sorted(directory.rglob('*')):
        relative = path.relative_to(directory).as_posix()
        if (not path.is_file() or path == index or relative in known or relative in legacy
                or EXPORTS in path.parts or '_provenance' in path.parts or path.suffix in ('.tmp', '.lock')
                or any(parent in child_roots for parent in path.parents)):
            continue
        if dry_run:
            pending.append(relative)
            continue
        target = artifact_path(directory, relative, write=True, verify=False)
        if target != path:
            path.rename(target)
    if dry_run:
        return {**data, 'unregistered_files': pending}
    data = _scope(directory)[2]
    # Resolve links; plain backticked logical role identifiers remain valid documentation.
    mapping = {r['role']: r['path'] for r in data['artifacts']}
    for record in data['artifacts']:
        path = directory / record['path']
        if not path.is_file():
            continue
        if path.suffix == '.md':
            original_text = text = path.read_text(encoding='utf-8')
            for role, actual in sorted(mapping.items(), key=lambda p: -len(p[0])):
                local = posixpath.relpath(actual, path.parent.relative_to(directory).as_posix() or '.')
                text = text.replace('](' + role + ')', '](' + local + ')')
            if text != original_text:
                path.write_text(text, encoding='utf-8')
        checksum = file_digest(path)
        record.update(sha256=checksum, source_sha256=checksum, bytes=path.stat().st_size)
    children = []
    for child in sorted(child_roots):
        child_index = manifest_path(child)
        relative = child_index.relative_to(directory).as_posix()
        checksum = file_digest(child_index)
        context = {k:data[k] for k in ('dataset','algorithm','representation','stage','run_id','configuration')}
        name = filename(**context, content='manifesto_filho', details=child.name[:8] + '-' + checksum[:10], extension='json')
        snapshot = directory / '_provenance' / name
        _export(child_index, snapshot, data=child_index.read_bytes())
        children.append(dict(path=snapshot.relative_to(directory).as_posix(), base=child.relative_to(directory).as_posix(),
                             sha256=checksum, locator=relative))
    data.update(artifacts=sorted([a for a in data['artifacts'] if (directory / a['path']).is_file()], key=lambda a: a['role']), children=children,
                state='complete', updated_at=now(), inputs=list(inputs) or data['inputs'])
    if parent_run_id is not None:
        data['parent_run_id'] = parent_run_id
    if {k:v for k,v in previous.items() if k!='updated_at'} == {k:v for k,v in data.items() if k!='updated_at'}:
        data['updated_at'] = previous['updated_at']
        return index
    _save_index(index, data)
    return index


def artifact_directories(root, role, *, recursive=True):
    root = Path(root)
    pattern = '**/' if recursive else '*/'
    candidates = {p.parent for p in root.glob(pattern + Path(role).name)}
    candidates.update(p.parent for p in root.glob(pattern + '*__manifesto__*.json'))
    candidates.update(p.parent for p in root.glob(pattern + INDEX))
    return sorted(p for p in candidates if EXPORTS not in p.parts and artifact_path(p, role, verify=False).is_file())


def experiment_directories(root):
    return [p for p in artifact_directories(root, 'experiment.json') if 'database_snapshot' not in p.parts]


def cache_vector_path(root, key, identity):
    legacy = Path(root) / (key + '.npz')
    if legacy.is_file():
        return legacy
    existing = artifact_path(root, key + '.npz', verify=False)
    if existing.is_file():
        return existing
    scoped = _scope(root)
    if scoped is None or scoped[0] != Path(root).resolve():
        begin_artifacts(root, dataset='COMPARTILHADA', stage='cache', representation='esm2_vinicius',
                        run_id=digest(identity), configuration=identity)
    return artifact_path(root, key + '.npz', write=True, verify=False, _defer_index=True)


def artifact_record(path):
    path = Path(path).resolve()
    scoped = _scope(path.parent)
    if scoped:
        root, _, data = scoped
        relative = path.relative_to(root).as_posix()
        return _lookups(root, data)['paths'].get(relative)
    return None


def link_artifact(directory, role, target):
    """Reference a related canonical file without duplicating its contents."""
    directory, target = Path(directory).resolve(), Path(target).resolve()
    root, index, data = _scope(directory)
    if not target.is_file() or not target.is_relative_to(root.parent):
        raise ValueError('Referência deve apontar para um artefato existente no mesmo estudo.')
    original = artifact_record(target) or {}
    logical = (directory.relative_to(root) / role).as_posix()
    entry = {'role': logical, 'path': os.path.relpath(target, root).replace('\\', '/'),
             'original_name': role, 'reference': True, 'sha256': file_digest(target),
             **{key: original.get(key, data[key]) for key in ('dataset','algorithm','representation','stage')}}
    data['artifacts'] = [r for r in data['artifacts'] if r['role'] != logical] + [entry]
    _save_index(index, data)
    return target


def esm2_source_signature(path):
    """Normalize ONLY the audited storage seam to its v1 spelling.

    Every other byte still participates in the signature. This preserves old
    scientific contracts across this IO-only edit, not across encoder changes.
    """
    source = Path(path).read_bytes()
    source = source.replace(b'from .artifact_names import cache_vector_path, esm2_source_signature\n', b'')
    source = source.replace(b'esm2_source_signature(Path(__file__))', b'file_digest(Path(__file__))')
    source = source.replace(b"cache_vector_path(root, key, identity)", b"root / f'{key}.npz'")
    return sha256(source).hexdigest()
def _markdown_text(path, text):
    path = Path(path)
    def replace_link(match):
        target = match.group(2)
        raw = target[1:-1] if target.startswith('<') else target
        if raw.startswith(('#','/')) or re.match(r'^[A-Za-z][A-Za-z0-9+.-]*:',raw):
            return match.group(0)
        bare, separator, anchor = raw.partition('#')
        logical = path.parent / bare
        actual = artifact_path(logical.parent, logical.name, verify=False)
        if not actual.is_file():
            return match.group(0)
        rewritten = os.path.relpath(actual,path.parent).replace('\\','/')
        if separator:
            rewritten += '#' + anchor
        if target.startswith('<'):
            rewritten = '<'+rewritten+'>'
        return match.group(1)+rewritten+match.group(3)
    return re.sub(r'(!?\[[^\]]*\]\()(<[^>]*>|[^)\s]+)([^)]*\))',replace_link,text)


def write_markdown(path, text):
    path = Path(path)
    text = _markdown_text(path,text)
    path.write_text(text,encoding='utf-8')
    return path


def audit_artifacts(root):
    """Read-only audit: distinguish canonical outputs, historical files and inputs."""
    root = Path(root).resolve()
    indexes = sorted({*root.rglob('*__manifesto__*.json'), *root.rglob(INDEX)})
    indexes = [p for p in indexes if EXPORTS not in p.parts and '_provenance' not in p.parts]
    known, historical, inputs, problems, contexts = set(), set(), set(), [], []
    for index in indexes:
        document = json.loads(index.read_text(encoding='utf-8'))
        known.add(index.resolve())
        if document.get('schema_version') != 2:
            historical.update(p.resolve() for p in index.parent.rglob('*') if p.is_file())
            continue
        contexts.append(index)
        historical.update((index.parent/p).resolve() for p in document.get('legacy_paths', []))
        for source in document.get('inputs', []):
            if source.get('path'):
                inputs.add(Path(source['path']).resolve())
        for entry in [*document['artifacts'], *document.get('children', [])]:
            path = (index.parent/entry['path']).resolve()
            allowed = index.parent.parent if entry.get('reference') else index.parent
            if not path.is_relative_to(allowed):
                problems.append({'kind':'unsafe_path','manifest':str(index),'path':str(path)})
                continue
            known.add(path)
            if not path.is_file():
                problems.append({'kind':'missing','path':str(path)})
            elif entry.get('sha256') and file_digest(path) != entry['sha256']:
                problems.append({'kind':'hash_mismatch','path':str(path)})
            if path.is_file() and len(path.name.split('__')) != 7:
                problems.append({'kind':'noncanonical_name','path':str(path)})
    files = [p.resolve() for p in root.rglob('*') if p.is_file()]
    temporary = {p for p in files if p.suffix in ('.tmp','.lock') or p.name.endswith(('-wal','-shm','-journal'))}
    operational = {p for p in files if p.name.startswith('COMPARTILHADA__SEM_MODELO__SEM_REPRESENTACAO__')
                   and len(p.name.split('__')) == 7 and p.name.split('__')[3:5] in
                   (['docking','banco'], ['preferencias','protocolo_padrao'])
                   and p.name.split('__')[-1].startswith('operacional-')}
    unresolved = [p for p in files if p not in known | historical | inputs | temporary | operational]
    problems += [{'kind':'unregistered','path':str(p)} for p in unresolved]
    return {'root':str(root),'schema2_manifests':len(contexts),'registered_files':len(known),
            'historical_files':len(historical),'declared_inputs':len(inputs),'temporary_files':len(temporary),
            'operational_files':len(operational), 'files':len(files),'issues':problems,'ok':not problems}
