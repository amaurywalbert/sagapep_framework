"""Compõe relatórios Markdown e LaTeX a partir dos CSVs derivados conferidos."""
from pathlib import Path
import json
from decimal import Decimal, ROUND_HALF_UP
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'analises/predicao_vs_otimizacao'
TAB = OUT / 'tabelas'
BASES = ['UESB', 'LHS', 'Random']
ranking = pd.read_csv(TAB / 'tabela_01_ranking_preditivo.csv')
leaders = pd.read_csv(TAB / 'tabela_02_lideres_preditivos.csv')
pairs = pd.read_csv(TAB / 'tabela_03_peptideos_lideres.csv')
evolution = pd.read_csv(TAB / 'tabela_04_ranking_evolutivo.csv')
comparison = pd.read_csv(TAB / 'tabela_05_correspondencia.csv')
cohorts = pd.read_csv(TAB / 'estatisticas_coortes_completas.csv')
runs = pd.read_csv(TAB / 'vencedores_por_execucao.csv')
correlations = pd.read_csv(TAB / 'correlacao_exploratoria.csv')
sens = pd.read_csv(TAB / 'sensibilidade_agregacoes.csv')
full = pd.read_csv(TAB / 'lideres_todos_pares_originais.csv')
available_runs = pd.read_csv(TAB / 'melhor_observado_disponivel_por_execucao.csv')
available_summary = pd.read_csv(TAB / 'estatisticas_melhores_disponiveis_por_execucao.csv')


def write(name, text): (OUT / name).write_text(text + '\n', encoding='utf-8')
def num(x): return 'ND' if pd.isna(x) else str(Decimal(str(x)).quantize(Decimal('.001'), rounding=ROUND_HALF_UP))
def integer(x): return 'ND' if pd.isna(x) else str(int(x))
def pm(m, s): return num(m) + ' ± ' + num(s)
def config(r): return r['model'] + ' + ' + r['descriptors'].replace('+', ' + ')
def md(headers, rows):
    return '\n'.join(['| ' + ' | '.join(headers) + ' |', '| ' + ' | '.join(['---'] * len(headers)) + ' |'] +
                     ['| ' + ' | '.join(str(x) for x in row) + ' |' for row in rows])
def esc(s):
    return str(s).replace('\\', r'\textbackslash{}').replace('_', r'\_').replace('%', r'\%').replace('&', r'\&').replace('#', r'\#').replace('±', r'$\pm$')
def desc(s): return s.replace('CKSNAP_k5', r'CKSNAP$_5$').replace('CKSAAGP_k1', r'CKSAAGP$_1$').replace('+', ' + ')
def tex_config(r): return esc(r['model']) + ' + ' + desc(r['descriptors'])
def tex_conf_name(name):
    # Usar identidade obtida dos metadados de CV, sem inferir descritor por texto.
    r = ranking.loc[ranking.config.eq(name)].iloc[0]
    return tex_config(r)


METHODOLOGY = (
    'A liderança preditiva é definida exclusivamente pelo menor `rmse_mean` da CV original '
    '(10 partições × 10 repetições, seed 42; desempate por `config`, conforme `training.py`). '
    'Não há hold-out: `test_fraction=0`, `test_rows=[]`. Os 100 folds são correlacionados; '
    'seu DP não representa réplicas de treinamento. Os cinco modelos AAC do treino LHS inicial '
    'reaparecem na grade completa e não recebem peso duplo. Cada base tem 50 combinações '
    'modelo × representação e dez buscas por modelo, com população 50, 50 gerações, '
    'torneio 3, cruzamento 1, mutação 0,3 e comprimentos 2–10. Os modelos e o domínio de '
    'aplicabilidade ficaram congelados. Não se alterou qualquer componente científico.'
)
COHORT = (
    'O ranking principal usa a média externa dos dez candidatos distintos do '
    '**Top 10 originalmente ordenado pela previsão**, salvo em `top10_by_model.csv`. '
    'Não é um Top 10 escolhido posteriormente pelo oráculo e não é média de dez execuções. '
    'A associação exige o mesmo `model_id` e a mesma sequência exata; a previsão é a registrada '
    'durante o AG, sem nova inferência. Só entram no ranking configurações com 10/10 candidatos '
    'observados: UESB 50/50, LHS 45/50 e Random 48/50. Configurações incompletas continuam '
    'visíveis, sem posição AG. Empates exatos de média recebem a mesma posição; `config` '
    'estabiliza somente a impressão. A função objetivo é minimizar o score rank 1.'
)
LIMIT = (
    'Os três protocolos externos são `HPEPDOCK/ITScore`, `UNVERIFIED`, `comparable=False`, '
    'com zero pares formalmente comparáveis ao treinamento. Portanto, MAE, RMSE e viés externos '
    'são diferenças numéricas **exploratórias**, não métricas oficiais de generalização. '
    'As posições AG descrevem os conjuntos observados dentro de cada campanha, condicionadas à '
    'equivalência ainda não comprovada do oráculo. Não confirmam superioridade científica, '
    'afinidade biológica ou líder evolutivo entre execuções. Não se comparam bases entre si.'
)
BIAS = 'Erro = previsão − score externo; viés negativo indica previsão numericamente mais favorável (otimista), e positivo, menos favorável. DP amostral usa ddof=1.'

# As cinco tabelas, em Markdown e LaTeX, além dos CSVs de precisão completa.
t1_headers = ['Base', 'Posição CV', 'Modelo', 'Descritor', 'RMSE CV', 'DP CV', 'RMSE teste', 'R² teste']
t1rows, t1tex = [], []
for base in BASES:
    for _, r in ranking.loc[ranking.base.eq(base)].sort_values('predictive_rank').iterrows():
        row = [base, str(int(r.predictive_rank)) + (' (LÍDER)' if r.predictive_leader else ''), r.model, r.descriptors,
               num(r.rmse_mean), num(r.rmse_std), 'ND', 'ND']
        t1rows.append(['**' + str(x) + '**' for x in row] if r.top3 else row)
        tr = [base, integer(r.predictive_rank) + ('*' if r.predictive_leader else ''), r.model, desc(r.descriptors),
              num(r.rmse_mean), num(r.rmse_std), 'ND', 'ND']
        t1tex.append([r'\textbf{' + x + '}' for x in tr] if r.top3 else tr)
t1 = md(t1_headers, t1rows)
write('tabelas/tabela_01_ranking_preditivo.md', t1)

t2_headers = ['Base', 'Líder preditivo', 'RMSE inicial (CV)', 'Melhor docking externo', 'Média externa ± DP', 'RMSE externo*', 'Ranking AG*']
t2rows, t2tex = [], []
for _, r in leaders.iterrows():
    t2rows.append([r.base, r.config, num(r.cv_rmse), num(r.observed_min), pm(r.observed_mean, r.observed_sd), num(r.rmse), integer(r.ag_rank) + '/' + integer(r.rank_cohort_size)])
    t2tex.append([r.base, tex_config(r), num(r.cv_rmse), num(r.observed_min), r'\shortstack{' + num(r.observed_mean) + r'\,$\pm$\,' + num(r.observed_sd) + '}', num(r.rmse), integer(r.ag_rank) + '/' + integer(r.rank_cohort_size)])
t2 = md(t2_headers, t2rows)
write('tabelas/tabela_02_lideres_preditivos.md', t2 + '\n\n*Top 10 original, n=10 por líder; resultados exploratórios. RMSE inicial é a média de CV. Ranking não é entre médias das dez buscas.')

t3_blocks, t3tex = [], []
for base in BASES:
    l = leaders.loc[leaders.base.eq(base)].iloc[0]
    g = pairs.loc[pairs.base.eq(base)].sort_values('external_rank')
    records = [[integer(r.external_rank), r.peptide, num(r.predicted_score), num(r.observed_docking_score), num(r.signed_error), num(r.absolute_error)] for r in g.itertuples()]
    block = '### ' + base + ' — ' + l.config + '\n\n' + md(['Rank externo', 'Peptídeo', 'Score previsto', 'Score externo', 'Erro', 'Erro absoluto'], records)
    stats = (f'Média prevista {num(l.predicted_mean)}; média externa {pm(l.observed_mean, l.observed_sd)}; '
             f'mediana externa {num(l.observed_median)}; MAE {num(l.mae)}; RMSE {num(l.rmse)}; viés {num(l.bias)}; n=10.')
    t3_blocks.append(block + '\n\n' + stats)
    t3tex.append(('group', r'\textbf{' + base + '}: ' + tex_config(l)))
    t3tex.extend(('row', [esc(row[0]), r'\texttt{' + row[1] + '}'] + [esc(x) for x in row[2:]]) for row in records)
    t3tex.append(('note', esc(stats)))
t3 = '\n\n'.join(t3_blocks)
write('tabelas/tabela_03_peptideos_lideres.md', t3)

t4_headers = ['Base', 'Ranking AG*', 'Modelo/Descritor', 'Melhor externo', 'Média externa ± DP', 'N observado/selecionado', 'Ranking CV']
t4rows, t4tex = [], []
for base in BASES:
    for _, r in evolution.loc[evolution.base.eq(base)].sort_values(['ag_rank', 'config'], na_position='last').iterrows():
        pos = integer(r.ag_rank)
        row = [base, pos, r.config + (' (LÍDER PREDITIVO)' if r.predictive_leader else ''), num(r.observed_min),
               pm(r.observed_mean, r.observed_sd), integer(r.n) + '/10', integer(r.predictive_rank)]
        t4rows.append(['**' + x + '**' for x in row] if r.predictive_leader else row)
        tr = [base, pos, tex_config(r) + (' *' if r.predictive_leader else ''), num(r.observed_min),
              num(r.observed_mean) + r'\,$\pm$\,' + num(r.observed_sd), integer(r.n) + '/10', integer(r.predictive_rank)]
        t4tex.append([r'\textbf{' + x + '}' for x in tr] if r.predictive_leader else tr)
t4 = md(t4_headers, t4rows)
write('tabelas/tabela_04_ranking_evolutivo.md', t4 + '\n\n*Ranking descritivo do Top 10 original completo. ND: cobertura insuficiente para posição comparativa. Médias parciais permanecem identificadas por n. Uma configuração UESB tem um candidato já visto no treino; excluí-la não altera os líderes nem a posição do líder preditivo.')

t5_headers = ['Base', 'Líder preditivo', 'Líder AG descritivo', 'Posição AG do preditivo', 'Coincidiram?', 'Diferença média*']
t5rows, t5tex = [], []
for r in comparison.itertuples():
    t5rows.append([r.base, r.predictive_config, r.evolutionary_config, integer(r.predictive_ag_rank) + '/' + integer(r.ranked_models),
                   'Sim' if r.coincided else 'Não', num(r.mean_difference)])
    t5tex.append([r.base, tex_conf_name(r.predictive_config), tex_conf_name(r.evolutionary_config),
                  integer(r.predictive_ag_rank) + '/' + integer(r.ranked_models), 'Sim' if r.coincided else 'Não', num(r.mean_difference)])
t5 = md(t5_headers, t5rows)
write('tabelas/tabela_05_correspondencia.md', t5 + '\n\n* Média externa do líder preditivo menos a do líder AG descritivo, sempre no Top 10 original completo. Diferença positiva favorece numericamente o segundo, sem inferência estatística.')


def longtable(number, caption, headers, records, widths, size=8.7):
    spec = '@{}' + ''.join(r'>{\raggedright\arraybackslash}p{' + str(w) + r'\linewidth}' for w in widths) + '@{}'
    head = ' & '.join(headers) + r' \\\midrule'
    lines = [r'\setcounter{table}{' + str(number-1) + '}', r'{\fontsize{' + str(size) + '}{' + str(size+2.2) + r'}\selectfont\setlength{\tabcolsep}{3pt}',
             r'\begin{longtable}{' + spec + '}', r'\caption{' + caption + r'}\\', r'\toprule', head, r'\endfirsthead',
             r'\multicolumn{' + str(len(headers)) + r'}{c}{Tabela \thetable{} (continuação)}\\\toprule', head, r'\endhead', r'\bottomrule\endfoot']
    for row in records: lines.append(' & '.join(row) + r' \\')
    lines += [r'\end{longtable}}']
    return '\n'.join(lines)


write('tabelas/tabela_01_ranking_preditivo.tex', longtable(1,
    r'Ranking preditivo completo. Seleção original pelo menor RMSE médio de CV. Negrito: três primeiros por base; asterisco: líder. ND: hold-out não executado. DP entre 100 dobras correlacionadas.',
    ['Base', 'Pos. CV', 'Modelo', 'Representação', 'RMSE CV', 'DP CV', 'RMSE teste', '$R^2$ teste'],
    t1tex, [.065, .045, .065, .285, .10, .09, .11, .095], 8.3))
write('tabelas/tabela_02_lideres_preditivos.tex', longtable(2,
    r'Desempenho externo dos líderes preditivos. Top 10 original, dez candidatos observados por líder. Erros e posição AG são exploratórios; média e DP são entre candidatos, não entre execuções.',
    ['Base', 'Líder preditivo', 'RMSE CV', 'Melhor externo', 'Média externa $\pm$ DP', 'RMSE externo', 'Pos. AG'],
    t2tex, [.065, .245, .095, .105, .19, .105, .075], 9.1))
write('tabelas/tabela_04_ranking_evolutivo.tex', longtable(4,
    r'Ranking AG descritivo pela média externa do Top 10 original. Negrito e asterisco: líder preditivo. Somente cobertura 10/10 recebe posição; médias parciais são apresentadas com n e posição ND. Não é ranking de dez execuções.',
    ['Base', 'Pos. AG', 'Modelo + representação', 'Melhor externo', 'Média $\pm$ DP', 'N/10', 'Pos. CV'],
    t4tex, [.065, .06, .285, .105, .19, .075, .065], 8.4))
write('tabelas/tabela_05_correspondencia.tex', longtable(5,
    r'Correspondência entre líderes no Top 10 original completo. Diferença = média do líder preditivo menos média do líder AG descritivo. Valores positivos favorecem numericamente o segundo, sem teste de significância.',
    ['Base', 'Líder preditivo', 'Líder AG descritivo', 'Pos. AG do preditivo', 'Coincidiram?', 'Diferença média'],
    t5tex, [.065, .255, .20, .12, .11, .12], 9.0))
t3source = [r'\setcounter{table}{2}', r'{\small\setlength{\tabcolsep}{5pt}', r'\begin{longtable}{@{}>{\centering\arraybackslash}p{0.06\linewidth}>{\raggedright\arraybackslash}p{0.21\linewidth}*{4}{>{\raggedleft\arraybackslash}p{0.15\linewidth}}@{}}',
    r'\caption{Predições registradas e avaliações externas dos líderes. Dez candidatos de cada Top 10 original, ordenados pelo score externo. Erro = previsão menos observado. Nenhuma sequência destes três blocos estava no treino.}\\',
    r'\toprule Rank & Peptídeo & Previsto & Externo & Erro & Erro absoluto\\\midrule\endfirsthead',
    r'\multicolumn{6}{c}{Tabela III (continuação)}\\\toprule Rank & Peptídeo & Previsto & Externo & Erro & Erro absoluto\\\midrule\endhead',
    r'\bottomrule\endfoot']
for kind, value in t3tex:
    if kind == 'group': t3source.append(r'\multicolumn{6}{l}{' + value + r'}\\*\midrule')
    elif kind == 'note': t3source.append(r'\multicolumn{6}{p{0.94\linewidth}}{\footnotesize ' + value + r'}\\[8pt]')
    else: t3source.append(' & '.join(value) + r' \\*')
t3source += [r'\end{longtable}}']
write('tabelas/tabela_03_peptideos_lideres.tex', '\n'.join(t3source))

# Síntese obrigatória em três parágrafos, seguida da resposta integrada.
synthesis = []
for base in BASES:
    l = leaders.loc[leaders.base.eq(base)].iloc[0]
    c = comparison.loc[comparison.base.eq(base)].iloc[0]
    synthesis.append(
        f'**{base}:** o líder preditivo foi **{l.config}**, RMSE de CV {pm(l.cv_rmse, l.cv_sd)}. '
        f'Nos dez candidatos selecionados, o melhor score externo foi {num(l.observed_min)}, '
        f'a média {pm(l.observed_mean, l.observed_sd)} e a mediana {num(l.observed_median)}. '
        f'O MAE exploratório foi {num(l.mae)}, RMSE {num(l.rmse)} e viés {num(l.bias)}. '
        f'Ocupou a posição {integer(l.ag_rank)}/{integer(l.rank_cohort_size)} pela média externa; '
        f'{c.evolutionary_config} teve média {pm(c.evolutionary_external_mean, c.evolutionary_external_sd)}, '
        f'diferença descritiva de {num(c.mean_difference)}. Essa configuração estava na posição '
        f'{integer(c.evolutionary_predictive_rank)} de CV (RMSE {num(c.evolutionary_cv_rmse)}), '
        f'portanto foi inicialmente menos precisa. O menor RMSE externo no Top 10 completo foi de '
        f'{l.error_best_config} ({num(l.error_best_rmse)}), não do líder preditivo. '
        f'Existem dez buscas, mas apenas {integer(l.n_run_winners_external)}/10 vencedores preditos possuem docking; '
        'não há média externa completa das dez execuções.')
integrated = (
    f'Os líderes coincidiram em {int(comparison.coincided.sum())}/3 bases no ranking descritivo do Top 10 original. '
    f'O líder preditivo teve o menor RMSE externo exploratório em {int(leaders.leader_has_lowest_external_error.sum())}/3 bases. '
    'Assim, nesta amostra o menor RMSE de CV não foi suficiente para selecionar a configuração de melhor média externa '
    'dos candidatos. Isso não prova que o critério de CV seja inadequado em geral nem confirma qual surrogate maximiza '
    'o desempenho médio de buscas independentes. Essa segunda questão permanece inconclusiva pela cobertura incompleta '
    'por execução, seleção dos candidatos e incerteza de comparabilidade do oráculo. A recomendação para discussão é '
    'manter o RMSE como indicador preditivo e complementá-lo com qualidade externa, cobertura e dispersão das buscas, '
    'antes de consolidar a regra do baseline. Não se altera a seleção ou o protocolo nesta entrega.'
)

coverage_rows = []
for base in BASES:
    g = evolution.loc[evolution.base.eq(base)]
    incomplete = g.loc[~g.complete_top10].sort_values('config')
    coverage_rows.append(f'**{base}:** {int(g.n.sum())}/500 candidatos do Top 10 observados; '
                         f'{int(g.complete_top10.sum())}/50 configurações com cobertura completa. ' +
                         ('Incompletas: ' + '; '.join(f'{r.config} ({int(r.n)}/10)' for r in incomplete.itertuples()) + '.' if len(incomplete) else 'Nenhuma configuração incompleta.'))
coverage_text = '\n\n'.join(coverage_rows)

full_sections = []
for base in BASES:
    l = leaders.loc[leaders.base.eq(base)].iloc[0]
    g = cohorts.loc[cohorts.model_id.eq(l.model_id)]
    labels = {'top10_original_observado': 'Top 10 original observado', 'todos_pareados': 'Todos os pares associados',
              'todos_pareados_fora_treino': 'Todos os pares fora do treino', 'vencedores_execucoes_observados': 'Vencedores preditos com docking (cobertura parcial)'}
    stats_rows = [[labels[r.cohort], integer(r.n), num(r.predicted_min), num(r.predicted_mean), num(r.observed_min),
                   pm(r.observed_mean, r.observed_sd), num(r.observed_median), num(r.mae), num(r.rmse), num(r.bias)] for r in g.itertuples()]
    full_sections.append('### ' + base + '\n\n' + md(['Coorte', 'N', 'Melhor previsto', 'Média prevista', 'Melhor externo',
        'Média externa ± DP', 'Mediana externa', 'MAE*', 'RMSE*', 'Viés*'], stats_rows) + '\n\n' +
        f'O conjunto completo contém {int(l.full_n)} pares, dos quais {int(l.full_seen_training)} são sequências já vistas '
        'no treinamento. Essas referências reaproveitadas não representam novos peptídeos nem teste independente. '
        'As figuras dos líderes usam somente os dez candidatos originais fora do treino. '
        'Os conjuntos completos ficam separados para reproduzir as métricas exploratórias originalmente calculadas sobre todos os pares.')
full_text = '\n\n'.join(full_sections)
available_sections = []
for base in BASES:
    l = leaders.loc[leaders.base.eq(base)].iloc[0]
    g = available_summary.loc[available_summary.model_id.eq(l.model_id)]
    summary_rows = [[('Inclui referências de treino' if r.scope == 'referencias_AD_inclui_treino' else 'Somente fora do treino'),
                     integer(r.n_runs_with_any_observation) + '/10', str(int(r.available_min)) + '–' + str(int(r.available_max)),
                     pm(r.observed_mean, r.observed_sd), integer(r.n_distinct_selected)] for r in g.itertuples()]
    available_sections.append('### ' + base + '\n\n' + md(['Universo dentro do AD', 'Buscas com observação', 'N observado por busca (inclui zeros)',
        'Média dos melhores disponíveis ± DP', 'Sequências vencedoras distintas'], summary_rows))
available_text = (
    'A identificação da execução foi conferida diretamente nos três `ga_evaluations.csv`, incluindo previsão, sequência, '
    'modelo, domínio de aplicabilidade e conjunto de execuções. Para cada busca, escolheu-se posteriormente o menor '
    'score observado entre seus candidatos com docking. Isso é diferente de avaliar o vencedor originalmente previsto. '
    'A contagem de candidatos observados varia por busca; uma busca sem observação permanece ausente. Esses resumos '
    '**não recebem ranking comparativo**, mesmo quando uma configuração possui dez buscas cobertas, pois o número '
    'de candidatos observados e o orçamento do oráculo não são uniformes. A média parcial não representa dez buscas. '
    'Repetir uma referência em buscas diferentes não cria avaliações independentes do docking.\n\n' +
    '\n\n'.join(available_sections) + '\n\n' +
    'Todos os modelos e execuções constam em [melhor_observado_disponivel_por_execucao.csv](tabelas/melhor_observado_disponivel_por_execucao.csv) '
    'e [estatisticas_melhores_disponiveis_por_execucao.csv](tabelas/estatisticas_melhores_disponiveis_por_execucao.csv). '
    'Para os líderes, nem a versão fora do treino tem cobertura completa: 5/10, 3/10 e 2/10 buscas.'
)

correlation_text = '; '.join(f'{r.base}: ρ={num(r.spearman)} (n={int(r.n)})' for r in correlations.itertuples())
sensitivity_text = (
    'A agregação muda a pergunta. Usar todos os pares associados sem controlar seleção e quantidade '
    'gera posições 14/50, 33/50 e 33/50 para os líderes; as respectivas médias são −217.007, −145.098 e −148.954. '
    'Esses conjuntos incluem referências de menor comprimento e sequências de treino, com quantidades desiguais. '
    'Não são usados para eleger o líder evolutivo. Excluir a única configuração UESB cujo Top 10 contém '
    'uma sequência de treino mantém o líder AG BR_AAC e a posição 5 do líder preditivo (agora entre 49 configurações). '
    'Em contraste, a Tabela V da entrega anterior em `figuras_tabelas_experimentos/` escolhia os dez menores scores '
    'já observados de cada conjunto completo, retrospectivamente pelo oráculo. Aqui a lista é a original por previsão. '
    'Essas estatísticas não são intercambiáveis, mesmo quando alguns números coincidem. '
    'Os dados de sensibilidade estão em `tabelas/sensibilidade_agregacoes.csv`.'
)
FIGURES = [
    ('figura_01_predicao_validacao_lideres', 'Predição versus avaliação externa dos líderes',
     'Top 10 original, n=10 por líder, todas as sequências fora do treino. Previsões armazenadas no AG; scores externos rank 1. Linha tracejada: identidade. MAE e RMSE são exploratórios, com protocolos UNVERIFIED.'),
    ('figura_02_qualidade_final_lideres', 'Qualidade final dos candidatos dos líderes',
     'Scores externos dos dez candidatos originais. Estrela: melhor score; linha vertical: média. DP entre candidatos, não entre execuções independentes. Escala comum apenas para leitura, sem comparação entre bases.'),
    ('figura_03_rmse_qualidade_evolutiva', 'RMSE inicial e qualidade evolutiva descritiva',
     'Cada ponto representa uma configuração com Top 10 completo: 50, 45 e 48 nas bases respectivas. Azul: líder preditivo; verde: melhor média externa. Correlação de Spearman apenas exploratória; não há teste de significância. Escalas X diferem por base.'),
    ('figura_04_mudanca_ranking', 'Mudança de posição entre os critérios',
     'Ranking de CV original entre 50 configurações e ranking AG descritivo entre configurações com Top 10 completo. Azul destaca o líder preditivo; verde destaca o líder AG descritivo. Configurações incompletas não recebem posição AG.'),
    ('figura_05_comparacao_lideres', 'Comparação direta dos líderes',
     'Média externa e DP amostral dos dez candidatos originais de cada configuração. Azul: líder preditivo; verde: líder AG descritivo. Barras são dispersão dos candidatos, não intervalo de confiança nem DP de dez buscas.')]


def md_figure(i):
    name, title, caption = FIGURES[i-1]
    return f'### Figura {i} — {title}\n\n![{title}](figuras/{name}.png)\n\n{caption}'


main = [
    '# Líderes preditivos e desempenho na otimização evolutiva',
    'Análise retrospectiva das bases UESB, LHS e Random. Apenas resultados existentes; sem artigos externos, novos treinos, inferência, AG ou docking.',
    '## Resposta principal', integrated,
    '## Tabela II — Desempenho final dos líderes preditivos', t2,
    'Top 10 original, n=10 por configuração. RMSE externo e ranking AG são exploratórios. O DP é entre candidatos. O ranking se restringe à cobertura completa.',
    '## Desempenho dos líderes preditivos após validação externa', *synthesis,
    md_figure(1), md_figure(2),
    '## Tabela III — Predições e avaliações externas dos líderes', BIAS, t3,
    'Na LHS, os dez candidatos têm a mesma previsão registrada (−216.631), enquanto o score externo varia de −249.864 a −214.282. Na Random, há apenas três níveis de previsão no Top 10 do líder. Essas previsões pouco diferenciadas entre candidatos contrastam com a dispersão observada no oráculo; não se infere a causa desse comportamento sem análise adicional.',
    '## Conjuntos completos e vencedores por execução', full_text,
    'Os números parciais de vencedores por execução não são estimativas sem viés da média das dez buscas: a ausência de docking pode depender da seleção. O mesmo candidato pode reaparecer em várias buscas; reutilizar um score não cria replicações independentes do docking.',
    '## Melhores scores observados disponíveis por execução', available_text,
    '## Tabela V — Correspondência entre os líderes', t5,
    'Diferença = média do líder preditivo menos média do líder AG descritivo, sempre em Top 10 originais completos. Todas as diferenças são descritivas.',
    md_figure(5), md_figure(3), 'Correlações: ' + correlation_text + '. Configurações compartilham dados, candidatos e famílias de descritores; não se usam p-valores ou alegações causais.', md_figure(4),
    '## Método e comparabilidade', METHODOLOGY, COHORT, LIMIT, BIAS,
    '## Cobertura e configurações sem posição comparativa', coverage_text,
    'A configuração UESB RF_AAC_CKSNAP_k5 contém uma sequência de treino no Top 10; nenhum dos três líderes contém sequências de treino no Top 10. Os CSVs preservam essas flags. Orçamentos de avaliações surrogate variam com cache; consultas inéditas de docking por busca não estão documentadas. Mesmo número de candidatos não comprova orçamento externo equivalente.',
    '## Sensibilidade à unidade de análise', sensitivity_text,
    '## Tabela I — Ranking dos modelos surrogate', 'Negrito: três melhores de cada base; LÍDER identifica a escolha original. ND significa que o hold-out não foi executado.', t1,
    '## Tabela IV — Ranking evolutivo por base', 'Ranking descritivo do Top 10 original. ND: avaliação externa incompleta; a média parcial não recebe posição AG. O líder preditivo está em negrito.', t4,
    '## Conclusão geral e decisões para o baseline', integrated,
    'Antes de usar essas evidências para uma decisão definitiva, é necessário confirmar receptor, preparo, sítio e referência rank 1 do oráculo; distinguir candidatos novos de referências reaproveitadas; definir cobertura/orçamento comparáveis e a unidade de avaliação por execução. Essas são condições para interpretação, não experimentos realizados nesta entrega.',
    '## Arquivos e reprodução',
    'Fontes, IDs, seeds e hashes: [rastreabilidade.md](rastreabilidade.md). Resultados individuais completos: [CSV dos líderes](tabelas/lideres_todos_pares_originais.csv). Vencedores por busca: [CSV](tabelas/vencedores_por_execucao.csv). Scripts em `scripts/`; LaTeX em `predicao_vs_otimizacao.tex`. As figuras têm PDF vetorial e PNG em 600 dpi.'
]
write('relatorio_predicao_vs_ag.md', '\n\n'.join(main))

detailed = ['# Avaliação externa dos líderes preditivos', LIMIT, BIAS, '## Resumo dos líderes', t2]
for base, paragraph in zip(BASES, synthesis):
    l = leaders.loc[leaders.base.eq(base)].iloc[0]
    rr = runs.loc[runs.model_id.eq(l.model_id)].sort_values('run')
    detailed += ['## ' + base, paragraph,
        f'ID do modelo: `{l.model_id}`. Dez buscas com {int(l.n_distinct_run_winners)} vencedores preditos distintos; '
        f'melhor previsão entre todos os vencedores {num(rr.ga_recorded_prediction.min())}, média prevista das dez buscas {num(l.run_mean_predicted)}. '
        'Essa média prevista por busca é distinta da média prevista do Top 10.',
        t3_blocks[BASES.index(base)], full_sections[BASES.index(base)],
        '### Vencedores preditos de cada execução (não escolhidos pelo oráculo)',
        md(['Execução', 'Seed', 'Peptídeo vencedor', 'Previsão registrada', 'Score externo'],
           [[int(r.run), int(r.seed), r.best_peptide, num(r.ga_recorded_prediction), num(r.observed_docking_score)] for r in rr.itertuples()]),
        'ND indica ausência de score externo, não resultado desfavorável. Não se preenche o dado ausente com previsão. '
        'As estatísticas parciais ficam separadas e não recebem ranking por execução.',
        '### Todos os pares associados',
        'O arquivo [lideres_todos_pares_originais.csv](tabelas/lideres_todos_pares_originais.csv) preserva todos os registros, '
        'incluindo sequência, flags de treino/AD, referência original e previsão. Cada par do Top 10 também contém a posição '
        'original por previsão e a posição posterior por score externo em [tabela_03_peptideos_lideres.csv](tabelas/tabela_03_peptideos_lideres.csv).']
detailed += ['## Melhores scores observados disponíveis por execução', available_text,
             '## Conclusão integrada', integrated, '## Critério e fontes', METHODOLOGY, COHORT, '[Rastreabilidade e reprodução](rastreabilidade.md).']
write('avaliacao_externa_lideres.md', '\n\n'.join(detailed))

# Documento para reunião: líderes primeiro; rankings completos nos apêndices.
def tex_figure(i):
    name, title, caption = FIGURES[i-1]
    return ('\\begin{center}\\begin{minipage}{\\linewidth}\n\\centering\\includegraphics[width=\\linewidth]{figuras/' + name + '.pdf}\n'
            '\\setcounter{figure}{' + str(i-1) + '}\\captionof{figure}{' + esc(caption) + '}\n\\end{minipage}\\end{center}')


opening = [r'\textbf{' + esc(r.base) + ':} ' + tex_config(r) + ' teve RMSE de CV ' + num(r.cv_rmse) +
           ', melhor score externo ' + num(r.observed_min) + ', média ' + num(r.observed_mean) + r' $\pm$ ' + num(r.observed_sd) +
           ', RMSE externo exploratório ' + num(r.rmse) + ' e posição AG ' + integer(r.ag_rank) + '/' + integer(r.rank_cohort_size) + '.'
           for _, r in leaders.iterrows()]
tex = [r'''\documentclass[10pt,journal,onecolumn]{IEEEtran}
\usepackage[T1]{fontenc}
\usepackage[utf8]{inputenc}
\usepackage[brazil]{babel}
\usepackage{booktabs,longtable,array,graphicx,caption,multirow,siunitx}
\captionsetup[table]{name=Tabela,font=small,labelfont=sc,textfont=sc,labelsep=newline,justification=centering}
\captionsetup[figure]{name=Figura,font=footnotesize,labelsep=period,justification=justified}
\renewcommand{\thetable}{\Roman{table}}
\setlength{\LTpre}{6pt}\setlength{\LTpost}{8pt}
\setlength{\emergencystretch}{2em}
\begin{document}
\begin{center}{\LARGE Líderes preditivos e desempenho no AG}\\[5pt]
{\large UESB, LHS e Random}\\[4pt]
Análise retrospectiva para o grupo de pesquisa\end{center}
\section*{Desempenho dos líderes preditivos após validação externa}
\noindent\textbf{Resultado principal:} em nenhuma das três bases o líder de CV coincidiu com a melhor média externa do Top 10 original completo. Nenhum líder preditivo teve o menor RMSE externo exploratório. A média externa das dez buscas permanece indisponível por cobertura incompleta.
''', *opening,
    r'\input{tabelas/tabela_02_lideres_preditivos.tex}',
    r'\section*{Como interpretar}',
    r'Os rankings AG e os erros externos são \textbf{exploratórios}. Os protocolos HPEPDOCK/ITScore são \texttt{UNVERIFIED}, sem equivalência formal ao treino. A seleção principal é o Top 10 salvo por previsão, não os dez menores scores escolhidos posteriormente pelo oráculo. Média e DP descrevem candidatos, não execuções independentes. Não há hold-out.',
    r'\noindent Os vencedores preditos têm docking em somente 4/10, 2/10 e 2/10 buscas dos líderes de UESB, LHS e Random. Não é possível concluir qual modelo teve a melhor média externa de dez buscas. A leitura privilegia os líderes; as Tabelas I e IV completas estão nos apêndices.',
    r'\clearpage\section*{Previsões confrontadas com o oráculo}', tex_figure(1), tex_figure(2),
    r'\clearpage\section*{Resultados individuais dos líderes}', r'\input{tabelas/tabela_03_peptideos_lideres.tex}',
    r'\noindent Os dez melhores observados entre todos os pares de cada líder coincidem, neste caso, com os dez originalmente selecionados. As estatísticas completas de 11, 23 e 23 pares são preservadas separadamente e não substituem as métricas do Top 10.',
    r'\clearpage\section*{Correspondência entre liderança preditiva e qualidade dos candidatos}',
    r'\input{tabelas/tabela_05_correspondencia.tex}', tex_figure(5),
    r'\noindent Os líderes AG descritivos BR + AAC, BR + AAC + AAL e BR + AAL estavam nas posições 18, 17 e 19 de CV em suas respectivas bases. Modelos inicialmente menos precisos produziram conjuntos selecionados com médias externas numericamente melhores, sem demonstração de significância.',
    r'\clearpage\section*{Relação entre os rankings}', tex_figure(3), tex_figure(4),
    r'\noindent As correlações não demonstram causalidade nem validam a escolha do mínimo de CV. Dobras, modelos e candidatos compartilham dados; não são réplicas independentes. Rankings são internos a cada base e condicionados ao protocolo externo ainda não certificado.',
    r'\clearpage\section*{Conjuntos completos e cobertura}',
]
for base in BASES:
    l = leaders.loc[leaders.base.eq(base)].iloc[0]
    f = cohorts.loc[cohorts.model_id.eq(l.model_id) & cohorts.cohort.eq('todos_pareados')].iloc[0]
    new = cohorts.loc[cohorts.model_id.eq(l.model_id) & cohorts.cohort.eq('todos_pareados_fora_treino')].iloc[0]
    part = cohorts.loc[cohorts.model_id.eq(l.model_id) & cohorts.cohort.eq('vencedores_execucoes_observados')].iloc[0]
    a = available_summary.loc[available_summary.model_id.eq(l.model_id) & available_summary.scope.eq('novos_AD')].iloc[0]
    tex += [r'\subsection*{' + base + '}',
        f'O conjunto completo contém {int(f.n)} pares ({int(l.full_seen_training)} sequências já vistas no treino). '
        f'Média prevista {num(f.predicted_mean)}; melhor previsto {num(f.predicted_min)}; '
        f'média externa {num(f.observed_mean)} $\\pm$ {num(f.observed_sd)}, mediana {num(f.observed_median)}, '
        f'MAE {num(f.mae)}, RMSE {num(f.rmse)} e viés {num(f.bias)}. '
        f'Restringindo a sequências fora do treino: n={int(new.n)}, média externa {num(new.observed_mean)} $\\pm$ {num(new.observed_sd)}, '
        f'RMSE {num(new.rmse)}. Vencedores preditos com docking: {int(part.n)}/10, média externa parcial '
        f'{num(part.observed_mean)} $\\pm$ {num(part.observed_sd)}. Não há média externa completa por execução.',
        f'Escolhendo posteriormente o melhor score disponível por busca entre candidatos fora do treino e dentro do AD: '
        f'{int(a.n_runs_with_any_observation)}/10 buscas cobertas, média parcial {num(a.observed_mean)} $\\pm$ {num(a.observed_sd)} '
        f'({int(a.available_min)} a {int(a.available_max)} candidatos observados por busca, incluindo zeros). '
        'Essa média não é a do vencedor previsto nem representa as dez buscas; não recebe ranking.']
tex += [r'\subsection*{Cobertura da comparação principal}',
    r'Existem 500 candidatos selecionados por base: 500 observados na UESB, 492 na LHS e 498 na Random. Somente 50, 45 e 48 configurações, respectivamente, têm cobertura 10/10 e recebem posição AG. As sete configurações incompletas aparecem na Tabela IV com posição ND. RF + AAC + CKSNAP$_5$ na UESB inclui uma sequência de treino; excluí-la mantém os líderes e a posição do líder preditivo.',
    r'\subsection*{Diferenciação entre candidatos}',
    r'Na LHS, os dez candidatos do líder têm a mesma previsão registrada (-216.631), enquanto o score externo varia de -249.864 a -214.282. Na Random, há apenas três níveis de previsão no Top 10 do líder. O agrupamento das previsões contrasta com a dispersão externa; os registros não determinam a causa desse comportamento.',
    r'\subsection*{Conclusão para decisão}',
    r'Houve 0/3 coincidências entre o líder de CV e a melhor média externa dos candidatos. Isso justifica discutir indicadores complementares de qualidade externa, cobertura e dispersão, preservando o RMSE como medida preditiva. A liderança evolutiva média entre execuções permanece inconclusiva. Não se muda o protocolo do framework nesta análise.',
    r'\noindent A associação não prova melhoria sobre o treino ou entre bases, e o orçamento de consultas inéditas ao oráculo não está documentado. Referências reutilizadas não equivalem a novos dockings. As médias de conjuntos completos, Top 10 e vencedores por execução respondem a perguntas distintas.',
    r'\clearpage\section*{Apêndice: ranking preditivo completo}', r'\input{tabelas/tabela_01_ranking_preditivo.tex}',
    r'\clearpage\section*{Apêndice: ranking AG descritivo completo}', r'\input{tabelas/tabela_04_ranking_evolutivo.tex}',
    r'\noindent Reprodução: scripts e CSVs deste diretório. O documento de rastreabilidade identifica as fontes, os IDs, as seeds, as fórmulas e os hashes. Não se executou treino, inferência, busca genética ou docking novo.',
    r'\end{document}']
write('predicao_vs_otimizacao.tex', '\n\n'.join(tex))

trace = ['# Rastreabilidade: predição versus otimização',
    '## Escopo', METHODOLOGY, COHORT, LIMIT, BIAS,
    'O diretório `analises/predicao_vs_otimizacao/` não existia no início desta tarefa. Foram consultados o relatório baseline anterior e, como fontes primárias, os CSVs e JSONs experimentais. Não há uso de dados ou conclusões de artigos externos.',
    '## Mapa dos elementos',
    md(['Elemento', 'Origem / cálculo'], [
        ['Tabela I', 'surrogate_cv_summary.csv; ordenação rmse_mean/config, conferida nos folds; campos de teste ND.'],
        ['Tabela II', 'Líder original de cada grade; métricas do Top 10 original pareado com external_validation_peptides.csv; mesma agregação do ranking IV.'],
        ['Tabela III', 'model_id + peptide exatos; score previsto do Top 10 confere com registro externo; ordenação posterior somente para exibir os dez candidatos já selecionados.'],
        ['Tabela IV', 'Top 10 por previsão original, sem escolher novos candidatos pelo score externo. Ranking de média rank1 só com cobertura 10/10.'],
        ['Tabela V', 'Junção dos líderes de I e IV; diferença de médias da mesma coorte Top 10 completa.'],
        ['Figuras 1–2', '30 pares dos líderes, todos fora do treino e dentro do AD. Mesmo conjunto da Tabela III.'],
        ['Figuras 3–5', 'Médias do Top 10 completo e ranking CV original. Não usam previsões de treino ou novas inferências.'],
        ['Vencedores por execução', 'ga_runs.csv: best_peptide e previsão antes da avaliação externa; junção exata com docking, mantendo ausências.'],
        ['Conjuntos completos', 'Todos os 11/23/23 pares dos líderes; métricas recalculadas e conferidas com evaluation_set=all e exploratory_* nos relatórios externos.']]),
    '## Identificadores e caminhos']
source_manifest = json.loads((OUT / 'evidencias/fontes_sha256.json').read_text(encoding='utf-8'))
for base in BASES:
    l = leaders.loc[leaders.base.eq(base)].iloc[0]
    # Diretórios do modelo obtidos dos arquivos originais, sem carregar bundle.
    cv_source = next(r['path'] for r in source_manifest if r['path'].endswith('/surrogate_cv_summary.csv') and l.model_id in pd.read_csv(ROOT / r['path']).model_id.values)
    ga_source = next(r['path'] for r in source_manifest if r['path'].endswith('/ga_runs.csv') and l.model_id in pd.read_csv(ROOT / r['path']).model_id.values)
    external_source = full.loc[full.base.eq(base), 'source_file'].iloc[0]
    trace += ['### ' + base, f'- Líder: `{l.config}`; model_id `{l.model_id}`.\n- CV: `{cv_source}`.\n- AG: `{ga_source}`.\n- Externo: `{external_source}`.\n- Dez seeds e vencedores: `tabelas/vencedores_por_execucao.csv`, filtro pelo model_id.\n- Previsões/observações e índice original: `tabelas/tabela_03_peptideos_lideres.csv` e `lideres_todos_pares_originais.csv`.']
trace += ['## Cobertura', coverage_text,
    'O pareamento de todo vencedor de execução usa `(model_id,best_peptide)` com `(model_id,peptide)`. Não se escolhe retrospectivamente outro candidato com docking para representar uma execução ausente. Há apenas uma configuração com dez vencedores cobertos em LHS e uma em Random; nenhuma em UESB. Isso não permite um ranking completo entre buscas.',
    '## Fórmulas',
    '- Média externa = soma dos scores observados / n.\n- DP amostral = sqrt[soma((score−média)²)/(n−1)].\n- MAE = média(|previsão−observado|).\n- RMSE = raiz(média((previsão−observado)²)).\n- Viés = média(previsão−observado).\n- Diferença entre líderes = média preditivo − média líder AG descritivo, na mesma seleção Top 10.\n- Spearman usa ranks médios para empates de valores, apenas exploratoriamente, sem p-valor ou inferência.',
    '## Coortes e sensibilidade', sensitivity_text,
    '## Melhor observação disponível em cada execução', available_text,
    'As médias completas incluem sequências já vistas no treino: 0/11 na UESB, 12/23 na LHS e 13/23 na Random. Isso é mantido como diagnóstico dos registros completos, não como generalização externa. Os dez candidatos de cada líder não estão no treino. Nenhum ponto desses conjuntos de treino é inserido nas figuras 1 e 2.',
    '## Artefatos e reprodução',
    '1. `.venv/Scripts/python.exe -B scripts/analysis/predicao_vs_otimizacao/analisar.py`\n2. `.venv/Scripts/python.exe -B scripts/analysis/predicao_vs_otimizacao/melhores_disponiveis.py`\n3. `.venv/Scripts/python.exe -B scripts/analysis/predicao_vs_otimizacao/documentar.py`\n4. `& scripts/analysis/predicao_vs_otimizacao/compilar.ps1`\n5. `.venv/Scripts/python.exe -B scripts/analysis/predicao_vs_otimizacao/verificar.py`\n\nOs scripts não importam sagapep, sklearn ou joblib, não carregam bundles e não chamam treino/inferência/AG/docking. NumPy, pandas, SciPy e matplotlib são usados somente para estatística e composição; as versões ficam em evidencias/ambiente.json. Tectonic, XeLaTeX ou pdfLaTeX compilam o documento. Figuras em PDF vetorial e PNG 600 dpi.',
    '## Preservação e versionamento',
    'Resultados, dados, modelos e artefatos históricos permanecem preservados. A documentação é candidata 0.8.3, sem publicação ou movimentação de tags. A entrada Unreleased e os metadados de versão seguem AGENTS.md/CONTRIBUTING.md: as únicas mudanças em pyproject.toml, src/sagapep/cli.py e src/sagapep/artifacts.py substituem a identificação 0.8.2 por 0.8.3. Não há alteração metodológica nem regravação de modelos históricos. A suíte integral contém treinos/AG sintéticos e não é executada nesta tarefa; as verificações aplicáveis de métricas e a auditoria independente são registradas separadamente. O CI de integração permanece pendente.',
    '## Hashes e verificações',
    '`evidencias/fontes_sha256.json` contém SHA-256, tamanho e caminho de todas as fontes efetivamente lidas. `evidencias/verificacoes_dados.json` registra as verificações internas. `evidencias/verificacao_final.json` registra o recálculo independente e a preservação. As fontes ficam intactas; os CSVs derivados usam 17 algarismos significativos, e o documento exibe três casas decimais (half-up na composição textual, evitando mudança de direção em empates após serialização). As alterações de versão são verificadas restaurando somente o texto 0.8.2 e comparando o SHA-256 com o manifesto anterior.',
    '## Revisão final da entrega',
    'A composição de 09/11/2026 tem 12 páginas, cinco tabelas e cinco figuras. As páginas foram renderizadas e inspecionadas; o log LaTeX não contém Overfull ou Underfull. Foram aprovadas 205 verificações do gerador, 188 da auditoria independente e nove testes existentes de métricas (test_static_baseline.ExternalMetricsTests e test_external_analysis.NumericalAnalysisTests), sem treinos ou buscas. Três verificações adicionais confirmam a associação de sequências às execuções diretamente nos ga_evaluations.csv. O log dos testes está em evidencias/testes_metricas.log; a revisão do PDF, em evidencias/revisao_pdf.json. As 41 fontes primárias e os três ga_evaluations.csv complementares permanecem iguais por SHA-256; os hashes complementares estão em evidencias/fontes_melhores_execucoes_sha256.json. Dos 2.075 arquivos do manifesto anterior, 2.072 são integralmente preservados, e três diferem exclusivamente pela identificação da candidata 0.8.3. A suíte integral e o CI de integração permanecem pendentes, sem declaração de release publicada.'
]
write('rastreabilidade.md', '\n\n'.join(trace))
print('Dois relatórios Markdown, cinco tabelas em Markdown/LaTeX e documento principal LaTeX compostos.')
