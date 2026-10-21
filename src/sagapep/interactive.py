"""Execução interativa e auditável de experimentos SAGAPEP."""

from __future__ import annotations

from datetime import datetime
import json
import math
from pathlib import Path
from typing import Callable

from .ga import GAConfig
from .config import PRIMARY_SETS, ALL_DESCRIPTORS
from .external_discovery import REQUIRED_ARTIFACTS

# O texto do menu usa SVR, o nome usual do estimador. ``build_model`` aceita
# SVM como alias para manter compatibilidade com configurações existentes.
AVAILABLE_MODELS = ("BR", "RF", "SVR", "MLP")
DESCRIPTOR_OPTIONS = ALL_DESCRIPTORS

GA_PRESETS: dict[str, GAConfig] = {
    "padrao": GAConfig(),
    "demonstracao": GAConfig(population_size=20, tournament_size=3, generations=10),
}


def descriptor_sets_for_all_combinations() -> tuple[tuple[str, ...], ...]:
    """Retorna quatro representações primárias e seus seis híbridos."""
    return PRIMARY_SETS


def _validate_selection(models: tuple[str, ...], descriptor_sets: tuple[tuple[str, ...], ...]) -> None:
    allowed = AVAILABLE_MODELS + ("KNN", "SVM")
    invalid_models = sorted(set(models) - set(allowed))
    if invalid_models:
        raise ValueError(f"Modelos não suportados: {invalid_models}. Use {allowed}.")
    if not models:
        raise ValueError("Selecione ao menos um surrogate.")
    if not descriptor_sets:
        raise ValueError("Selecione ao menos um conjunto de descritores.")
    invalid_descriptors = sorted(
        {descriptor for feature_set in descriptor_sets for descriptor in feature_set}
        - set(DESCRIPTOR_OPTIONS)
    )
    if invalid_descriptors:
        raise ValueError(f"Descritores não suportados: {invalid_descriptors}.")
    if any(not feature_set or len(feature_set) > 2 for feature_set in descriptor_sets):
        raise ValueError("Cada configuração deve usar um ou dois descritores.")


def run_selected_experiments(
    data_path: Path, output_dir: Path, *, models: tuple[str, ...],
    descriptor_sets: tuple[tuple[str, ...], ...], ga_config: GAConfig = GAConfig(),
    runs: int = 10, seed: int = 42, n_splits: int = 10, n_repeats: int = 10,
    status: Callable[[str], None] = print,
) -> dict[str, Path]:
    """Compatibility menu routes to the same reusable modules as the CLI."""
    _validate_selection(models, descriptor_sets)
    from .config import DataConfig, FrameworkConfig, TrainingConfig
    from .workflow import run_pipeline
    return run_pipeline(FrameworkConfig(data=DataConfig(path=str(data_path)),
        training=TrainingConfig(models=models, descriptor_sets=descriptor_sets, seed=seed,
                                n_splits=n_splits, n_repeats=n_repeats),
        ga=ga_config, runs=runs, seed=seed, default_selection=False,
        output=str(output_dir.parent / 'artifacts')), output_dir=output_dir, status=status)


def _ask(prompt: str, *, default: str | None = None) -> str:
    suffix = f" [{default}]" if default is not None else ""
    value = input(f"{prompt}{suffix}: ").strip()
    return value or (default if default is not None else "")


def _ask_int(prompt: str, *, default: int, minimum: int) -> int:
    while True:
        try:
            value = int(_ask(prompt, default=str(default)))
            if value < minimum:
                raise ValueError
            return value
        except ValueError:
            print(f"Informe um inteiro maior ou igual a {minimum}.")


def _ask_rate(prompt: str, *, default: float) -> float:
    while True:
        try:
            value = float(_ask(prompt, default=str(default)).replace(",", "."))
            if not 0.0 <= value <= 1.0:
                raise ValueError
            return value
        except ValueError:
            print("Informe uma taxa entre 0 e 1.")


def _select_models() -> tuple[str, ...]:
    options = AVAILABLE_MODELS + ("KNN",)
    print("\nSurrogates: 1=BR, 2=RF, 3=SVR (SVM polinomial), 4=MLP, 5=KNN, A=todos")
    while True:
        response = _ask("Escolha um ou mais itens separados por vírgula", default="A").upper()
        if response == "A":
            return options
        try:
            indices = [int(item) for item in response.split(",")]
            if any(i < 1 for i in indices):
                raise ValueError
            selected = tuple(dict.fromkeys(options[i - 1] for i in indices))
            if selected:
                return selected
        except (IndexError, ValueError):
            pass
        print("Escolha A ou números entre 1 e 5, separados por vírgula.")


def _select_descriptor_sets() -> tuple[tuple[str, ...], ...]:
    print("\nDescritores: 1=representações individuais, 2=combinações manuais em pares, 3=grade principal de combinações")
    while True:
        choice = _ask("Modo de descritores", default="3")
        if choice == "3":
            return descriptor_sets_for_all_combinations()
        if choice not in {"1", "2"}:
            print("Escolha 1, 2 ou 3.")
            continue
        print("Opções disponíveis:")
        for index, descriptor in enumerate(DESCRIPTOR_OPTIONS, start=1):
            print(f"  {index:>2} = {descriptor}")
        if choice == "1":
            raw = _ask("Número(s) separado(s) por vírgula; cada número vira uma configuração individual")
        else:
            raw = _ask("Par(es) separados por ponto e vírgula (ex.: 1,2; 7,8)")
        try:
            if choice == "1":
                indices = [int(item.strip()) for item in raw.split(",")]
                if any(not 1 <= index <= len(DESCRIPTOR_OPTIONS) for index in indices):
                    raise ValueError
                selected = tuple(dict.fromkeys(DESCRIPTOR_OPTIONS[index - 1] for index in indices))
                if selected:
                    return tuple((descriptor,) for descriptor in selected)
            pairs = [[int(item.strip()) for item in pair.split(",")] for pair in raw.split(";")]
            if any(not 1 <= index <= len(DESCRIPTOR_OPTIONS) for pair in pairs for index in pair):
                raise ValueError
            selected_sets = tuple(tuple(dict.fromkeys(DESCRIPTOR_OPTIONS[index - 1] for index in pair)) for pair in pairs)
            if selected_sets and all(1 <= len(pair) <= 2 for pair in selected_sets):
                return selected_sets
        except (IndexError, ValueError):
            pass
        print("Seleção inválida. Use números de 1 a 12; no modo de pares, use no máximo dois números por grupo.")


def _select_ga_config() -> GAConfig:
    print("\nConfiguração do AG: 1=padrão, 2=demonstração rápida, 3=personalizada")
    while True:
        choice = _ask("Modo do AG", default="1")
        if choice == "1":
            return GA_PRESETS["padrao"]
        if choice == "2":
            return GA_PRESETS["demonstracao"]
        if choice == "3":
            population = _ask_int("Tamanho da população", default=50, minimum=2)
            tournament = _ask_int("Tamanho do torneio", default=3, minimum=2)
            if tournament > population:
                print("O torneio não pode exceder a população.")
                continue
            generations = _ask_int("Número de gerações", default=50, minimum=1)
            min_size = _ask_int("Tamanho mínimo do peptídeo", default=2, minimum=2)
            max_size = _ask_int("Tamanho máximo do peptídeo", default=10, minimum=min_size)
            crossover_rate = _ask_rate("Taxa de cruzamento", default=1.0)
            mutation_rate = _ask_rate("Taxa de mutação", default=0.3)
            return GAConfig(
                population_size=population,
                tournament_size=tournament,
                generations=generations,
                min_peptide_size=min_size,
                max_peptide_size=max_size,
                crossover_rate=crossover_rate,
                mutation_rate=mutation_rate,
            )
        print("Escolha 1, 2 ou 3.")


def _ask_yes_no(prompt: str, *, default: str = "n") -> bool:
    while True:
        answer = _ask(prompt + " (s/n)", default=default).lower()
        if answer in {"s", "sim", "n", "nao", "não"}:
            return answer in {"s", "sim"}
        print("Informe s para sim ou n para não.")


def _input_path(value: str) -> Path:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        value = value[1:-1]
    return Path(value).expanduser()


def _external_path(prompt: str, *, kind: str = "file", optional: bool = False) -> Path | None:
    while True:
        value = _ask(prompt + (" (opcional; vazio = padrão da CLI)" if optional else ""))
        if not value:
            if optional:
                return None
            print("Informe um caminho.")
            continue
        path = _input_path(value)
        try:
            if kind == "output":
                if path.exists() and not path.is_dir():
                    raise ValueError("O caminho de saída existe e não é uma pasta.")
            elif kind == "catalog":
                if not path.is_dir():
                    raise ValueError("Catálogo de modelos não localizado; informe uma pasta existente.")
            elif kind == "experiment":
                if not path.is_dir():
                    raise ValueError("Pasta de experimento inexistente.")
                missing = [name for name in REQUIRED_ARTIFACTS if not (path / name).is_file()]
                if missing:
                    raise ValueError("Pasta de experimento incompatível; arquivos ausentes: " + ", ".join(missing))
            elif not path.is_file():
                raise ValueError("Arquivo não encontrado.")
            if kind in {"protocol", "experiment"}:
                source = path / "experiment.json" if kind == "experiment" else path
                if not isinstance(json.loads(source.read_text(encoding="utf-8")), dict):
                    raise ValueError("O JSON deve conter um objeto.")
            return path
        except (OSError, ValueError) as error:
            print(f"{prompt}: {error} Informe o caminho novamente.")


def _external_files() -> list[Path]:
    print("Informe um arquivo de docking por vez (.tar.gz, .out, .pdb ou .csv); espaços são preservados.")
    files = []
    while True:
        path = _external_path("Arquivo de docking")
        if path.resolve() in {item.resolve() for item in files}:
            print("Arquivo já adicionado. Informe outro caminho.")
            continue
        files.append(path)
        if not _ask_yes_no("Adicionar outro arquivo"):
            return files


def _external_protocol() -> Path | None:
    protocol = _external_path("JSON de protocolo de comparabilidade", kind="protocol", optional=True)
    if protocol is None:
        print("O docking será importado e auditado, mas métricas dependentes da comprovação de comparabilidade com o treinamento permanecerão indefinidas.")
    return protocol


def _external_number(prompt: str, *, integer: bool = False, maximum: int | None = None):
    while True:
        value = _ask(prompt)
        if not value:
            return None
        try:
            number = int(value) if integer else float(value.replace(",", "."))
            if (integer and (number < 1 or (maximum is not None and number > maximum))) or not math.isfinite(number):
                raise ValueError
            return number
        except (ValueError, OverflowError):
            constraint = f"inteiro entre 1 e {maximum}" if maximum is not None else "inteiro positivo" if integer else "número finito"
            print(f"{prompt}: informe um {constraint}, ou deixe vazio.")


def _external_options() -> dict:
    return {
        "mapping": _external_path("Mapeamento externo de sequências (CSV)", optional=True),
        "catalog": _external_path("Catálogo de modelos", kind="catalog", optional=True),
        "expected-poses": _external_number("Quantidade esperada de poses (vazio = não especificada)", integer=True, maximum=100),
        "k": _external_number("K para Precision@K (vazio = 10)", integer=True),
        "relevance-threshold": _external_number("Limiar de relevância (vazio = não especificado)"),
        "output": _external_path("Diretório de saída (padrão: results/external_validations)", kind="output", optional=True),
    }


def _interactive_external_validation() -> None:
    print("\nValidação externa: 1=Somente arquivo do HPEPDOCK (padrão), 2=Configuração avançada, 3=Banco SQLite, 0=Encerrar")
    while True:
        mode = _ask("Modo de validação", default="1")
        if mode == "0":
            return
        if mode == "2":
            return _interactive_external_advanced()
        if mode == "3":
            return _interactive_database_validation()
        if mode == "1":
            break
        print("Escolha 1, 2, 3 ou 0.")
    from .cli import main as cli_main
    from .external_discovery import find_experiments
    from .external_import import import_poses
    while True:
        path = _external_path("Arquivo de retorno do HPEPDOCK (.tar.gz)")
        try:
            print("Buscando experimento por sequências exatas em results...")
            poses, _ = import_poses([path])
            matches = find_experiments(poses, Path("results"))
            if not matches:
                raise ValueError("Nenhum experimento completo corresponde ao retorno. Use o modo avançado para indicar a pasta do experimento ou um mapeamento.")
            if len(matches) == 1:
                experiment = matches[0]
            else:
                print("Há vários experimentos compatíveis. Selecione explicitamente; nenhum será escolhido pela data.")
                for index, match in enumerate(matches, 1):
                    print(f"{index} — {match}")
                while True:
                    choice = _ask("Número do experimento (0 = cancelar)")
                    if choice == "0":
                        return
                    if choice.isdigit() and 1 <= int(choice) <= len(matches):
                        experiment = matches[int(choice) - 1]
                        break
                    print("Informe um dos números exibidos.")
            print(f"Experimento: {experiment}")
            print("Scores, associações e domínio serão apresentados. Métricas comparativas dependem de protocolo documentado, disponível no modo avançado.")
            cli_main(["validate-external", "--experiment", str(experiment), "--files", str(path)])
            return
        except (ValueError, OSError) as error:
            print(f"Validação externa não concluída: {error}")
        except SystemExit as error:
            if error.code in (None, 0):
                return
            print("Validação externa não concluída; veja a causa apresentada pela CLI.")
        while True:
            choice = _ask("1=Outro arquivo, 2=Modo avançado, 0=Encerrar", default="0")
            if choice == "0":
                return
            if choice == "2":
                return _interactive_external_advanced()
            if choice == "1":
                break
            print("Escolha 1, 2 ou 0.")


def _interactive_external_advanced() -> None:
    from .cli import main as cli_main
    experiment = _external_path("Pasta do experimento AG/pipeline", kind="experiment")
    files = _external_files()
    protocol = _external_protocol()
    options = _external_options()
    while True:
        print("\nResumo da validação externa")
        print(f"Experimento: {experiment}")
        for path in files:
            print(f"Arquivo de docking: {path}")
        print(f"Protocolo: {protocol if protocol is not None else 'não informado; métricas comparativas indefinidas'}")
        labels = {"mapping": "Mapeamento", "catalog": "Catálogo", "expected-poses": "Poses esperadas",
                  "k": "K", "relevance-threshold": "Limiar de relevância", "output": "Diretório de saída"}
        defaults = {"mapping": "não informado", "catalog": "pasta models ao lado do experimento (padrão da CLI)",
                    "expected-poses": "não especificadas", "k": 10, "relevance-threshold": "não especificado",
                    "output": "results/external_validations"}
        for key, label in labels.items():
            print(f"{label}: {options[key] if options[key] is not None else defaults[key]}")
        if not _ask_yes_no("Confirmar execução"):
            print("Validação externa cancelada.")
            return
        argv = ["validate-external", "--experiment", str(experiment), "--files", *map(str, files)]
        if protocol is not None:
            argv += ["--protocol", str(protocol)]
        for key, value in options.items():
            if value is not None:
                argv += ["--" + key, str(value)]
        try:
            cli_main(argv)
            return
        except SystemExit as error:
            if error.code in (None, 0):
                return
            print("Validação externa não concluída. A CLI apresentou a causa; corrija os dados ou a configuração antes de tentar novamente.")
        while True:
            print("Corrigir: 1=Experimento, 2=Arquivos de docking, 3=Protocolo, 4=Parâmetros opcionais, 0=Encerrar")
            choice = _ask("Item a corrigir", default="0")
            if choice == "0":
                return
            if choice == "1":
                experiment = _external_path("Pasta do experimento AG/pipeline", kind="experiment")
            elif choice == "2":
                files = _external_files()
            elif choice == "3":
                protocol = _external_protocol()
            elif choice == "4":
                options = _external_options()
            else:
                print("Escolha um item de 0 a 4.")
                continue
            break


def _catalog_ga_arguments(catalog: Path, data_options: dict) -> list[str] | None:
    """Delegate selection to the CLI/catalog; only preview the all-trained mode."""
    print("\nSeleção dos modelos para execução do AG:")
    print("1 - Seleção automática (2 melhores simples + 2 melhores híbridos)")
    print("2 - Selecionar modelos por ID")
    print("3 - Todos os modelos do treinamento compatível")
    while True:
        choice = _ask("Escolha", default="1")
        if choice == "1":
            return []
        if choice == "2":
            while True:
                raw = _ask("IDs dos modelos separados por vírgula")
                ids = list(dict.fromkeys(part.strip() for part in raw.split(",") if part.strip()))
                if ids:
                    return ["--model-ids", ",".join(ids)]
                print("Informe pelo menos um ID de modelo.")
        if choice != "3":
            print("Escolha 1, 2 ou 3.")
            continue
        from .config import DataConfig, FrameworkConfig
        from .data import prepare_data
        from .registry import ModelCatalog
        defaults = FrameworkConfig()
        try:
            # Use exactly the preparation contract used by CLI ga, without extracting features.
            dataset = prepare_data(DataConfig(**data_options), Path(defaults.output) / "datasets", ())
            selected = ModelCatalog(catalog).select(dataset.fingerprint, default=False)
            if not selected:
                raise ValueError("Não há modelos compatíveis selecionados.")
        except (OSError, ValueError, TypeError, KeyError) as error:
            print(f"Não foi possível selecionar todos os modelos: {error}")
            continue
        training_ids = list(dict.fromkeys(str(bundle.metadata["training_id"]) for bundle in selected
                                         if bundle.metadata.get("training_id")))
        print("\nResumo da seleção de todos os modelos")
        print(f"Catálogo: {catalog}")
        print("Critério: todos os modelos do treinamento compatível mais recente; sem limite por RMSE e sem misturar treinamentos.")
        print(f"Quantidade efetiva de modelos selecionados: {len(selected)}")
        print(f"Treinamento: {', '.join(training_ids) if training_ids else 'não disponível'}")
        print(f"Execuções do AG por modelo: {defaults.runs}")
        while True:
            answer = _ask("Executar AG com todos os modelos selecionados? [S/n]").lower()
            if answer in {"", "s", "sim", "n", "nao", "não"}:
                break
            print("Informe s para sim ou n para não.")
        if answer in {"n", "nao", "não"}:
            print("Execução do AG cancelada.")
            return None
        # Reuse the audited dataset so the CLI checks the same data fingerprint.
        return ["--all-trained", "--prepared", str(dataset.directory)]


def _bank_database():
    return _input_path(_ask('Banco SQLite', default='storage/docking_registry.sqlite'))


def _interactive_database_validation():
    from .cli import main as cli_main
    database = _bank_database()
    experiment = _external_path('Pasta do experimento AG/pipeline', kind='experiment')
    protocol = _external_path('JSON do protocolo', kind='protocol')
    output = _input_path(_ask('Raiz de saída', default='results/external_validations'))
    if _ask_yes_no('Confirmar validação usando o banco'):
        cli_main(['validate-external', '--experiment', str(experiment), '--database', str(database),
                  '--protocol', str(protocol), '--output', str(output)])


def _interactive_docking_bank():
    from .cli import main as cli_main
    while True:
        print('\nBanco de peptídeos e docking')
        print('1 - Consultar banco\n2 - Importar resultados HPEPDOCK\n3 - Planejar novas submissões')
        print('4 - Atualizar estado de submissão\n5 - Validar surrogates usando o banco')
        print('6 - Exportar ou realizar backup\n0 - Voltar')
        choice = _ask('Operação', default='0')
        if choice == '0':
            return
        if choice not in {'1', '2', '3', '4', '5', '6'}:
            print('Escolha de 0 a 6.')
            continue
        try:
            if choice == '5':
                _interactive_database_validation()
                continue
            database = _bank_database()
            argv = ['--database', str(database)]
            if choice == '1':
                argv = ['docking-info', *argv]
                for flag, prompt in [('sequence', 'Sequência exata (vazio = todas)'),
                                     ('protocol-id', 'ID do protocolo (vazio = todos)'),
                                     ('target', 'Proteína-alvo (vazio = todas)'),
                                     ('status', 'Estado de submissão (vazio = todos)')]:
                    value = _ask(prompt)
                    if value:
                        argv += ['--' + flag, value]
            elif choice == '2':
                files = _external_files()
                protocol = _external_path('JSON do protocolo', kind='protocol')
                argv = ['docking-import', *argv, '--files', *map(str, files), '--protocol', str(protocol)]
            elif choice == '3':
                experiment = _external_path('Pasta do experimento AG/pipeline', kind='experiment')
                protocol = _external_path('JSON do protocolo', kind='protocol')
                output = _input_path(_ask('Raiz de saída', default='results/docking_plans'))
                argv = ['docking-plan', *argv, '--experiment', str(experiment), '--protocol', str(protocol), '--output', str(output)]
            elif choice == '4':
                action = _ask('1=Registrar envio/planejamento, 2=Atualizar submissão, 3=Selecionar referência', default='2')
                reason = _ask('Justificativa para auditoria')
                if action == '3':
                    eid = _ask_int('ID da avaliação de referência', default=1, minimum=1)
                    argv = ['docking-select-reference', *argv, '--evaluation-id', str(eid), '--reason', reason]
                else:
                    state = _ask('Estado: PLANNED/SUBMITTED/COMPLETED/FAILED/REVIEW_REQUIRED', default='SUBMITTED')
                    job = _ask('Job externo (vazio = não informado)')
                    if action == '1':
                        protocol = _external_path('JSON do protocolo', kind='protocol')
                        sequences = _ask('Sequências exatas separadas por espaço').split()
                        argv = ['docking-submit', *argv, '--protocol', str(protocol), '--sequences', *sequences]
                    elif action == '2':
                        sid = _ask_int('ID da submissão', default=1, minimum=1)
                        argv = ['docking-status', *argv, '--submission-id', str(sid)]
                    else:
                        print('Escolha 1, 2 ou 3.')
                        continue
                    argv += ['--status', state, '--reason', reason]
                    if job:
                        argv += ['--external-job-id', job]
            else:
                action = _ask('1=Backup consistente, 2=Exportar tabelas', default='1')
                if action not in {'1', '2'}:
                    print('Escolha 1 ou 2.')
                    continue
                output = _input_path(_ask('Raiz de saída', default='results/docking_backups'))
                argv = ['docking-backup' if action == '1' else 'docking-export', *argv, '--output', str(output)]
            print('Comando:', argv)
            if choice in {'2', '4', '6'} and not _ask_yes_no('Confirmar operação'):
                print('Operação cancelada.')
                continue
            cli_main(argv)
        except (ValueError, OSError) as error:
            print(f'Operação não concluída: {error}')
        except SystemExit as error:
            if error.code not in (None, 0):
                print('Operação não concluída; confira os parâmetros apresentados pela CLI.')


def main() -> None:
    print("SAGAPEP - executor interativo de experimentos")
    print("1=Pipeline personalizado, 2=Preparar CSV, 3=Treinar, 4=AG com catálogo, 5=Experimento padrão")
    print("6 — Validação externa (HPEPDOCK / CSV)")
    print("7 — Banco de peptídeos e docking")
    while True:
        module = _ask("Módulo", default="1")
        if module == '7':
            _interactive_docking_bank()
            continue
        if module in {"1", "2", "3", "4", "5", "6"}:
            break
        print("Escolha um módulo de 1 a 7.")
    if module == "6":
        _interactive_external_validation()
        return
    data_path = _input_path(_ask("CSV de entrada", default="data/base_uesb.csv"))
    sequence_column = _ask("Coluna de sequência", default="peptide_fasta_sequence")
    target_column = _ask("Coluna-alvo", default="best_docking_score")
    dataset_id = _ask("Identificador da base", default=data_path.stem)
    objective = _ask("Objetivo (minimize/maximize)", default="minimize")
    from .cli import main as cli_main
    common = ["--data", str(data_path), "--sequence-column", sequence_column, "--target-column", target_column,
              "--dataset-id", dataset_id, "--objective", objective]
    if module in {"2", "5"}:
        cli_main(["prepare" if module == "2" else "pipeline", *common])
        return
    if module == "4":
        catalog = _input_path(_ask("Catálogo de modelos", default="results/modular/models"))
        cli_main(["models", "--catalog", str(catalog)])
        selection = _catalog_ga_arguments(catalog, {"path": str(data_path), "sequence_column": sequence_column,
            "target_column": target_column, "dataset_id": dataset_id, "objective": objective})
        if selection is not None:
            cli_main(["ga", *common, "--catalog", str(catalog), *selection])
        return
    models = _select_models()
    descriptor_sets = _select_descriptor_sets()
    if module == "3":
        cli_main(["train", *common, "--algorithms", ",".join(models), "--representations",
                  ";".join("+".join(ds) for ds in descriptor_sets)])
        return
    ga_config = _select_ga_config()
    runs = _ask_int("Execuções do AG por configuração", default=10, minimum=1)
    seed = _ask_int("Semente aleatória", default=42, minimum=0)
    default_name = datetime.now().strftime("experiment_%Y%m%d_%H%M%S")
    output_name = _ask("Nome da pasta de resultados", default=default_name)
    output_dir = Path("results") / "interactive" / output_name
    try:
        from .config import DataConfig, FrameworkConfig, TrainingConfig
        from .workflow import run_pipeline
        outputs = run_pipeline(FrameworkConfig(data=DataConfig(path=str(data_path), dataset_id=dataset_id,
            sequence_column=sequence_column, target_column=target_column, objective=objective),
            training=TrainingConfig(models=models, descriptor_sets=descriptor_sets, seed=seed),
            ga=ga_config, runs=runs, seed=seed, default_selection=False), output_dir=output_dir)
    except FileExistsError:
        print(f"A pasta já existe: {output_dir}. Escolha outro nome para preservar a auditoria.")
        raise SystemExit(2) from None
    print(f"\nConcluído. Relatório: {outputs['report']}")


if __name__ == "__main__":
    main()
