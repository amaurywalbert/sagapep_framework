"""Figuras reproduzíveis para comunicar cada execução do framework."""

from __future__ import annotations
from .artifact_names import artifact_path

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


TRAINING_COLOR = "#52796F"
CANDIDATE_COLOR = "#D1495B"
CONFIG_COLORS = ("#173F5F", "#20639B", "#3CAEA3", "#F6AE2D")


def _axes_for_selected(selected: pd.DataFrame) -> tuple[plt.Figure, np.ndarray]:
    count = len(selected)
    columns = 2
    rows = max(1, int(np.ceil(count / columns)))
    figure, axes = plt.subplots(rows, columns, figsize=(12, 4.5 * rows), squeeze=False)
    flat = axes.ravel()
    for axis in flat[count:]:
        axis.remove()
    return figure, flat[:count]


def _save(figure: plt.Figure, path: Path) -> None:
    figure.tight_layout(rect=(0, 0, 1, .94))
    figure.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(figure)


def create_experiment_figures(
    output_dir: Path,
    *,
    training_scores: pd.Series,
    training_lengths: pd.Series,
    selected: pd.DataFrame,
    history: pd.DataFrame,
    candidates_by_configuration: pd.DataFrame,
    objective: str = "minimize",
    target_label: str = "best_docking_score",
) -> dict[str, Path]:
    """Create the four standard, data-derived figures for an execution.

    Candidate scores are always labelled as surrogate predictions.  They are
    intentionally not presented as docking results or experimental validation.
    """
    figures_dir = (output_dir / "figures")
    figures_dir.mkdir(parents=True, exist_ok=True)
    paths = {
        "figura_08": artifact_path(figures_dir, "figura_08_distribuicao_treinamento.png", write=True, verify=False),
        "figura_15": artifact_path(figures_dir, "figura_15_convergencia_ag.png", write=True, verify=False),
        "figura_16": artifact_path(figures_dir, "figura_16_scores_treino_e_candidatos.png", write=True, verify=False),
        "figura_17": artifact_path(figures_dir, "figura_17_ranking_treino_e_candidatos.png", write=True, verify=False),
    }

    # Figura 08: distribuição da base que deu origem ao treinamento.
    figure, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    axes[0].hist(training_scores, bins="auto", color=TRAINING_COLOR, edgecolor="white")
    axes[0].set(title="Variável-alvo observada", xlabel=target_label, ylabel="Número de peptídeos")
    axes[1].hist(training_lengths, bins="auto", color="#20639B", edgecolor="white")
    axes[1].set(title="Comprimento das sequências", xlabel="Resíduos", ylabel="Número de peptídeos")
    figure.suptitle("Figura 08 - Distribuição da base de treinamento", fontsize=14, fontweight="bold")
    _save(figure, paths["figura_08"])

    # Figura 15: convergência do AG, agregando as execuções de cada configuração.
    figure, axes = _axes_for_selected(selected)
    for index, (_, selection) in enumerate(selected.reset_index(drop=True).iterrows()):
        axis = axes[index]
        config_history = history.loc[history.config.eq(selection.config)]
        grouped = config_history.groupby("generation", as_index=False).agg(
            mean_best_fitness=("best_fitness", "mean"),
            std_best_fitness=("best_fitness", "std"),
        )
        axis.plot(grouped.generation, grouped.mean_best_fitness, color=CONFIG_COLORS[index % len(CONFIG_COLORS)], linewidth=2)
        deviation = grouped.std_best_fitness.fillna(0.0)
        axis.fill_between(
            grouped.generation,
            grouped.mean_best_fitness - deviation,
            grouped.mean_best_fitness + deviation,
            color=CONFIG_COLORS[index % len(CONFIG_COLORS)],
            alpha=0.2,
            label="média ± dp",
        )
        axis.set(title=f"{selection.selection_group}: {selection.config}", xlabel="Geração", ylabel="Melhor fitness do AG")
        axis.grid(alpha=0.25)
        axis.legend(loc="best")
    figure.suptitle("Figura 15 - Convergência do algoritmo genético", fontsize=14, fontweight="bold")
    _save(figure, paths["figura_15"])

    # Figura 16: distribuições observadas no treino e previstas pelo AG.
    figure, axes = _axes_for_selected(selected)
    for index, (_, selection) in enumerate(selected.reset_index(drop=True).iterrows()):
        axis = axes[index]
        config_candidates = candidates_by_configuration.loc[
            candidates_by_configuration.config.eq(selection.config), "predicted_score"
        ]
        boxplot = axis.boxplot(
            [training_scores.to_numpy(float), config_candidates.to_numpy(float)],
            tick_labels=["Treino\nobservado", "AG\nprevisto"],
            patch_artist=True,
            medianprops={"color": "black"},
        )
        for patch, color in zip(boxplot["boxes"], (TRAINING_COLOR, CANDIDATE_COLOR)):
            patch.set_facecolor(color)
            patch.set_alpha(0.75)
        axis.set(title=f"{selection.selection_group}: {selection.config}", ylabel=target_label)
        axis.grid(axis="y", alpha=0.25)
    figure.suptitle("Figura 16 - Scores do treino e dos candidatos", fontsize=14, fontweight="bold")
    _save(figure, paths["figura_16"])

    # Figura 17: melhor parte da base contra candidatos únicos priorizados.
    figure, axes = _axes_for_selected(selected)
    best_training = np.sort(training_scores.to_numpy(float))
    best_training = (best_training if objective == "minimize" else best_training[::-1])[:20]
    for index, (_, selection) in enumerate(selected.reset_index(drop=True).iterrows()):
        axis = axes[index]
        config_candidates = candidates_by_configuration.loc[
            candidates_by_configuration.config.eq(selection.config)
        ].sort_values("predicted_score", ascending=objective == "minimize", kind="stable").head(10)
        values = np.r_[best_training, config_candidates.predicted_score.to_numpy(float)]
        labels = [f"treino {rank}" for rank in range(1, len(best_training) + 1)] + [
            f"AG {rank}" for rank in range(1, len(config_candidates) + 1)
        ]
        colors = [TRAINING_COLOR] * len(best_training) + [CANDIDATE_COLOR] * len(config_candidates)
        positions = np.arange(len(values))
        axis.barh(positions, values, color=colors)
        axis.set_yticks(positions, labels, fontsize=7)
        axis.invert_yaxis()
        axis.set(title=f"{selection.selection_group}: {selection.config}", xlabel=target_label)
        axis.grid(axis="x", alpha=0.25)
        axis.text(0.01, 0.01, "Verde: alvo observado | Vermelho: previsão do surrogate", transform=axis.transAxes, fontsize=7)
    figure.suptitle("Figura 17 - Ranking do treino e candidatos priorizados", fontsize=14, fontweight="bold")
    _save(figure, paths["figura_17"])

    manifest = pd.DataFrame([
        ("08", paths["figura_08"].name, "Distribuição do alvo observado e do comprimento no treino."),
        ("15", paths["figura_15"].name, "Convergência média do AG por surrogate selecionado."),
        ("16", paths["figura_16"].name, "Distribuição observada no treino e prevista para candidatos."),
        ("17", paths["figura_17"].name, "Ranking de scores observados no treino e previstos pelo AG."),
    ], columns=["figura", "arquivo", "descricao"])
    manifest.to_csv(artifact_path(figures_dir, "figure_manifest.csv", write=True, verify=False), index=False)
    return {"figures_dir": figures_dir, **paths}
