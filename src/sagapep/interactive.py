"""Execução interativa e auditável de experimentos SAGAPEP."""

from __future__ import annotations
from .artifact_names import artifact_path

import math
from pathlib import Path
from typing import Callable

from .ga import GAConfig
from .config import PRIMARY_SETS, ALL_DESCRIPTORS
from .representations import canonical_descriptors, ESM2

# O texto do menu usa SVR, o nome usual do estimador. ``build_model`` aceita
# SVM como alias para manter compatibilidade com configurações existentes.
AVAILABLE_MODELS = ("BR", "RF", "SVR", "MLP")
DESCRIPTOR_OPTIONS = (*ALL_DESCRIPTORS, ESM2)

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
    for feature_set in descriptor_sets:
        canonical_descriptors(feature_set)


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
        output=str((output_dir.parent / 'artifacts'))), output_dir=output_dir, status=status)


def _ask(prompt: str, *, default: str | None = None) -> str:
    from .interactive_context import ask
    return ask(prompt, default=default)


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
    print("\nDescritores: 1=representações individuais (inclui esm2_vinicius), 2=combinações manuais em pares, 3=grade principal de combinações")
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
            for feature_set in selected_sets:
                canonical_descriptors(feature_set)
            if selected_sets and all(1 <= len(pair) <= 2 for pair in selected_sets):
                return selected_sets
        except (IndexError, ValueError):
            pass
        print(f"Seleção inválida. Use números de 1 a {len(DESCRIPTOR_OPTIONS)}; ESM-2 deve ficar isolado.")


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
    from .interactive_context import confirm
    return confirm(prompt, default=default)


def _input_path(value: str) -> Path:
    from .interactive_context import input_path
    return input_path(value)


def _external_path(prompt: str, *, kind: str = 'file', optional: bool = False):
    from .interactive_context import path_choice
    return path_choice(prompt, kind=kind, optional=optional)


def _external_files(*, allow_directories=False) -> list[Path]:
    if allow_directories:
        print('Informe um arquivo ou diretório de docking (.tar.gz, .out, .pdb ou .csv); espaços são preservados.')
        print('Diretórios incluem subpastas; outros formatos e links internos são ignorados. Todos os resultados usarão o protocolo escolhido.')
    else:
        print("Informe um arquivo de docking por vez (.tar.gz, .out, .pdb ou .csv); espaços são preservados.")
    files = []
    while True:
        path = _external_path('Arquivo ou diretório de docking' if allow_directories else 'Arquivo de docking',
                              kind='docking_input' if allow_directories else 'file')
        if allow_directories:
            from .docking_inputs import expand_docking_inputs
            try:
                discovered = expand_docking_inputs([path])
            except (ValueError, OSError) as error:
                print(error)
                continue
            if path.is_dir():
                print(f'Diretório selecionado: {path}; arquivos compatíveis encontrados: {len(discovered)} (incluindo subpastas).')
        else:
            discovered = [path]
        existing = {item.resolve() for item in files}
        new_files = [item for item in discovered if item.resolve() not in existing]
        if not new_files:
            print("Arquivo já adicionado. Informe outro caminho.")
            continue
        files.extend(new_files)
        if not _ask_yes_no('Adicionar outro arquivo ou diretório' if allow_directories else 'Adicionar outro arquivo'):
            return files


def _external_number(prompt: str, *, integer: bool = False, maximum: int | None = None, minimum: int = 1):
    while True:
        value = _ask(prompt)
        if not value:
            return None
        try:
            number = int(value) if integer else float(value.replace(",", "."))
            if (integer and (number < minimum or (maximum is not None and number > maximum))) or not math.isfinite(number):
                raise ValueError
            return number
        except (ValueError, OverflowError):
            constraint = f"inteiro entre 1 e {maximum}" if maximum is not None else "inteiro positivo" if integer else "número finito"
            print(f"{prompt}: informe um {constraint}, ou deixe vazio.")


def _interactive_external_validation():
    from .interactive_workflows import external_menu
    return external_menu()


def _interactive_external_advanced():
    from .interactive_workflows import advanced_validation
    return advanced_validation()


def _interactive_database_validation():
    from .interactive_workflows import database_validation
    return database_validation()


def _interactive_docking_bank():
    from .interactive_docking import bank_menu
    return bank_menu()


def _catalog_ga_arguments(catalog, data_options):
    from .interactive_workflows import catalog_arguments
    return catalog_arguments(catalog, data_options)


def main():
    from .interactive_workflows import main as interactive_main
    return interactive_main()


if __name__ == '__main__':
    main()
