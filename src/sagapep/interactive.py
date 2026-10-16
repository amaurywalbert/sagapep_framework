"""Execução interativa e auditável de experimentos SAGAPEP."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

from .experiment import (
    SEQUENCE_COLUMN,
    TARGET_COLUMN,
    DomainConstrainedPredictor,
    _feature_set_label,
    audit_data,
    deduplicate_candidates,
    deduplicate_descriptor_equivalents,
    load_data,
    unique_peptide_ranking,
    validate_stored_descriptors,
)
from .descriptors import transform_sequences
from .figures import create_experiment_figures
from .ga import GAConfig, GeneticAlgorithm
from .surrogates import SurrogateConfig, configuration_seed, fit_surrogate, repeated_cv

# O texto do menu usa SVR, o nome usual do estimador. ``build_model`` aceita
# SVM como alias para manter compatibilidade com configurações existentes.
AVAILABLE_MODELS = ("BR", "RF", "SVR", "MLP")
PRIMARY_DESCRIPTORS = ("AAC", "AAL", "CKSNAP:5", "CKSAAGP:1")
DESCRIPTOR_OPTIONS = (
    "AAC",
    "AAL",
    "CKSNAP:1",
    "CKSNAP:2",
    "CKSNAP:3",
    "CKSNAP:4",
    "CKSNAP:5",
    "CKSAAGP:1",
    "CKSAAGP:2",
    "CKSAAGP:3",
    "CKSAAGP:4",
    "CKSAAGP:5",
)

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
    invalid_models = sorted(set(models) - set(AVAILABLE_MODELS))
    if invalid_models:
        raise ValueError(f"Modelos não suportados: {invalid_models}. Use {AVAILABLE_MODELS}.")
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


def _configurations(
    models: tuple[str, ...], descriptor_sets: tuple[tuple[str, ...], ...]
) -> tuple[SurrogateConfig, ...]:
    return tuple(
        SurrogateConfig(
            name=f"{model}_{_feature_set_label(descriptors).replace('+', '_')}",
            model=model,
            descriptors=descriptors,
        )
        for descriptors in descriptor_sets
        for model in models
    )


def _empty_or_concat(frames: list[pd.DataFrame]) -> pd.DataFrame:
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def _write_report(
    output_dir: Path,
    summary: pd.DataFrame,
    runs: pd.DataFrame,
    candidates: pd.DataFrame,
    applicability_domain: pd.DataFrame,
    metadata: dict[str, object],
) -> Path:
    """Grava um relatório legível, mantendo o CSV como fonte auditável."""
    best_candidates = candidates.sort_values("predicted_score", kind="stable").head(10)
    ga_config = pd.DataFrame([
        ("População", metadata["ga_population_size"]),
        ("Torneio", metadata["ga_tournament_size"]),
        ("Gerações", metadata["ga_generations"]),
        ("Cruzamento", metadata["ga_crossover_rate"]),
        ("Mutação", metadata["ga_mutation_rate"]),
        ("Comprimento do peptídeo", f"{metadata['ga_min_peptide_size']}–{metadata['ga_max_peptide_size']}"),
    ], columns=["Parâmetro", "Valor"])
    execution_summary = pd.DataFrame([
        ("Dados", metadata["data_path"]),
        ("Modelos", metadata["models"]),
        ("Representações", metadata["descriptor_sets"]),
        ("Configurações avaliadas", metadata["configurations"]),
        ("Semente base", metadata["seed"]),
        ("Validação cruzada", f"{metadata['cv_repeats']} × {metadata['cv_splits']} ({int(metadata['cv_repeats']) * int(metadata['cv_splits'])} dobras/configuração)"),
        ("Execuções do AG/configuração", metadata["ga_runs_per_configuration"]),
    ], columns=["Item", "Valor"])
    data_summary = pd.DataFrame([
        ("Linhas / sequências únicas", f"{metadata['n_rows']} / {metadata['n_unique_sequences']}"),
        ("Comprimento (mín–máx; média)", f"{metadata['min_length']}–{metadata['max_length']}; {float(metadata['mean_length']):.2f}"),
        ("Melhor docking observado", f"{float(metadata['best_observed_docking_score']):.3f} kcal/mol"),
        ("Duplicatas na entrada", metadata["duplicate_sequences"]),
    ], columns=["Base", "Valor"])
    cv_table = summary[["rank_rmse", "config", "rmse_mean", "rmse_std", "mae_mean", "r2_mean"]].copy()
    cv_table["RMSE (média ± dp)"] = cv_table.apply(
        lambda row: f"{row.rmse_mean:.3f} ± {row.rmse_std:.3f}", axis=1
    )
    cv_table = cv_table[["rank_rmse", "config", "RMSE (média ± dp)", "mae_mean", "r2_mean"]].rename(
        columns={"rank_rmse": "#", "config": "Configuração", "mae_mean": "MAE médio", "r2_mean": "R² médio"}
    )
    ga_summary = runs.groupby(["config", "model", "descriptors"], as_index=False).agg(
        melhor_score_previsto=("predicted_score", "min"),
        score_medio_das_execucoes=("predicted_score", "mean"),
        sequencias_vencedoras_distintas=("best_peptide", "nunique"),
    ).sort_values("melhor_score_previsto", kind="stable")
    candidate_summary = pd.DataFrame([
        ("Sequências únicas no ranking global", len(candidates)),
        ("Candidatos já presentes no treino", int(candidates.seen_in_training.sum())),
        ("Candidatos exigindo docking externo", int(candidates.requires_external_docking.sum())),
    ], columns=["Indicador", "Valor"])
    lines = [
        "# Relatório de experimento SAGAPEP",
        "",
        "## Sumário da configuração",
        "",
        execution_summary.to_markdown(index=False),
        "",
        "### Algoritmo genético",
        "",
        ga_config.to_markdown(index=False),
        "",
        "### Base de treinamento",
        "",
        data_summary.to_markdown(index=False),
        "",
        "A semente de cada modelo e de cada execução do AG é derivada da semente base e da assinatura da configuração. Assim, uma mesma configuração com os mesmos parâmetros produz a mesma trajetória tanto no modo interativo quanto na execução integral.",
        "",
        "## Qualidade preditiva (validação cruzada)",
        "",
        cv_table.round({"MAE médio": 3, "R² médio": 3}).to_markdown(index=False),
        "",
        "RMSE e MAE menores indicam menor erro médio; R² mais alto indica maior proporção de variação explicada. Essas métricas são calculadas fora da dobra e não validam os candidatos gerados pelo AG.",
        "",
        "## Resultado do algoritmo genético",
        "",
        ga_summary.round(3).to_markdown(index=False),
        "",
        "### Domínio de aplicabilidade",
        "",
        applicability_domain[[
            "config", "nearest_feature_distance_threshold", "evaluated_by_ga",
            "accepted_by_domain", "rejected_by_domain", "acceptance_rate",
        ]].round(3).to_markdown(index=False),
        "",
        "O AG usa a previsão como aptidão apenas quando o candidato está até o percentil 95 das distâncias entre vizinhos do treino no espaço de descritores normalizado. Fora desse domínio, a aptidão é penalizada e o candidato não é listado; isso evita otimizar extrapolações do surrogate.",
        "",
        "## Candidatos priorizados (sem duplicatas)",
        "",
        candidate_summary.to_markdown(index=False),
        "",
        best_candidates[
            [
                "config",
                "peptide",
                "length",
                "predicted_score",
                "seen_in_training",
                "distance_percentile_vs_training",
                "descriptor_profile_sequences",
                "runs_found_total",
            ]
        ].round(4).to_markdown(index=False),
        "",
        "Cada sequência aparece uma única vez nesta tabela, escolhida pela menor previsão entre as configurações. Sequências que produzem o mesmo vetor de atributos para um surrogate também são condensadas; `descriptor_profile_sequences` mostra o número de aliases condensados. `runs_found_total` indica em quantas execuções a sequência reapareceu; não representa validação experimental.",
        "Os scores são previsões do surrogate e exigem docking externo antes de qualquer conclusão biológica. O ranking contém somente candidatos no domínio de aplicabilidade; a distância ainda não é uma incerteza calibrada.",
        "Para o MLP, `mlp_max_iter_reached_folds` informa em quantas dobras o otimizador atingiu "
        "o limite de 300 épocas antes do critério interno de convergência. Isso é "
        "registrado como aviso de auditoria, não como erro nem como descarte das previsões.",
        "",
        "## Figuras da execução",
        "",
        "A pasta `figures/` contém as Figuras 08, 15, 16 e 17: distribuição do treino, convergência do AG, comparação entre treino e candidatos, e ranking dos melhores scores. As figuras 15–17 usam até quatro configurações de menor RMSE entre as selecionadas neste experimento.",
        "",
        "Arquivos CSV: configuration_manifest.csv, configuration_details.csv, surrogate_cv_summary.csv, surrogate_cv_folds.csv, "
        "surrogate_cv_predictions.csv, ga_runs.csv, ga_history.csv, ga_candidates.csv, experiment_ranking.csv e figures/figure_manifest.csv.",
    ]
    report = output_dir / "experiment_report.md"
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report


def _write_csv_ranking(output_dir: Path, summary: pd.DataFrame, runs: pd.DataFrame) -> Path:
    """Salva o ranking de configurações sem repetir sequências candidatas."""
    group_columns = ["config", "model", "descriptors"]
    ga_summary = runs.groupby(group_columns, as_index=False).agg(
        ga_best_predicted_score=("predicted_score", "min"),
        ga_mean_best_predicted_score=("predicted_score", "mean"),
    )
    ranking = summary.merge(ga_summary, on=group_columns, how="left")
    path = output_dir / "experiment_ranking.csv"
    ranking.to_csv(path, index=False)
    return path


def _print_console_report(summary: pd.DataFrame, runs: pd.DataFrame, output_dir: Path) -> None:
    display_columns = [
        "rank_rmse",
        "model",
        "descriptors",
        "rmse_mean",
        "rmse_std",
        "mae_mean",
        "r2_mean",
        "mlp_max_iter_reached_folds",
    ]
    print("\n=== RELATÓRIO: surrogates ordenados por menor RMSE ===")
    print(summary[display_columns].to_string(index=False, float_format=lambda value: f"{value:.4f}"))
    print("\n=== Melhores candidatos únicos do AG (score previsto menor é melhor) ===")
    print(
        runs.sort_values("predicted_score", kind="stable").drop_duplicates("best_peptide")[
            ["config", "run", "best_peptide", "predicted_score", "length"]
        ].to_string(index=False, float_format=lambda value: f"{value:.4f}")
    )
    print(f"\nAuditoria salva em: {output_dir}")


def run_selected_experiments(
    data_path: Path,
    output_dir: Path,
    *,
    models: tuple[str, ...],
    descriptor_sets: tuple[tuple[str, ...], ...],
    ga_config: GAConfig = GAConfig(),
    runs: int = 10,
    seed: int = 42,
    n_splits: int = 10,
    n_repeats: int = 10,
    status: Callable[[str], None] = print,
) -> dict[str, Path]:
    """Avalia e busca as combinações selecionadas, com CV e CSVs auditáveis.

    A validação cruzada é executada antes do AG para que o relatório exibido no
    término sempre possa ordenar as configurações pelo RMSE observado.
    """
    _validate_selection(models, descriptor_sets)
    if runs < 1 or n_splits < 2 or n_repeats < 1:
        raise ValueError("runs, n_splits e n_repeats devem ser positivos; n_splits deve ser ao menos 2.")
    output_dir.mkdir(parents=True, exist_ok=False)
    data = load_data(data_path)
    if len(data) < n_splits:
        raise ValueError("A base possui menos sequências que o número de partições da CV.")
    configurations = _configurations(models, descriptor_sets)
    feature_cache: dict[tuple[str, ...], np.ndarray] = {}
    y = data[TARGET_COLUMN].to_numpy(float)
    audit = audit_data(data)
    metadata: dict[str, object] = {
        "executed_at_utc": datetime.now(timezone.utc).isoformat(),
        "data_path": str(data_path),
        "models": "+".join(models),
        "descriptor_sets": " | ".join(_feature_set_label(item) for item in descriptor_sets),
        "configurations": len(configurations),
        "ga_runs_per_configuration": runs,
        "cv_splits": n_splits,
        "cv_repeats": n_repeats,
        "seed": seed,
        **{f"ga_{key}": value for key, value in asdict(ga_config).items()},
        **audit,
    }
    pd.DataFrame([metadata]).to_csv(output_dir / "configuration_manifest.csv", index=False)
    configuration_details = pd.DataFrame([
        {
            "config": config.name,
            "model": config.model,
            "descriptors": _feature_set_label(config.descriptors),
            "model_training_seed": configuration_seed(seed, config, purpose="model"),
            "ga_run_1_seed": configuration_seed(seed, config, purpose="ga", run=1),
        }
        for config in configurations
    ])
    configuration_details.to_csv(output_dir / "configuration_details.csv", index=False)
    validate_stored_descriptors(data, data_path.parent / "processed").to_csv(
        output_dir / "descriptor_validation.csv", index=False
    )

    summaries: list[dict[str, object]] = []
    folds_frames: list[pd.DataFrame] = []
    prediction_frames: list[pd.DataFrame] = []
    for number, config in enumerate(configurations, start=1):
        status(f"[{number}/{len(configurations)}] CV: {config.name}")
        X = feature_cache.setdefault(
            config.descriptors, transform_sequences(data[SEQUENCE_COLUMN], config.descriptors)
        )
        folds, predictions = repeated_cv(
            X,
            y,
            config,
            random_state=seed,
            n_splits=n_splits,
            n_repeats=n_repeats,
            verbose=False,
            progress=lambda completed, total, number=number, config=config: (
                status(
                    f"[{number}/{len(configurations)}] CV: {config.name} — "
                    f"{completed}/{total} ({completed * 100 // total}%)"
                )
                if completed == 1 or completed == total or completed % max(1, total // 20) == 0
                else None
            ),
        )
        labels = {
            "config": config.name,
            "model": config.model,
            "descriptors": _feature_set_label(config.descriptors),
            "features": X.shape[1],
        }
        summaries.append({
            **labels,
            "rmse_mean": float(folds.rmse.mean()),
            "rmse_std": float(folds.rmse.std(ddof=1)),
            "mae_mean": float(folds.mae.mean()),
            "mae_std": float(folds.mae.std(ddof=1)),
            "r2_mean": float(folds.r2.mean()),
            "r2_std": float(folds.r2.std(ddof=1)),
            "seconds_total": float(folds.seconds.sum()),
            "mlp_max_iter_reached_folds": int(
                folds.fit_status.eq("maximum_iterations_reached").sum()
            ),
        })
        max_iter_reached = int(folds.fit_status.eq("maximum_iterations_reached").sum())
        if max_iter_reached:
            status(
                f"Nota de auditoria: {config.name} atingiu o limite de 300 épocas "
                f"em {max_iter_reached}/{len(folds)} dobra(s); o detalhe foi salvo no CSV."
            )
        folds_frames.append(folds.assign(**labels))
        prediction_frames.append(predictions.assign(**labels))

    summary = pd.DataFrame(summaries).sort_values("rmse_mean", kind="stable").reset_index(drop=True)
    summary.insert(0, "rank_rmse", np.arange(1, len(summary) + 1))
    summary.to_csv(output_dir / "surrogate_cv_summary.csv", index=False)
    _empty_or_concat(folds_frames).to_csv(output_dir / "surrogate_cv_folds.csv", index=False)
    _empty_or_concat(prediction_frames).to_csv(output_dir / "surrogate_cv_predictions.csv", index=False)

    run_frames: list[pd.DataFrame] = []
    history_frames: list[pd.DataFrame] = []
    candidate_frames: list[pd.DataFrame] = []
    domain_rows: list[dict[str, float | int | str]] = []
    predictors: dict[str, DomainConstrainedPredictor] = {}
    total_ga_runs = len(configurations) * runs
    for config_index, config in enumerate(configurations):
        status(f"AG: {config.name} ({runs} execução(ões))")
        X = feature_cache[config.descriptors]
        surrogate = fit_surrogate(
            X, y, config, random_state=configuration_seed(seed, config, purpose="model")
        )

        predictor = DomainConstrainedPredictor(surrogate, config.descriptors, X, y)
        predictors[config.name] = predictor

        for run in range(1, runs + 1):
            run_seed = configuration_seed(seed, config, purpose="ga", run=run)
            ga = GeneticAlgorithm(ga_config, predictor, seed=run_seed)
            overall_run = config_index * runs + run
            final, history = ga.run(
                progress=lambda completed, total, overall_run=overall_run, config=config, run=run: (
                    status(
                        f"AG [{overall_run}/{total_ga_runs}] {config.name}, execução {run}/{runs} — "
                        f"geração {completed}/{total} ({completed * 100 // total}%)"
                    )
                    if completed == 0 or completed == total or completed % max(1, total // 10) == 0
                    else None
                ),
            )
            raw_scores, _, _, accepted = predictor.assess(final.peptide)
            final = final.loc[accepted].copy()
            if final.empty:
                raise RuntimeError(
                    f"O AG não encontrou candidato dentro do domínio de aplicabilidade para {config.name}. "
                    "Aumente o tamanho da população ou reveja a representação."
                )
            final["predicted_score"] = raw_scores[accepted]
            final = final.sort_values("predicted_score", kind="stable").reset_index(drop=True)
            best = final.iloc[0]
            run_frames.append(pd.DataFrame([{
                "config": config.name,
                "model": config.model,
                "descriptors": _feature_set_label(config.descriptors),
                "run": run,
                "seed": run_seed,
                "best_peptide": best.peptide,
                "predicted_score": best.predicted_score,
                "length": best.length,
                **ga.metadata(),
            }]))
            history_frames.append(history.assign(config=config.name, run=run, model=config.model))
            candidate_frames.append(final.head(10).assign(
                config=config.name,
                run=run,
                model=config.model,
                descriptors=_feature_set_label(config.descriptors),
            ))
        domain_rows.append(predictor.audit_row(config))

    runs_frame = _empty_or_concat(run_frames)
    candidates_by_configuration = deduplicate_descriptor_equivalents(
        deduplicate_candidates(_empty_or_concat(candidate_frames)), configurations
    )
    for config in configurations:
        mask = candidates_by_configuration.config.eq(config.name)
        predictor = predictors[config.name]
        _, distances, percentiles, accepted = predictor.assess(
            candidates_by_configuration.loc[mask, "peptide"]
        )
        candidates_by_configuration.loc[mask, "nearest_feature_distance"] = distances
        candidates_by_configuration.loc[mask, "distance_percentile_vs_training"] = percentiles
        candidates_by_configuration.loc[mask, "within_applicability_domain"] = accepted
    candidates_by_configuration["seen_in_training"] = candidates_by_configuration.peptide.isin(set(data[SEQUENCE_COLUMN]))
    candidates_by_configuration["requires_external_docking"] = True
    candidates_by_configuration["improvement_vs_best_training_predicted"] = (
        audit["best_observed_docking_score"] - candidates_by_configuration.predicted_score
    )
    candidates = unique_peptide_ranking(candidates_by_configuration)
    runs_frame.sort_values("predicted_score", kind="stable").to_csv(output_dir / "ga_runs.csv", index=False)
    _empty_or_concat(history_frames).to_csv(output_dir / "ga_history.csv", index=False)
    pd.DataFrame(domain_rows).to_csv(output_dir / "applicability_domain.csv", index=False)
    candidates.sort_values("predicted_score", kind="stable").to_csv(output_dir / "ga_candidates.csv", index=False)
    figure_selected = summary.sort_values("rmse_mean", kind="stable").head(4).copy()
    figure_selected.insert(0, "selection_group", np.where(
        figure_selected.descriptors.str.contains("\\+"), "híbridos", "simples"
    ))
    figure_selected.insert(1, "selection_rank", range(1, len(figure_selected) + 1))
    create_experiment_figures(
        output_dir,
        training_scores=data[TARGET_COLUMN],
        training_lengths=data[SEQUENCE_COLUMN].str.len(),
        selected=figure_selected,
        history=_empty_or_concat(history_frames),
        candidates_by_configuration=candidates_by_configuration,
    )
    report = _write_report(output_dir, summary, runs_frame, candidates, pd.DataFrame(domain_rows), metadata)
    ranking = _write_csv_ranking(output_dir, summary, runs_frame)
    _print_console_report(summary, runs_frame, output_dir)
    return {
        "output_dir": output_dir,
        "report": report,
        "ranking": ranking,
        "summary": output_dir / "surrogate_cv_summary.csv",
    }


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
    print("\nSurrogates: 1=BR, 2=RF, 3=SVR (SVM polinomial), 4=MLP, A=todos")
    while True:
        response = _ask("Escolha um ou mais itens separados por vírgula", default="A").upper()
        if response == "A":
            return AVAILABLE_MODELS
        try:
            selected = tuple(dict.fromkeys(AVAILABLE_MODELS[int(item) - 1] for item in response.split(",")))
            if selected:
                return selected
        except (IndexError, ValueError):
            pass
        print("Escolha A ou números entre 1 e 4, separados por vírgula.")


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
    print("Use a demonstração apenas para checagem rápida; a configuração padrão é indicada para experimentos.")
    models = _select_models()
    descriptor_sets = _select_descriptor_sets()
    ga_config = _select_ga_config()
    runs = _ask_int("Execuções do AG por configuração", default=10, minimum=1)
    seed = _ask_int("Semente aleatória", default=42, minimum=0)
    default_name = datetime.now().strftime("experiment_%Y%m%d_%H%M%S")
    output_name = _ask("Nome da pasta de resultados", default=default_name)
    output_dir = Path("results") / "interactive" / output_name
    try:
        outputs = run_selected_experiments(
            Path("data/base_uesb.csv"),
            output_dir,
            models=models,
            descriptor_sets=descriptor_sets,
            ga_config=ga_config,
            runs=runs,
            seed=seed,
        )
    except FileExistsError:
        print(f"A pasta já existe: {output_dir}. Escolha outro nome para preservar a auditoria.")
        raise SystemExit(2) from None
    print(f"\nConcluído. Relatório: {outputs['report']}")


if __name__ == "__main__":
    main()
