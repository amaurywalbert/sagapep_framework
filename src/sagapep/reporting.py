"""Scientific reports and predictive diagnostics from recorded artifacts."""
from .artifact_names import write_markdown
from dataclasses import asdict
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from .artifact_names import artifact_path


def table(frame: pd.DataFrame, columns=None) -> str:
    if frame.empty:
        return "Nenhum candidato elegível; consulte a auditoria do domínio e as configurações."
    return frame[columns].round(5).to_markdown(index=False) if columns else frame.round(5).to_markdown(index=False)


def training_report(output, summary, predictions, dataset, config, elapsed) -> Path:
    if config.profile == 'vinicius_random_search':
        return profile_training_report(output, summary, dataset, config, elapsed)
    figures = (output / "figures")
    figures.mkdir(exist_ok=True)
    ranked = summary.sort_values("rmse_mean", kind="stable")
    esm_note = ''
    from .representations import is_esm2
    if any(is_esm2(descriptors) for descriptors in config.descriptor_sets):
        if dataset.embedding_preparation:
            from .embedding_preparation import EmbeddingPreparation
            preparation = EmbeddingPreparation.load(dataset.embedding_preparation)
            manifest = {'representation_contract': preparation.metadata['representation_contract'],
                        'runtime': preparation.metadata['representation_runtime'],
                        'embedding_preparation': str(preparation.directory), 'dataset_fingerprint': dataset.fingerprint}
        else:
            manifest = json.loads(artifact_path(dataset.directory, 'esm2_vinicius.json').read_text(encoding='utf-8'))
        esm_note = ('\n\n## Representação ESM-2\n\nEncoder congelado; média pela máscara incluindo '
            'tokens especiais com máscara 1; padding excluído. StandardScaler ajustado apenas no treino '
            'de cada fold/divisão e persistido com o regressor.\n\n```json\n' +
            json.dumps(manifest, ensure_ascii=False, indent=2) + '\n```\n\n'
            'Implementação funcional do extrator; não constitui reprodução integral do artigo. '
            'Busca aleatória de 5 minutos não executada; defaults do framework preservados. '
            'O ajuste final operacional usa toda a base, distinto do modelo de teste em desenvolvimento. '
            'Random é extensão; consulte docs/esm2.md para limites e diferenças.\n')
    if predictions.empty:
        report = artifact_path(output, "training_report.md", write=True, verify=False)
        write_markdown(report, "# Smoke test SAGAPEP\n\nCV omitida explicitamente. Modelos sem métricas de validação; inelegíveis para seleção automática padrão.\n\n" + table(summary) + "\n" + esm_note)
        return report
    figure, axis = plt.subplots(figsize=(11, max(4, len(ranked) * .22)))
    axis.barh(ranked.config, ranked.rmse_mean, xerr=ranked.rmse_std, color="#20639B")
    axis.invert_yaxis()
    axis.set(xlabel="RMSE de validação (média ± desvio padrão)")
    figure.tight_layout()
    figure.savefig(artifact_path(figures, "validation_rmse.png", write=True, verify=False), dpi=140)
    plt.close(figure)
    figure, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    best_id = ranked.iloc[0].model_id
    best = predictions.loc[predictions.model_id.eq(best_id)]
    axes[0].scatter(best.observed, best.predicted, alpha=.25, s=12)
    limits = [min(best.observed.min(), best.predicted.min()), max(best.observed.max(), best.predicted.max())]
    axes[0].plot(limits, limits, color="black", linewidth=1)
    axes[0].set(xlabel="Alvo observado", ylabel="Previsão fora da dobra", title=ranked.iloc[0].config)
    axes[1].scatter(best.predicted, best.observed - best.predicted, alpha=.25, s=12)
    axes[1].axhline(0, color="black", linewidth=1)
    axes[1].set(xlabel="Previsão fora da dobra", ylabel="Resíduo (observado - previsto)")
    figure.tight_layout()
    figure.savefig(artifact_path(figures, "validation_predictions_residuals.png", write=True, verify=False), dpi=140)
    plt.close(figure)
    lines = ["# Scientific Report — treinamento SAGAPEP Static Baseline", "", "## Sumário da configuração", "",
        f"Dataset: `{dataset.config.dataset_id}`; alvo: `{dataset.config.target_column}`; objetivo: `{dataset.config.objective}`.",
        f"Fingerprint: `{dataset.fingerprint}`; observações válidas: {len(dataset.frame)}; duração: {elapsed:.2f} s.", "",
        "```json", json.dumps(asdict(config), ensure_ascii=False, indent=2), "```", "",
        "## Avaliação dos surrogates", "", table(summary), "",
        "RMSE e MAE menores são melhores; R² maior é melhor. STD é o desvio padrão amostral entre dobras; não é intervalo de confiança.",
        "A seleção usa exclusivamente a média de RMSE da validação. A normalização do BR é ajustada dentro de cada dobra.",
        "Quando test_fraction > 0, o teste é separado antes da CV e avaliado por estimador treinado apenas no desenvolvimento. Métricas de teste não são utilizadas na seleção.",
        "O modelo final persistido é um novo ajuste em toda a base; suas previsões no próprio treino não são apresentadas como avaliação experimental.",
        "A CV também serve à seleção entre representações/algoritmos; seu melhor resultado pode ser otimista. Para estimar generalização após seleção, use teste reservado. Não há validação biológica dos candidatos.",
        "As previsões repetidas de uma mesma observação são preservadas por dobra/repetição, não são observações independentes.", "",
        "## Figuras", "", "![RMSE](figures/validation_rmse.png)", "",
        "![Previsões e resíduos](figures/validation_predictions_residuals.png)", "",
        "Métricas por dobra e previsões: surrogate_cv_folds.csv e surrogate_cv_predictions.csv. Avisos de convergência do MLP permanecem registrados nesses artefatos e nos metadados do catálogo.",
        "trained_models.csv registra os metadados persistidos na ordem efetiva de treinamento; surrogate_cv_summary.csv mantém sua ordenação por RMSE."]
    report = artifact_path(output, "training_report.md", write=True, verify=False)
    write_markdown(report, "\n\n".join(lines) + "\n" + esm_note)
    return report


def profile_training_report(output, summary, dataset, config, elapsed):
    """Selection rankings and unranked hold-out results for one explicit protocol."""
    progress = json.loads((artifact_path(output, 'training_progress.json')).read_text(encoding='utf-8'))
    configuration = json.loads((artifact_path(output, 'training_configuration.json')).read_text(encoding='utf-8'))
    lines = ['# Treinamento — vinicius_random_search', '',
             f'Base: {dataset.config.dataset_id}; fingerprint: {dataset.fingerprint}; duração: {elapsed:.3f} s.',
             f"Escopo: {configuration['plan']['grid_scope']}; modelos ajustados somente no desenvolvimento.",
             'StandardScaler é ajustado no treino de cada fold; o teste não participa da seleção ou early stopping.',
             'CV não aninhada usada para seleção: RMSE médio por fold. Dobras/repetições não são observações independentes; STD não é intervalo de confiança.',
             'Limite temporal flexível entre folds: não interrompe fit nativo; tentativas incompletas não concorrem. Excedentes são registrados.',
             'Nenhum reajuste em 100% e nenhuma escolha/execução de AG são feitos por este treinamento independente.',
             'Random é extensão do framework; o artigo descreve SAGAPEP e LHS.', '',
             '## Configuração e splits', '', '```json', json.dumps(configuration, indent=2, ensure_ascii=False), '```', '',
             'Split e folds: split_and_folds.json; associação às linhas: partition_rows.csv.', '',
             '## Métricas de seleção — validação no desenvolvimento', '']
    if len(summary):
        ranked = summary.sort_values(['rmse_mean', 'config'], kind='stable')
        lines += [table(ranked, ['model_id', 'config', 'rmse_mean', 'rmse_std', 'mae_mean', 'r2_mean']), '',
                  '## Teste reservado — avaliação única, sem ranking', '',
                  table(summary, ['model_id', 'config', 'test_rmse', 'test_mae', 'test_r2'])]
        summary[['model_id', 'config', 'test_rmse', 'test_mae', 'test_r2']].to_csv(
            artifact_path(output, 'surrogate_test_metrics.csv', write=True, verify=False), index=False)
    else:
        lines += ['Nenhum candidato/modelo concluído. Não houve fallback apresentado como vencedor.']
    lines += ['', '## Estados das combinações', '', table(pd.DataFrame(progress['combinations'])), '',
              'Catálogo e modelos: trained_models.csv. Busca: searches/<config>/trial_*.json, trials.csv e search_result.json.',
              'Os JSONs preservam métricas por fold, falhas, avisos e estados parciais. Preparação, busca, reajuste e teste têm tempos separados.',
              'Modelos de protocolos diferentes não são diretamente equivalentes. A liberdade de seleção posterior no AG permanece preservada.']
    report = artifact_path(output, 'training_report.md', write=True, verify=False)
    write_markdown(report, '\n\n'.join(lines) + '\n')
    return report


def optimization_report(output, metadata, selected, runs, ranking, top10, history, domain) -> Path:
    metrics = ["model_id", "training_config", "descriptors", "rmse_mean", "rmse_std", "mae_mean", "r2_mean"]
    candidate_columns = ["peptide", "predicted_score", "model_id", "length", "occurrences", "runs_found", "seen_in_training"]
    evolution = history.groupby(["config", "generation"], as_index=False).agg(
        mean_best_fitness=("best_fitness", "mean"), std_best_fitness=("best_fitness", "std"),
        mean_unique_sequences=("unique_sequences", "mean"), mean_length=("mean_length", "mean"))
    evolution.to_csv(artifact_path(output, "evolution_statistics.csv", write=True, verify=False), index=False)
    diversity = history.groupby("config", as_index=False).agg(
        initial_unique=("unique_sequences", "first"), final_unique=("unique_sequences", "last"),
        mean_unique=("unique_sequences", "mean"), mean_length=("mean_length", "mean"))
    per_run = history.groupby(["config", "run"], as_index=False).agg(
        initial_unique=("unique_sequences", "first"), final_unique=("unique_sequences", "last"))
    ends = per_run.groupby("config", as_index=False)[["initial_unique", "final_unique"]].mean()
    diversity = diversity.drop(columns=["initial_unique", "final_unique"]).merge(ends, on="config")
    lines = ["# Scientific Report — otimização SAGAPEP Static Baseline", "", "## Sumário da configuração", "",
        "```json", json.dumps(metadata, indent=2, ensure_ascii=False), "```", "",
        "## Surrogates utilizados (validação)", "", table(selected, metrics), "",
        "RMSE, STD (rmse_std) e R² vêm da validação cruzada fora da dobra do treinamento identificado no catálogo. O AG carrega os modelos finais, sem retreiná-los.",
        "O domínio de aplicabilidade é o percentil 95 das distâncias ao vizinho mais próximo do treinamento normalizado. A penalidade segue o sentido da otimização. A distância não é incerteza calibrada.", "",
        "## Execuções e sementes", "", table(runs, ["config", "run", "seed", "best_peptide", "predicted_score", "eligible_candidates", "stop_reason"]), "",
        "## Domínio de aplicabilidade", "", table(domain), "",
        "## Evolução e diversidade", "", table(diversity), "",
        "A evolução por geração e por execução inclui melhor fitness, média, desvio, sequências únicas e comprimento médio. Consulte ga_history.csv e evolution_statistics.csv.",
        "Se toda a população for rejeitada, best_fitness é a penalidade do domínio, não uma previsão elegível. Zero candidatos é um resultado auditável, não autorização para extrapolar.", "",
        "## Candidatos priorizados (sem duplicatas)", "", table(ranking.head(10), candidate_columns), "",
        "O ranking geral preserva a lógica anterior: para cada sequência, retém a melhor previsão elegível entre os surrogates (mínimo ou máximo conforme o objetivo). Não calcula média nem consenso. Essa regra otimista favorece extremos e não comprova concordância entre modelos.",
        "Em cada modelo, somente repetições literais da mesma sequência são removidas. Sequências distintas com atributos ou scores idênticos permanecem em linhas próprias; occurrences e runs_found preservam a evidência de recorrência. ga_evaluations.csv preserva todas as sequências e previsões originais, inclusive rejeitadas.",
        "Todos os scores dos candidatos são surrogate_prediction. Alvos observados da base e previsões aparecem identificados separadamente. Nenhum docking real novo é executado pelo framework.", "",
        "## Top 10 por modelo", "",
        "As tabelas consideram todos os candidatos avaliados em todas as gerações e execuções do respectivo modelo, após filtro de domínio e remoção de sequências literalmente repetidas. Há até dez sequências distintas por modelo; nunca se preenche a tabela com candidatos rejeitados."]
    for _, row in selected.iterrows():
        lines += ["", f"### {row.training_config} — {row.model_id}", "",
                  table(top10.loc[top10.model_id.eq(row.model_id)], ["rank", *candidate_columns]), "",
                  f"[CSV independente](top10_by_model/{row.model_id}.csv)"]
    lines += ["", "## Figuras", ""]
    for path in sorted(((output / "figures")).glob("*.png")):
        lines += [f"![{path.stem}](figures/{path.name})", ""]
    lines += ["## Limites científicos", "",
        "Melhor score previsto, diversidade e convergência descrevem uma busca computacional. Não demonstram afinidade real, atividade biológica ou eficácia. A avaliação externa dos candidatos é necessária para investigar os erros explorados pela otimização.",
        "A pasta de treinamento referenciada em selected_surrogates.csv contém tabelas e diagnósticos de RMSE, MAE, R² e resíduos. Versões, configurações, hashes e duração estão registrados para comparação entre experimentos."]
    report = artifact_path(output, "experiment_report.md", write=True, verify=False)
    write_markdown(report, "\n".join(lines) + "\n")
    write_markdown(artifact_path(output, "scientific_interpretation.md", write=True, verify=False), report.read_text(encoding="utf-8"))
    return report
