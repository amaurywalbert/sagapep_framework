"""Análise retrospectiva: lê resultados salvos, sem executar SAGAPEP ou modelos.

Executar na raiz: .venv/Scripts/python.exe -B scripts/analysis/predicao_vs_otimizacao/analisar.py
"""
from pathlib import Path
import hashlib
import json
import os
import platform

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'analises/predicao_vs_otimizacao'
for directory in ['figuras', 'tabelas', 'evidencias', '.build']:
    (OUT / directory).mkdir(parents=True, exist_ok=True)
os.environ.setdefault('MPLCONFIGDIR', str(OUT / '.build/matplotlib'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

BASES = ['UESB', 'LHS', 'Random']
IDS = {'base_uesb': 'UESB', 'base_lhs': 'LHS', 'base_random': 'Random'}
BLUE, GREEN, GREY = '#2366b3', '#24864a', '#89939c'
sources, checks = set(), []


def rel(path): return Path(path).relative_to(ROOT).as_posix()
def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(2**20), b''): h.update(block)
    return h.hexdigest()
def read(path, **kwargs):
    sources.add(path)
    return pd.read_csv(path, **kwargs)
def jr(path):
    sources.add(path)
    return json.loads(path.read_text(encoding='utf-8'))
def write(path, text): (OUT / path).write_text(text + '\n', encoding='utf-8')
def dump(path, value):
    write(path, json.dumps(value, ensure_ascii=False, indent=2,
                          default=lambda v: v.item() if isinstance(v, np.generic) else str(v)))
def save(name, frame): frame.to_csv(OUT / 'tabelas' / name, index=False, float_format='%.17g')
def check(name, condition, context=''):
    checks.append(dict(check=name, passed=bool(condition), context=context))
    if not condition: raise AssertionError(f'{name}: {context}')
def number(x, n=3): return 'ND' if pd.isna(x) else f'{float(x):.{n}f}'
def short(config):
    return config.replace('_CKSAAGP_k1', ' + CKSAAGP(1)').replace('_CKSNAP_k5', ' + CKSNAP(5)').replace('_', ' + ')
def tex_escape(s):
    return str(s).replace('&', r'\&').replace('_', r'\_').replace('%', r'\%').replace('#', r'\#')
def label(r): return r['model'] + ' + ' + r['descriptors'].replace('+', ' + ').replace('CKSNAP_k5', 'CKSNAP(5)').replace('CKSAAGP_k1', 'CKSAAGP(1)')


def metrics(frame):
    p = frame.predicted_score.to_numpy(dtype=float)
    y = frame.observed_docking_score.to_numpy(dtype=float)
    finite = np.isfinite(p) & np.isfinite(y)
    p, y = p[finite], y[finite]
    if not len(y):
        return dict(n=0, predicted_min=np.nan, predicted_mean=np.nan, observed_min=np.nan,
                    observed_mean=np.nan, observed_median=np.nan, observed_sd=np.nan,
                    mae=np.nan, rmse=np.nan, bias=np.nan)
    return dict(n=len(y), predicted_min=p.min(), predicted_mean=p.mean(), observed_min=y.min(),
                observed_mean=y.mean(), observed_median=np.median(y),
                observed_sd=y.std(ddof=1) if len(y) >= 2 else np.nan,
                mae=np.abs(p-y).mean(), rmse=np.sqrt(np.square(p-y).mean()), bias=(p-y).mean())


trainings, optimizations, externals = {}, {}, {}
for folder in sorted((ROOT / 'results/modular').glob('training_*')):
    s = read(folder / 'surrogate_cv_summary.csv')
    if len(s) != 50:
        check('Treino AAC inicial identificado e não contado em dobro', len(s) == 5)
        continue
    config = jr(folder / 'training_configuration.json')
    models = read(folder / 'trained_models.csv')
    base = IDS[models.dataset_id.iloc[0]]
    folds = read(folder / 'surrogate_cv_folds.csv')
    check('CV 10x10 seed 42, sem hold-out', config['config']['n_splits'] == config['config']['n_repeats'] == 10
          and config['config']['seed'] == 42 and config['config']['test_fraction'] == 0 and not config['test_rows'], base)
    check('50 modelos únicos por base', len(s) == s.model_id.nunique() == 50 and base not in trainings, base)
    ag = folds.groupby('model_id').rmse.agg(['mean', 'std', 'count'])
    indexed = s.set_index('model_id').loc[ag.index]
    check('RMSE e DP conferidos nas 100 dobras', ag['count'].eq(100).all()
          and np.allclose(ag['mean'], indexed.rmse_mean, atol=1e-10, rtol=0)
          and np.allclose(ag['std'], indexed.rmse_std, atol=1e-10, rtol=0), base)
    # Mesmo critério de training.py: RMSE médio, depois config para desempate.
    s = s.sort_values(['rmse_mean', 'config'], kind='stable').reset_index(drop=True)
    s.insert(0, 'base', base)
    s['predictive_rank'] = np.arange(1, 51)
    s['holdout_rmse'] = np.nan
    s['holdout_r2'] = np.nan
    s['predictive_leader'] = s.predictive_rank.eq(1)
    s['top3'] = s.predictive_rank.le(3)
    trainings[base] = dict(folder=folder, config=config, summary=s)
for folder in sorted((ROOT / 'results/modular').glob('optimization_*')):
    config = jr(folder / 'experiment.json')
    base = IDS[config['dataset']['dataset_id']]
    check('Uma campanha de AG por base', base not in optimizations, base)
    runs = read(folder / 'ga_runs.csv')
    top = read(folder / 'top10_by_model.csv')
    selection = read(folder / 'selected_surrogates.csv')
    check('50 modelos x dez execuções distintas', len(runs) == 500 and runs.groupby('model_id').run.nunique().eq(10).all()
          and runs.groupby('model_id').seed.nunique().eq(10).all(), base)
    check('Mesmo orçamento de AG e minimização', config['runs'] == 10 and config['ga']['population_size'] == 50
          and config['ga']['generations'] == 50 and config['ga']['objective'] == 'minimize'
          and runs.generations.eq(50).all() and runs.population_size.eq(50).all(), base)
    check('Coorte de AG igual à grade CV', set(runs.model_id) == set(trainings[base]['summary'].model_id)
          == set(selection.model_id) == set(config['model_ids']), base)
    check('Top 10 predefinido distinto por modelo', len(top) == 500 and not top.duplicated(['model_id', 'peptide']).any()
          and top.groupby('model_id')['rank'].apply(lambda v: set(v) == set(range(1, 11))).all(), base)
    optimizations[base] = dict(folder=folder, config=config, runs=runs, top=top)
for folder in sorted((ROOT / 'results/external_validations').iterdir()):
    config = jr(folder / 'external_validation.json')
    e = read(folder / 'external_validation_peptides.csv')
    stored_metrics = read(folder / 'external_validation_metrics.csv')
    base = IDS[e.dataset_id.iloc[0]]
    poses = read(folder / 'external_validation_poses.csv', usecols=['peptide', 'rank', 'docking_score'])
    rank1 = poses.loc[poses['rank'].eq(1)].set_index('peptide').docking_score
    check('Somente score observado de rank 1', rank1.index.is_unique and
          np.allclose(e.observed_docking_score, e.peptide.map(rank1), atol=1e-10, rtol=0), base)
    check('Sem equivalência formal ao treino', config['protocol']['verification_status'] == 'UNVERIFIED'
          and not config['comparable'] and not e.comparison_eligible.any(), base)
    check('Pares modelo/sequência únicos e scores finitos', not e.duplicated(['model_id', 'peptide']).any()
          and np.isfinite(e[['predicted_score', 'observed_docking_score']]).all().all(), base)
    check('Validação associada ao mesmo AG', config['experiment_id'] == optimizations[base]['config']['experiment_id'], base)
    e.insert(0, 'base', base)
    e.insert(1, 'source_record_index_0base', e.index)
    e.insert(2, 'source_file', rel(folder / 'external_validation_peptides.csv'))
    externals[base] = dict(folder=folder, config=config, pairs=e, stored=stored_metrics)
check('Três bases completas localizadas', set(trainings) == set(optimizations) == set(externals) == set(BASES))
sources.update(ROOT / p for p in ['src/sagapep/training.py', 'src/sagapep/optimization.py',
                                'src/sagapep/external_validation.py', 'analises/relatorio_baseline_experimental.md'])

ranking = pd.concat([trainings[b]['summary'] for b in BASES], ignore_index=True)
all_summary, all_top, run_records, run_summary, cohort_details = [], [], [], [], []
for base in BASES:
    e = externals[base]['pairs']
    t = optimizations[base]['top'].copy()
    # A coorte é fixada pelo arquivo original; nunca pelo score posterior do oráculo.
    t = t.rename(columns={'rank': 'predicted_top10_rank', 'predicted_score': 'ga_recorded_prediction'})
    selected = t.merge(e[['model_id', 'peptide', 'predicted_score', 'observed_docking_score', 'source_file',
                          'source_record_index_0base', 'is_top10_candidate', 'exploratory_eligible']],
                       on=['model_id', 'peptide'], how='left', validate='one_to_one')
    selected.insert(0, 'base', base)
    observed = selected.observed_docking_score.notna()
    check('Pareamento da previsão externa com a previsão original do Top 10',
          np.allclose(selected.loc[observed, 'ga_recorded_prediction'], selected.loc[observed, 'predicted_score'], atol=1e-10, rtol=0), base)
    check('Flags Top 10 externas correspondem ao arquivo original', selected.loc[observed, 'is_top10_candidate'].all()
          and int(e.is_top10_candidate.sum()) == int(observed.sum()), base)
    all_top.append(selected)
    runs = optimizations[base]['runs'].copy()
    runs = runs.rename(columns={'predicted_score': 'ga_recorded_prediction'})
    joined = runs.merge(e[['model_id', 'peptide', 'predicted_score', 'observed_docking_score', 'source_file', 'source_record_index_0base']],
                        left_on=['model_id', 'best_peptide'], right_on=['model_id', 'peptide'], how='left', validate='many_to_one')
    joined.insert(0, 'base', base)
    joined['has_external'] = joined.observed_docking_score.notna()
    check('Previsão do vencedor por execução confere com registro externo', np.allclose(
        joined.loc[joined.has_external, 'ga_recorded_prediction'], joined.loc[joined.has_external, 'predicted_score'], atol=1e-10, rtol=0), base)
    run_records.append(joined)
    for row in trainings[base]['summary'].itertuples():
        g = selected.loc[selected.model_id.eq(row.model_id)]
        matched = g.loc[g.observed_docking_score.notna()]
        full = e.loc[e.model_id.eq(row.model_id)]
        r = joined.loc[joined.model_id.eq(row.model_id)]
        m = metrics(matched)
        complete = len(matched) == 10
        all_summary.append(dict(base=base, model_id=row.model_id, config=row.config, model=row.model,
            descriptors=row.descriptors, predictive_rank=row.predictive_rank, cv_rmse=row.rmse_mean,
            cv_sd=row.rmse_std, predictive_leader=row.predictive_leader, selected_n=len(g),
            complete_top10=complete, n_train=int(g.seen_in_training.sum()),
            out_of_domain=int((~g.within_applicability_domain).sum()), **m))
        for cohort, data in [('top10_original_observado', matched), ('todos_pareados', full),
                             ('todos_pareados_fora_treino', full.loc[~full.seen_in_training]),
                             ('vencedores_execucoes_observados', r.loc[r.has_external])]:
            cohort_details.append(dict(base=base, model_id=row.model_id, config=row.config,
                                       cohort=cohort, **metrics(data)))
        run_summary.append(dict(base=base, model_id=row.model_id, config=row.config, n_runs=len(r),
                                n_run_winners_external=int(r.has_external.sum()),
                                n_distinct_winners=r.best_peptide.nunique(),
                                run_mean_predicted=r.ga_recorded_prediction.mean(),
                                complete_runs=r.has_external.all(), **metrics(r.loc[r.has_external])))
        old = externals[base]['stored']
        old = old.loc[old.model_id.eq(row.model_id) & old.evaluation_set.eq('all')]
        check('Erros completos reproduzem relatório externo original', len(old) == 1 and
              all(np.isclose(metrics(full)[key], old.iloc[0]['exploratory_' + key], atol=1e-9, rtol=0)
                  for key in ['rmse', 'mae', 'bias']), f'{base}:{row.config}')
summary = pd.DataFrame(all_summary)
summary['ag_rank'] = np.nan
summary['external_error_rank'] = np.nan
for base in BASES:
    g = summary.loc[summary.base.eq(base) & summary.complete_top10]
    # Ranking por média; config só estabiliza a impressão. Empates recebem a mesma posição.
    summary.loc[g.index, 'ag_rank'] = g.observed_mean.rank(method='min', ascending=True)
    summary.loc[g.index, 'external_error_rank'] = g.rmse.rank(method='min', ascending=True)
summary['rank_cohort_size'] = summary.base.map(summary.loc[summary.complete_top10].groupby('base').size())
top = pd.concat(all_top, ignore_index=True)
runs = pd.concat(run_records, ignore_index=True)
run_stats = pd.DataFrame(run_summary)
cohorts = pd.DataFrame(cohort_details)
save('tabela_01_ranking_preditivo.csv', ranking)
save('tabela_04_ranking_evolutivo.csv', summary.sort_values(['base', 'ag_rank', 'config']))
save('top10_original_pareado.csv', top)
save('vencedores_por_execucao.csv', runs)
save('estatisticas_por_execucao.csv', run_stats)
save('estatisticas_coortes_completas.csv', cohorts)
check('Cobertura Top 10 sem substituição de ausentes', len(top) == 1500 and top.observed_docking_score.count() == 1490)
check('Nenhum modelo tem ranking com cobertura Top 10 incompleta', summary.loc[~summary.complete_top10, 'ag_rank'].isna().all())

leaders, correspondence, leader_tables, leader_all = [], [], [], []
for base in BASES:
    g = summary.loc[summary.base.eq(base)]
    leader = g.loc[g.predictive_leader].iloc[0]
    evolutionary = g.loc[g.complete_top10].sort_values(['observed_mean', 'config']).iloc[0]
    error_best = g.loc[g.complete_top10].sort_values(['rmse', 'config']).iloc[0]
    rr = run_stats.loc[run_stats.model_id.eq(leader.model_id)].iloc[0]
    full = externals[base]['pairs'].loc[externals[base]['pairs'].model_id.eq(leader.model_id)]
    selected = top.loc[top.model_id.eq(leader.model_id)].sort_values(['observed_docking_score', 'peptide']).copy()
    check('Líder com dez candidatos fora do treino e dentro do AD', len(selected) == 10
          and selected.observed_docking_score.notna().all() and not selected.seen_in_training.any()
          and selected.within_applicability_domain.all(), base)
    best10full = full.sort_values(['observed_docking_score', 'peptide']).head(10)
    check('Dez melhores observados completos coincidem com Top 10 originalmente selecionado nos líderes',
          set(best10full.peptide) == set(selected.peptide), base)
    selected['external_rank'] = np.arange(1, 11)
    selected['signed_error'] = selected.predicted_score - selected.observed_docking_score
    selected['absolute_error'] = selected.signed_error.abs()
    leader_tables.append(selected)
    leader_all.append(full)
    leaders.append(dict(**leader.to_dict(), n_runs=rr.n_runs,
                        n_run_winners_external=rr.n_run_winners_external,
                        n_distinct_run_winners=rr.n_distinct_winners,
                        run_mean_predicted=rr.run_mean_predicted, run_observed_mean=rr.observed_mean,
                        run_observed_sd=rr.observed_sd, full_n=len(full),
                        full_seen_training=int(full.seen_in_training.sum()),
                        error_best_config=error_best.config, error_best_rmse=error_best.rmse,
                        leader_has_lowest_external_error=leader.model_id == error_best.model_id))
    correspondence.append(dict(base=base, predictive_model_id=leader.model_id, predictive_config=leader.config,
        predictive_cv_rmse=leader.cv_rmse, evolutionary_model_id=evolutionary.model_id,
        evolutionary_config=evolutionary.config, evolutionary_predictive_rank=evolutionary.predictive_rank,
        evolutionary_cv_rmse=evolutionary.cv_rmse, predictive_ag_rank=leader.ag_rank,
        ranked_models=leader.rank_cohort_size, coincided=leader.model_id == evolutionary.model_id,
        predictive_external_mean=leader.observed_mean, predictive_external_sd=leader.observed_sd,
        evolutionary_external_mean=evolutionary.observed_mean, evolutionary_external_sd=evolutionary.observed_sd,
        mean_difference=leader.observed_mean - evolutionary.observed_mean,
        complete_seed_average_available=False))
leaders = pd.DataFrame(leaders)
comparison = pd.DataFrame(correspondence)
leader_pairs = pd.concat(leader_tables, ignore_index=True)
leader_full = pd.concat(leader_all, ignore_index=True)
save('tabela_02_lideres_preditivos.csv', leaders)
save('tabela_03_peptideos_lideres.csv', leader_pairs)
save('tabela_05_correspondencia.csv', comparison)
save('lideres_todos_pares_originais.csv', leader_full)

# Sensibilidade: outras agregações não redefinem o critério principal.
sens, correlations = [], []
for base in BASES:
    leader = leaders.loc[leaders.base.eq(base)].iloc[0]
    full_stats = cohorts.loc[cohorts.base.eq(base) & cohorts.cohort.eq('todos_pareados')].copy()
    full_stats['rank'] = full_stats.observed_mean.rank(method='min')
    new = summary.loc[summary.base.eq(base) & summary.complete_top10 & summary.n_train.eq(0)].copy()
    new['rank'] = new.observed_mean.rank(method='min')
    for scope, data in [('todos_pareados_orcamento_desigual', full_stats), ('top10_sem_reuso_treino', new)]:
        best = data.sort_values(['observed_mean', 'config']).iloc[0]
        l = data.loc[data.model_id.eq(leader.model_id)].iloc[0]
        sens.append(dict(base=base, scope=scope, n_configs=len(data), leader_rank=l['rank'],
                         leader_mean=l.observed_mean, best_config=best.config, best_mean=best.observed_mean))
    g = summary.loc[summary.base.eq(base) & summary.complete_top10]
    rho = float(spearmanr(g.cv_rmse, g.observed_mean).statistic)
    correlations.append(dict(base=base, n=len(g), spearman=rho,
        scope='Top10_original_completo; exploratório; sem inferência ou p-valor'))
save('sensibilidade_agregacoes.csv', pd.DataFrame(sens))
save('correlacao_exploratoria.csv', pd.DataFrame(correlations))

# Figuras científicas vetoriais; todas as observações vêm dos arquivos salvos.
plt.rcParams.update({'font.family': 'serif', 'font.serif': ['Times New Roman', 'DejaVu Serif'],
    'font.size': 9, 'axes.labelsize': 9, 'axes.titlesize': 10, 'pdf.fonttype': 42,
    'axes.spines.top': False, 'axes.spines.right': False})


def figure(name, fig):
    fig.savefig(OUT / 'figuras' / (name + '.pdf'), bbox_inches='tight')
    fig.savefig(OUT / 'figuras' / (name + '.png'), dpi=600, bbox_inches='tight')
    plt.close(fig)


fig, axes = plt.subplots(1, 3, figsize=(10.4, 3.7), sharex=True, sharey=True)
lo = 10 * np.floor(min(leader_pairs.predicted_score.min(), leader_pairs.observed_docking_score.min()) / 10) - 10
hi = 10 * np.ceil(max(leader_pairs.predicted_score.max(), leader_pairs.observed_docking_score.max()) / 10) + 10
for ax, base, letter in zip(axes, BASES, 'abc'):
    l = leaders.loc[leaders.base.eq(base)].iloc[0]
    g = leader_pairs.loc[leader_pairs.base.eq(base)]
    ax.scatter(g.observed_docking_score, g.predicted_score, color=BLUE, s=27, alpha=.8, edgecolors='white', linewidths=.5, zorder=3)
    ax.plot([lo, hi], [lo, hi], '--', color='#b54c42', linewidth=1)
    ax.text(.05, .96, f'MAE = {l.mae:.3f}\nRMSE = {l.rmse:.3f}\nn = 10 candidatos',
            va='top', transform=ax.transAxes, fontsize=8.6)
    ax.set(xlim=(lo, hi), ylim=(lo, hi), xlabel='Score externo (rank 1)',
           title=f'({letter}) {base}\n{label(l)}')
    ax.set_xticks(np.arange(-260, -199, 20))
    ax.set_aspect('equal', adjustable='box'); ax.grid(alpha=.2)
axes[0].set_ylabel('Score previsto registrado')
fig.tight_layout(pad=1, w_pad=1)
figure('figura_01_predicao_validacao_lideres', fig)

fig, axes = plt.subplots(1, 3, figsize=(10.4, 3.5), sharex=True)
for ax, base, letter in zip(axes, BASES, 'abc'):
    l = leaders.loc[leaders.base.eq(base)].iloc[0]
    g = leader_pairs.loc[leader_pairs.base.eq(base)].sort_values('observed_docking_score')
    ax.scatter(g.observed_docking_score, np.arange(1, 11), s=29, color=BLUE, zorder=3)
    ax.axvline(l.observed_mean, color=GREY, linestyle='--', linewidth=1.1, label='Média')
    ax.scatter([l.observed_min], [1], s=80, marker='*', color='#d08a20', edgecolors='#704310', linewidths=.5, zorder=4, label='Melhor')
    ax.set(title=f'({letter}) {base} (n = 10)\nMelhor {l.observed_min:.3f}; média {l.observed_mean:.3f}\nDP {l.observed_sd:.3f}',
           xlabel='Score externo (menor é favorável)', ylim=(10.7, .4), yticks=[1, 3, 5, 7, 10])
    ax.title.set_fontsize(8.4)
    ax.grid(axis='x', alpha=.2)
axes[0].set_ylabel('Posição entre os candidatos')
axes[0].legend(loc='upper right', fontsize=7, frameon=False)
fig.tight_layout(pad=1, w_pad=1)
figure('figura_02_qualidade_final_lideres', fig)

fig, axes = plt.subplots(1, 3, figsize=(10.4, 3.7), sharey=True)
for ax, base, letter in zip(axes, BASES, 'abc'):
    g = summary.loc[summary.base.eq(base) & summary.complete_top10]
    c = comparison.loc[comparison.base.eq(base)].iloc[0]
    ax.scatter(g.cv_rmse, g.observed_mean, s=19, alpha=.65, color=GREY)
    p = g.loc[g.model_id.eq(c.predictive_model_id)].iloc[0]
    e = g.loc[g.model_id.eq(c.evolutionary_model_id)].iloc[0]
    if p.model_id == e.model_id:
        ax.scatter([p.cv_rmse], [p.observed_mean], marker='*', s=135, color='#8055a3', label='Ambos os líderes')
    else:
        ax.scatter([p.cv_rmse], [p.observed_mean], s=68, color=BLUE, edgecolors='white', label='Líder preditivo', zorder=4)
        ax.scatter([e.cv_rmse], [e.observed_mean], s=68, color=GREEN, marker='D', edgecolors='white', label='Líder descritivo AG', zorder=4)
    rho = next(x['spearman'] for x in correlations if x['base'] == base)
    ax.set(title=f'({letter}) {base}: {len(g)} configurações', xlabel='RMSE médio na CV')
    ax.text(.04, .97, f'Spearman exploratório\nρ = {rho:.3f}', transform=ax.transAxes, ha='left', va='top', fontsize=8)
    ax.grid(alpha=.2)
axes[0].set_ylabel('Média externa do Top 10 original')
handles, labels_ = axes[0].get_legend_handles_labels()
fig.legend(handles, labels_, loc='lower center', ncol=2, frameon=False, bbox_to_anchor=(.5, -.035))
fig.tight_layout(pad=1, w_pad=1, rect=(0, .05, 1, 1))
figure('figura_03_rmse_qualidade_evolutiva', fig)

fig, axes = plt.subplots(1, 3, figsize=(10.4, 4.3), sharey=True)
for ax, base, letter in zip(axes, BASES, 'abc'):
    g = summary.loc[summary.base.eq(base) & summary.complete_top10]
    c = comparison.loc[comparison.base.eq(base)].iloc[0]
    for r in g.itertuples():
        ax.plot([0, 1], [r.predictive_rank, r.ag_rank], color='#b9c0c6', alpha=.42, linewidth=.6)
    for mid, color, text in [(c.predictive_model_id, BLUE, 'Preditivo'), (c.evolutionary_model_id, GREEN, 'AG descritivo')]:
        r = g.loc[g.model_id.eq(mid)].iloc[0]
        ax.plot([0, 1], [r.predictive_rank, r.ag_rank], '-o', color=color, linewidth=2, markersize=4, zorder=4)
        ax.text(-.06, r.predictive_rank, str(int(r.predictive_rank)), ha='right', va='center', color=color, fontsize=8)
        ax.text(1.06, r.ag_rank, str(int(r.ag_rank)), ha='left', va='center', color=color, fontsize=8)
    ax.set(xlim=(-.22, 1.22), ylim=(51, -1), xticks=[0, 1], xticklabels=['Preditivo', 'AG descritivo'], title=f'({letter}) {base}')
    ax.grid(axis='y', alpha=.2)
axes[0].set_ylabel('Posição no ranking (menor é melhor)')
fig.text(.5, .01, 'Azul: líder preditivo. Verde: líder AG descritivo. Cinza: demais configurações com Top 10 completo.', ha='center', fontsize=8)
fig.tight_layout(pad=1, w_pad=1, rect=(0, .045, 1, 1))
figure('figura_04_mudanca_ranking', fig)

fig, axes = plt.subplots(1, 3, figsize=(10.4, 3.9), sharex=True)
for ax, base, letter in zip(axes, BASES, 'abc'):
    c = comparison.loc[comparison.base.eq(base)].iloc[0]
    choices = [('Preditivo', c.predictive_model_id, BLUE), ('AG descritivo', c.evolutionary_model_id, GREEN)]
    if c.coincided: choices = [('Ambos os critérios', c.predictive_model_id, '#8055a3')]
    for i, (kind, mid, color) in enumerate(choices):
        r = summary.loc[summary.model_id.eq(mid)].iloc[0]
        ax.errorbar(r.observed_mean, i, xerr=r.observed_sd, fmt='o', color=color, capsize=4, markersize=6)
        ax.text(.02, .92 - i*.49, kind + '\n' + label(r) + f'\n{r.observed_mean:.3f} ± {r.observed_sd:.3f}',
                transform=ax.transAxes, va='top', fontsize=8, color=color)
    ax.set(ylim=(1.5, -.8), yticks=[], title=f'({letter}) {base}', xlabel='Média externa ± DP dos candidatos')
    ax.grid(axis='x', alpha=.2)
fig.tight_layout(pad=1, w_pad=1)
figure('figura_05_comparacao_lideres', fig)

dump('evidencias/ambiente.json', dict(python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__,
     matplotlib=matplotlib.__version__, novos_treinos=0, novas_inferencias=0, novos_ags=0, novos_dockings=0))
dump('evidencias/fontes_sha256.json', [dict(path=rel(p), sha256=sha(p), bytes=p.stat().st_size) for p in sorted(sources)])
dump('evidencias/verificacoes_dados.json', dict(total=len(checks), aprovadas=sum(r['passed'] for r in checks), checks=checks))
print(leaders[['base', 'config', 'cv_rmse', 'observed_min', 'observed_mean', 'observed_sd', 'mae', 'rmse', 'bias', 'ag_rank', 'rank_cohort_size', 'full_n', 'n_run_winners_external', 'error_best_config', 'error_best_rmse']].to_string(index=False))
print(comparison.to_string(index=False))
print('Verificações:', len(checks), '; dados e cinco figuras gerados. Nenhum novo experimento.')
