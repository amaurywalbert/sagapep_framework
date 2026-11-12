"""Command-line interfaces for each module and the complete pipeline."""
from __future__ import annotations
from .artifact_names import artifact_path

import argparse
from dataclasses import replace
import json
from pathlib import Path
import sys
import sqlite3

from .artifacts import identifier
from .artifact_names import begin_artifacts
from ._version import __version__
from .config import ALL_DESCRIPTORS, FrameworkConfig
from .data import PreparedDataset, prepare_data
from .representations import canonical_descriptors
from .optimization import optimize
from .registry import ModelCatalog
from .training import train_models
from .workflow import run_pipeline


def main(argv: list[str] | None = None) -> None:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0].startswith("--") and argv[0] not in {"--help", "--version"}:
        legacy_main(argv)
        return
    parser = argparse.ArgumentParser(description="SAGAPEP: prepare -> train -> ga, ou pipeline completo.")
    parser.add_argument("--version", action="version", version=f"SAGAPEP {__version__}")
    commands = parser.add_subparsers(dest="module")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--config", type=Path, help="Configuração JSON centralizada.")
    common.add_argument("--output", type=Path, help="Raiz de artefatos; experimentos recebem pastas únicas.")
    common.add_argument("--data", type=Path)
    common.add_argument("--dataset-id")
    common.add_argument("--sequence-column")
    common.add_argument("--target-column")
    common.add_argument("--objective", choices=("minimize", "maximize"))
    common.add_argument("--invalid-policy", choices=("drop", "error"))
    common.add_argument("--conflict-policy", choices=("drop", "error"))
    common.add_argument('--allow-singletons', action='store_true', default=None,
                        help='Aceitar sequências unitárias; AAC normal e pares com política zero_vector.')
    common.add_argument("--seed", type=int)
    common.add_argument("--prepared", type=Path, help="Pasta dataset produzida por prepare.")
    common.add_argument("--catalog", type=Path, help="Padrão: OUTPUT/models.")
    common.add_argument('--esm-device', choices=('cpu', 'auto', 'cuda'), help='Dispositivo ESM-2 (padrão cpu); cuda:N via JSON/API.')
    common.add_argument('--esm-batch-size', type=int)
    common.add_argument('--esm-cache-dir', help='Cache persistente de embeddings brutos.')
    common.add_argument('--esm-model-cache-dir', help='Cache dos pesos/tokenizer Hugging Face.')
    common.add_argument('--esm-local-files-only', action=argparse.BooleanOptionalAction, default=None)
    for module in ("prepare", "train", "models", "ga", "pipeline"):
        command = commands.add_parser(module, parents=[common])
        if module == 'models':
            command.add_argument('--diagnose', action='store_true', help='Diagnosticar compatibilidade com a base e o Python ativos.')
            command.add_argument('--verify-models', action='store_true', help='Com --diagnose: conferir hashes, carregar bundles compatíveis com o runtime e testar inferência.')
        if module == 'ga':
            command.add_argument('--training-id', help='Restringir a seleção a um único treinamento compatível; combine com --all-trained para todos.')
        if module == 'prepare':
            command.add_argument('--id-column', help='Identificador original (ESM-2); autodetecta sequence_id/peptide_id/id/identifier.')
        if module in {"prepare", "train", "pipeline"}:
            command.add_argument("--representations", help='Representações: "AAC;AAL+CKSAAGP:1;esm2_vinicius". ESM-2 sempre isolado.')
        if module in {"train", "pipeline"}:
            command.add_argument('--training-profile', choices=('historical', 'vinicius_random_search'))
            command.add_argument('--search-seconds', type=float, help='Orçamento flexível por base/representação/regressor.')
            command.add_argument('--search-threads', type=int)
            for seed_name in ('split', 'cv', 'sampling', 'estimator'):
                command.add_argument('--' + seed_name + '-seed', type=int)
            command.add_argument("--algorithms", help="BR,RF,KNN,SVM,MLP separados por vírgula.")
            command.add_argument("--hyperparameters", help='JSON por algoritmo, ex.: {"RF":{"n_estimators":50}}')
            command.add_argument("--cv-splits", type=int)
            command.add_argument("--cv-repeats", type=int)
            command.add_argument("--test-fraction", type=float)
            command.add_argument('--paired-representation-seeds', action='store_true', default=None,
                                 help='Comparação opt-in: mesmas seeds por algoritmo/execução entre representações.')
        if module in {"ga", "pipeline"}:
            command.add_argument("--model-ids", help="IDs persistidos separados por vírgula.")
            command.add_argument("--all-trained", action="store_true", help="Executa todos do treinamento; desativa seleção padrão 2+2.")
            command.add_argument("--runs", type=int)
            for field in ("population_size", "tournament_size", "generations", "min_peptide_size", "max_peptide_size", "elitism", "patience"):
                command.add_argument("--" + field.replace("_", "-"), type=int)
            for field in ("crossover_rate", "mutation_rate", "min_delta", "target_fitness"):
                command.add_argument("--" + field.replace("_", "-"), type=float)
    commands.add_parser("interactive", help="Menu de terminal com acesso aos módulos.")
    artifact_command = commands.add_parser('artifacts', help='Simular nomes/manifesto; --apply adiciona exportações identificadas sem renomear os originais.')
    artifact_command.add_argument('--directory', type=Path, required=True)
    artifact_command.add_argument('--dataset', required=True, help='Uma ou mais bases separadas por vírgula.')
    artifact_command.add_argument('--algorithm', default='sem_modelo')
    artifact_command.add_argument('--representation', default='sem_representacao')
    artifact_command.add_argument('--stage', default='analise')
    artifact_command.add_argument('--run-id')
    artifact_command.add_argument('--configuration', type=Path, help='JSON com parâmetros/composição exata da análise.')
    artifact_command.add_argument('--apply', action='store_true', help='Publicar índice e nomes identificados; omitir faz somente simulação.')
    artifact_command.add_argument('--audit', action='store_true', help='Auditar nomes, papéis e hashes, sem modificar arquivos.')
    external = commands.add_parser("validate-external", help="Comparar previsões congeladas com docking externo.")
    external.add_argument("--experiment", type=Path, help="Opcional: identificado por sequências exatas quando omitido.")
    external.add_argument("--search-root", type=Path, default=Path("results"), help="Raiz da busca de experimentos (padrão: results).")
    source = external.add_mutually_exclusive_group(required=True)
    source.add_argument("--files", type=Path, nargs="+")
    source.add_argument("--database", type=Path, help="SQLite como fonte alternativa; exige experimento e protocolo.")
    external.add_argument("--mapping", type=Path)
    external.add_argument("--protocol", type=Path, help="JSON com proveniência e declaração de comparabilidade.")
    external.add_argument("--catalog", type=Path)
    external.add_argument("--output", type=Path, default=Path("results/external_validations"))
    external.add_argument("--expected-poses", type=int)
    external.add_argument("--k", type=int, default=10)
    external.add_argument("--relevance-threshold", type=float)
    external.add_argument("--analysis-mode", choices=("strict", "exploratory"), default="strict",
                          help="Strict preserva a baseline; exploratory calcula diferenças numéricas sem certificar comparabilidade.")
    from .docking_cli import add_commands
    add_commands(commands)
    from .dataset_cli import add_commands as add_dataset_commands
    add_dataset_commands(commands)
    args = parser.parse_args(argv or ["pipeline"])
    if args.module == "interactive":
        from .interactive import main as interactive_main
        interactive_main()
        return
    try:
        if args.module == 'artifacts':
            if args.audit:
                from .artifact_names import audit_artifacts
                audit = audit_artifacts(args.directory)
                print(json.dumps(audit, ensure_ascii=False, indent=2))
                if not audit['ok']:
                    parser.exit(1)
                return
            from .artifact_names import publish_artifacts
            configuration = json.loads(args.configuration.read_text(encoding='utf-8')) if args.configuration else {}
            result = publish_artifacts(args.directory, dataset=args.dataset.split(','),
                algorithm=args.algorithm.split(','), representation=args.representation.split(','), stage=args.stage,
                run_id=args.run_id, configuration=configuration, dry_run=not args.apply)
            print(json.dumps(result, ensure_ascii=False, indent=2) if isinstance(result, dict) else f'Manifesto: {result}')
            return
        if args.module.startswith('dataset-'):
            from .dataset_cli import execute
            execute(args)
            return
        if args.module.startswith("docking-"):
            from .docking_cli import execute
            execute(args)
            return
        if args.module == "validate-external":
            from .external_validation import validate_external
            result = validate_external(args.experiment, args.files, args.output,
                catalog=ModelCatalog(args.catalog) if args.catalog else None,
                mapping_path=args.mapping, protocol_path=args.protocol, expected_poses=args.expected_poses,
                k=args.k, relevance_threshold=args.relevance_threshold, search_root=args.search_root,
                analysis_mode=args.analysis_mode,
                **({'database': args.database} if args.database is not None else {}))
            print(f"Pasta de resultados: {result['output_dir']}")
            print(f"Relatório: {result['report']}")
            return
        config = FrameworkConfig.load(args.config) if args.config else FrameworkConfig()
        configured_root = Path(config.output)
        root = args.output or Path(config.output)
        data_updates = {field: getattr(args, field) for field in ("dataset_id", "sequence_column", "target_column", "objective", "invalid_policy", "conflict_policy", "allow_singletons") if getattr(args, field) is not None}
        if args.data:
            data_updates["path"] = str(args.data)
            if args.dataset_id is None:
                from .dataset_builder import ready_source
                managed = ready_source(args.data)
                data_updates["dataset_id"] = managed['dataset_id'] if managed else args.data.stem
        training_updates = {}
        if getattr(args, 'training_profile', None) is not None:
            training_updates['profile'] = args.training_profile
            if args.training_profile != config.training.profile:
                training_updates['test_fraction'] = .1 if args.training_profile == 'vinicius_random_search' else 0.
        for field in ('search_seconds', 'search_threads', 'split_seed', 'cv_seed', 'sampling_seed', 'estimator_seed'):
            if getattr(args, field, None) is not None:
                training_updates[field] = getattr(args, field)
        esm2_options = dict(config.training.esm2_options)
        for field in ('device', 'batch_size', 'cache_dir', 'model_cache_dir', 'local_files_only'):
            value = getattr(args, 'esm_' + field)
            if value is not None:
                esm2_options[field] = value
        if esm2_options:
            training_updates['esm2_options'] = esm2_options
        if getattr(args, "representations", None):
            training_updates["descriptor_sets"] = tuple(canonical_descriptors(part.split("+")) for part in args.representations.split(";"))
        if getattr(args, "algorithms", None):
            training_updates["models"] = tuple(a.strip().upper() for a in args.algorithms.split(","))
            training_updates["hyperparameters"] = {k: v for k, v in config.training.hyperparameters.items()
                                                    if k in training_updates["models"]}
        if getattr(args, "hyperparameters", None):
            training_updates["hyperparameters"] = json.loads(args.hyperparameters)
        if getattr(args, 'paired_representation_seeds', None) is not None:
            training_updates['paired_representation_seeds'] = args.paired_representation_seeds
        for flag, field in (("cv_splits", "n_splits"), ("cv_repeats", "n_repeats"), ("test_fraction", "test_fraction")):
            if getattr(args, flag, None) is not None:
                training_updates[field] = getattr(args, flag)
        if args.seed is not None:
            training_updates["seed"] = args.seed
        config = replace(config, output=str(root), data=replace(config.data, **data_updates), training=replace(config.training, **training_updates),
                         seed=args.seed if args.seed is not None else config.seed)
        catalog = ModelCatalog(args.catalog or (configured_root if args.module == 'models' and args.diagnose else root) / "models")
        if args.module == "models":
            if args.diagnose:
                from tempfile import TemporaryDirectory
                with TemporaryDirectory() as tmp:
                    dataset = PreparedDataset.load(args.prepared) if args.prepared else prepare_data(config.data, Path(tmp), ())
                    if args.prepared:
                        for field, value in data_updates.items():
                            if field != 'path' and getattr(dataset.config, field) != value:
                                raise ValueError(f'--prepared diverge de {field}; use a base correspondente.')
                    report = catalog.diagnose(dataset.fingerprint, dataset=dataset, verify=args.verify_models)
                if args.output:
                    from .artifacts import new_experiment, write_json
                    destination = new_experiment(args.output, 'model_diagnosis')
                    begin_artifacts(destination, dataset=config.data.dataset_id, stage='diagnostico', run_id=destination.name)
                    write_json(artifact_path(destination, 'diagnosis.json', write=True, verify=False), report)
                    from .artifact_names import publish_artifacts
                    publish_artifacts(destination, dataset=config.data.dataset_id, stage='diagnostico',
                        run_id=destination.name, configuration=report)
                    print(f"Diagnóstico: {artifact_path(destination, 'diagnosis.json', write=True, verify=False)}")
                print(json.dumps(report, ensure_ascii=False, indent=2))
                return
            if args.verify_models:
                parser.error('--verify-models exige --diagnose.')
            frame = catalog.table()
            print(frame.to_string(index=False) if len(frame) else "Nenhum modelo persistido neste catálogo.")
            return
        if args.module in {"ga", "pipeline"}:
            ga_updates = {field: getattr(args, field) for field in config.ga.__dataclass_fields__
                          if field != "objective" and getattr(args, field, None) is not None}
            config = replace(config, ga=replace(config.ga, **ga_updates), runs=args.runs if args.runs is not None else config.runs,
                model_ids=tuple(args.model_ids.split(",")) if args.model_ids else config.model_ids,
                default_selection=False if args.all_trained else config.default_selection)
        if args.module == "pipeline":
            if args.prepared or args.catalog:
                parser.error("pipeline usa OUTPUT/models e prepara a entrada; --prepared/--catalog são para módulos independentes.")
            result = run_pipeline(config)
        else:
            sets = (tuple((d,) for d in ALL_DESCRIPTORS)
                    if args.module == "prepare" and not args.representations and not args.config else config.training.descriptor_sets)
            from .representations import is_esm2
            if args.module == 'prepare' and not args.prepared and len(sets) == 1 and is_esm2(sets[0]):
                from .embedding_preparation import prepare_embeddings
                prepare_embeddings(config.data, root, esm2_options=esm2_options, id_column=args.id_column)
                return
            defer_features = args.module == 'train' and config.training.profile == 'vinicius_random_search'
            dataset = PreparedDataset.load(args.prepared) if args.prepared else prepare_data(config.data, (root / "datasets"), sets if args.module != "ga" and not defer_features else (),
                **({'esm2_options': esm2_options} if esm2_options else {}))
            if (getattr(dataset, 'embedding_preparation', None) and args.module in {'prepare', 'train'}
                    and not args.config and not args.representations):
                sets = (('esm2_vinicius',),)
                config = replace(config, training=replace(config.training, descriptor_sets=sets))
            if args.prepared:
                for field, value in data_updates.items():
                    if field != "path" and getattr(dataset.config, field) != value:
                        raise ValueError(f"--prepared diverge de {field}; prepare outra base para alterar esta configuração.")
            if args.module == "prepare":
                for descriptors in sets:
                    from .representations import is_esm2
                    if is_esm2(descriptors):
                        dataset.features(descriptors, esm2_options=esm2_options)
                    else:
                        dataset.features(descriptors)
                print(f"Dados preparados (cache reutilizável): {dataset.directory}")
                return
            if args.module == "train":
                result = train_models(dataset, config.training, catalog, root)
            else:
                result = optimize(dataset, catalog, root, model_ids=config.model_ids, default_selection=config.default_selection,
                                  ga_config=config.ga, runs=config.runs, seed=config.seed,
                                  **({'esm2_options': esm2_options} if esm2_options else {}),
                                  **({'training_id': args.training_id} if args.training_id is not None else {}))
        print(f"Relatório: {result['report']}")
    except (ValueError, OSError, TypeError, KeyError, sqlite3.Error) as error:
        parser.exit(2, f"SAGAPEP: {error}\n")


def legacy_main(argv: list[str]) -> None:
    """Keep previous flags while protecting existing result directories."""
    from .experiment import run_reproduction
    from .ga import GAConfig
    parser = argparse.ArgumentParser(description="Compatibilidade SAGAPEP; veja também python -m sagapep --help")
    parser.add_argument("--data", type=Path, default=Path("data/base_uesb.csv"))
    parser.add_argument("--output", type=Path, default=Path("results/reproduction"))
    parser.add_argument("--runs", type=int, default=10)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--skip-cv", action="store_true")
    parser.add_argument("--generations", type=int, default=50)
    args = parser.parse_args(argv)
    if args.runs < 1 or args.generations < 1:
        parser.error("--runs e --generations devem ser positivos.")
    result = run_reproduction(args.data, args.output / identifier("reproduction"), runs=args.runs, seed=args.seed,
                              include_cv=not args.skip_cv, ga_config=GAConfig(generations=args.generations))
    print(f"Relatório: {result['report']}")
