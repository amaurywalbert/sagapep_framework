"""Execução interativa e auditável de experimentos SAGAPEP."""

from __future__ import annotations

from datetime import datetime
from itertools import combinations
from pathlib import Path
from typing import Callable

from .ga import GAConfig
from .config import PRIMARY_DESCRIPTORS, ALL_DESCRIPTORS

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
    return tuple((descriptor,) for descriptor in PRIMARY_DESCRIPTORS) + tuple(
        tuple(pair) for pair in combinations(PRIMARY_DESCRIPTORS, 2)
    )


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
                selected = tuple(dict.fromkeys(DESCRIPTOR_OPTIONS[int(item.strip()) - 1] for item in raw.split(",")))
                if selected:
                    return tuple((descriptor,) for descriptor in selected)
            selected_sets = tuple(
                tuple(dict.fromkeys(DESCRIPTOR_OPTIONS[int(item.strip()) - 1] for item in pair.split(",")))
                for pair in raw.split(";")
            )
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


def main() -> None:
    print("SAGAPEP - executor interativo de experimentos")
    print("1=Pipeline personalizado, 2=Preparar CSV, 3=Treinar, 4=AG com catálogo, 5=Experimento padrão")
    module = _ask("Módulo", default="1")
    if module not in {"1", "2", "3", "4", "5"}:
        raise ValueError("Escolha um módulo de 1 a 5.")
    data_path = Path(_ask("CSV de entrada", default="data/base_uesb.csv"))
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
        catalog = _ask("Catálogo de modelos", default="results/modular/models")
        cli_main(["models", "--catalog", catalog])
        ids = _ask("IDs separados por vírgula (vazio = seleção padrão 2+2)")
        cli_main(["ga", *common, "--catalog", catalog, *(["--model-ids", ids] if ids else [])])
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
