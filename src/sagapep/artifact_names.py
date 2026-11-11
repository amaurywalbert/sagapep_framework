"""Central names, immutable identified exports and legacy-path resolution.

Scientific files retain their contractual working paths. New executions publish
identified exports and a checked index; old directories require no migration.
"""
from dataclasses import asdict, is_dataclass
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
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


def filename(*, dataset, algorithm, representation, stage, details, run_id, extension,
             configuration=None):
    """Portable bounded names; full composition/configuration belongs in metadata."""
    algorithm = {'SVM': 'SVR'}.get(dimension(algorithm, 'multimodelo'), dimension(algorithm, 'multimodelo'))
    representation = dimension(representation, 'multidescritor')
    representation = {'esm2_vinicius': 'ESM2-8M'}.get(representation, representation)
    identity = {'dataset': members(dataset), 'algorithm': algorithm, 'representation': representation,
                'stage': stage, 'configuration': configuration or {}}
    fields = [component(dimension(dataset, 'multibase'), 18), component(algorithm, 16),
              component(representation, 20), component(stage, 18), component(details, 36),
              component(run_id, 22) + '-' + digest(identity)[:8]]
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
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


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
        os.replace(temporary, destination)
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
                      inputs=(), files=None, parent_run_id=None, dry_run=False):
    directory = Path(directory).resolve()
    if dry_run:
        if not directory.is_dir():
            raise ValueError('Simulação exige um diretório existente.')
    else:
        directory.mkdir(parents=True, exist_ok=True)
    configuration = asdict(configuration) if is_dataclass(configuration) else (configuration or {})
    # Paths and tuples get stable JSON semantics without changing scientific metadata.
    configuration = json.loads(json.dumps(configuration, default=str, allow_nan=False))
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
            raise ValueError(f'Artefato identificado alterado: {target}')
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
                path = directory / role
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
            selected = directory / 'selected_surrogates.csv'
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
