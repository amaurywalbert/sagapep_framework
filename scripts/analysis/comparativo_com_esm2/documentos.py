"""Relatórios e tabelas LaTeX: extensão dos três conjuntos analíticos anteriores."""
from pathlib import Path
from decimal import Decimal,ROUND_HALF_UP
import json
import pandas as pd
ROOT=Path(__file__).resolve().parents[3];OUT=ROOT/'analises/comparativo_com_esm2'
BASES=['UESB','LHS','Random'];MODELS=['BR','RF','KNN','SVR','MLP']
REPS=['AAC','AAL','CKSNAP_k5','CKSAAGP_k1','AAC+AAL','AAC+CKSNAP_k5','AAC+CKSAAGP_k1','AAL+CKSNAP_k5','AAL+CKSAAGP_k1','CKSNAP_k5+CKSAAGP_k1','esm2_vinicius']
def load(n):return pd.read_csv(OUT/'dados'/n)
cv=load('ranking_preditivo.csv');ag=load('ranking_ag_top10_original.csv');leaders=load('lideres_ampliados.csv');lp=load('lideres_peptideos.csv')
comparison=load('correspondencia_lideres.csv');changes=load('mudanca_lideres.csv');stats_base=load('estatisticas_bases.csv')
paired=load('comparacao_por_regressor.csv');cohorts=load('estatisticas_coortes.csv');available=load('melhores_disponiveis_resumos.csv')
external=load('pares_externos_completos.csv');runs=load('execucoes_vencedores.csv');posthoc=load('top10_observado_posthoc.csv');poststats=load('top10_posthoc_resumos.csv')
params=pd.read_csv(OUT/'dados/hiperparametros_fixos.csv',keep_default_na=False);gi=load('inventario_ag.csv');ei=load('inventario_docking.csv');domain=load('dominio_aplicabilidade.csv')
meta=json.loads((OUT/'dados/metadados_modelos.json').read_text(encoding='utf-8'))
def write(name,s):
    p=OUT/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(s+'\n',encoding='utf-8')
def num(x,n=3):return 'ND' if pd.isna(x) else str(Decimal(str(x)).quantize(Decimal('1').scaleb(-n),rounding=ROUND_HALF_UP))
def integer(x):return 'ND' if pd.isna(x) else str(int(x))
def pm(a,b):return num(a)+' ± '+num(b)
def esc(s):return str(s).replace('\\',r'\textbackslash{}').replace('_',r'\_').replace('%',r'\%').replace('&',r'\&').replace('#',r'\#').replace('±',r'$\pm$').replace('×',r'$\times$').replace('−',r'$-$').replace('²',r'$^2$').replace('c731040fcd8d73dceaa04b0a8e6329b345b0f5df',r'c731040fcd8d73dceaa0\allowbreak{}4b0a8e6329b345b0f5df')
def desc(s,tex=False):
    return s.replace('esm2_vinicius','ESM-2').replace('CKSNAP_k5',r'CKSNAP$_5$' if tex else 'CKSNAP(5)').replace('CKSAAGP_k1',r'CKSAAGP$_1$' if tex else 'CKSAAGP(1)').replace('+',' + ')
def config(r,tex=False):return r['model']+' + '+desc(r['descriptors'],tex)
def conf_name(c,tex=False):return config(cv.loc[cv.config.eq(c)].iloc[0],tex)
def md(headers,rows):return '\n'.join(['| '+' | '.join(headers)+' |','| '+' | '.join(['---']*len(headers))+' |']+['| '+' | '.join(str(v) for v in row)+' |' for row in rows])
def table_tex(caption,headers,rows,widths=None,number=None,size=8.7):
    spec='@{}'+(''.join(r'>{\raggedright\arraybackslash}p{'+str(w)+r'\linewidth}' for w in widths) if widths else 'l'*len(headers))+'@{}'
    head=' & '.join(headers)+r' \\\midrule'
    lines=([r'\setcounter{table}{'+str(number-1)+'}'] if number else [])+[r'{\fontsize{'+str(size)+'}{'+str(size+2.2)+r'}\selectfont\setlength{\tabcolsep}{3pt}',
        r'\begin{longtable}{'+spec+'}',r'\caption{'+caption+r'}\\',r'\toprule',head,r'\endfirsthead',
        r'\multicolumn{'+str(len(headers))+r'}{c}{Tabela \thetable{} (continuação)}\\\toprule',head,r'\endhead',r'\bottomrule\endfoot']
    lines+=[' & '.join(r)+r' \\' for r in rows]+[r'\end{longtable}}'];return '\n'.join(lines)
PREAMBLE=r'''\documentclass[10pt,journal,onecolumn]{IEEEtran}
\usepackage[T1]{fontenc}
\usepackage[utf8]{inputenc}
\usepackage[brazil]{babel}
\usepackage{booktabs,longtable,array,caption,graphicx,multirow,siunitx}
\captionsetup[table]{name=Tabela,font=small,labelfont=sc,textfont=sc,labelsep=newline,justification=centering}
\captionsetup[figure]{name=Figura,font=footnotesize,labelsep=period,justification=justified}
\renewcommand{\thetable}{\Roman{table}}
\setlength{\LTpre}{6pt}\setlength{\LTpost}{8pt}\setlength{\emergencystretch}{2em}
\sisetup{detect-weight=true,detect-family=true,mode=text,output-decimal-marker={.},group-digits=false}
\newcommand{\score}[1]{\tablenum[table-format=-3.3]{#1}}
\newcommand{\cvcell}[4]{\shortstack{$#1\pm#2\;/ $\\$#3\pm#4$}}
\newcommand{\bestcv}[4]{{\boldmath\cvcell{#1}{#2}{#3}{#4}}}
\begin{document}
'''
def title(t):return r'\begin{center}{\LARGE '+t+r'}\\[5pt]{\large UESB, LHS e Random}\\[4pt]Edição ampliada com ESM-2 - 11/11/2026\end{center}'
FIGS={
1:('01_distribuicao_scores','Distribuição dos scores das mesmas três bases. Violinos horizontais com KDE gaussiana/Scott, quartis 25%, 50% e 75% e pontos reais. Escala comum; nenhuma amostra foi acrescentada aos datasets.'),
2:('02_observado_previsto_oof','Previsões OOF armazenadas dos líderes ampliados BR + ESM-2, na CV 10×10. São 2.950 pontos em UESB e 2.960 em cada base curta. R² OOF agrupado é distinto da média de R² das dobras. Não é hold-out ou previsão do ajuste final.'),
3:('03_predicao_validacao_lideres','Top 10 originalmente selecionado pela previsão do AG, n=10 por líder BR + ESM-2, todas as sequências fora do treino. Referência externa rank 1; linha tracejada de identidade. MAE e RMSE são diferenças exploratórias sob protocolos UNVERIFIED.'),
4:('04_qualidade_final_lideres','Scores externos dos dez candidatos originais de cada líder. Estrela: menor score; linha vertical: média. DP entre candidatos, não entre dez execuções independentes. Escala comum não implica comparabilidade entre bases.'),
5:('05_rmse_qualidade_evolutiva','RMSE de CV versus média externa do Top 10 original completo. Cinza: representações tradicionais; verde azulado: ESM-2. Destaques identificam os líderes; roxo indica coincidência. Apenas 55/50/53 configurações completas recebem posição AG. Spearman exploratório, sem teste de significância.'),
6:('06_mudanca_ranking','Posições na CV entre 55 configurações e no ranking AG descritivo entre aquelas com Top 10 completo. Roxo: ambos os líderes; azul: líder de CV; verde: líder AG descritivo. A mudança da coorte de ranking não altera as métricas históricas.'),
7:('07_comparacao_lideres','Média externa e DP amostral do Top 10 original. Quando os líderes coincidem, uma única configuração é exibida. Barras não são intervalos de confiança ou dispersão entre buscas.'),
8:('08_comparacao_cv_por_regressor','ESM-2 versus a melhor representação tradicional de cada regressor, dentro da mesma base. Escalas verticais por base. Comparação de pipelines completos; ESM-2 usa StandardScaler e a família tradicional conserva o pré-processamento histórico. Não houve tuning.'),
9:('09_convergencia_prevista_ag','Média e DP do melhor fitness previsto em dez buscas por modelo. Compara o antigo líder tradicional e o novo BR + ESM-2. Não é score externo de docking; diferenças de escala entre surrogates impedem eleger qualidade externa pela curva.')}
def figure(i,prefix='figuras/',width='\\linewidth',number=None):
    stem,caption=FIGS[i]
    return r'\begin{center}\begin{minipage}{'+width+'}\centering\includegraphics[width=\linewidth]{'+prefix+stem+'.pdf}\n'+(r'\setcounter{figure}{'+str(number-1)+'}' if number else '')+r'\captionof{figure}{'+esc(caption).replace('×',r'$\times$').replace('R²',r'$R^2$')+r'}\end{minipage}\end{center}'
def mdfig(i,prefix='figuras/'):
    stem,caption=FIGS[i];return f'![Figura {i}]({(OUT/prefix/(stem+".png")).as_posix()})\n\n'+caption

METHOD=('Foram reunidas três grades tradicionais de 50 modelos e três grades ESM-2 de cinco modelos: '
    '55 combinações por base, 165 na grade ampliada. O treino LHS AAC inicial repete cinco resultados e não é réplica. '
    'A campanha LHS optimization_20261110T143616_0ccea6f808b7 está incompleta, sem ga_runs.csv; a concluída e associada ao docking é optimization_20261110T151310_85f7609f2d5b. '
    'Há seis campanhas AG concluídas, 1.650 buscas com dez seeds por modelo. Os dados originais não mudam: UESB n=295, LHS/Random n=296. '
    'O critério preditivo permanece menor RMSE médio de CV, com config para desempate. A aplicação desse critério à grade ampliada é separada da escolha histórica entre 50 modelos.')
PROTOCOL=('As seis grades usam CV aleatória 10×10, seed 42, sem hold-out (test_fraction=0, test_rows vazio). '
    'Os fingerprints e as associações fold/linha/observado/sequência conferem exatamente entre ESM-2 e a grade histórica. '
    'O DP de CV descreve 100 dobras correlacionadas, não campanhas independentes. A seleção e a avaliação usam a mesma CV, sem validação aninhada ou separação por homologia.')
ESM=('ESM-2 é o perfil esm2_vinicius, checkpoint facebook/esm2_t6_8M_UR50D, revisão c731040fcd8d73dceaa04b0a8e6329b345b0f5df. '
    'Encoder congelado, última camada (6), 320 atributos float32, padding de 50 tokens, sem truncamento. '
    'A média usa todas as posições com attention_mask=1, inclusive BOS/EOS. O scaler é ajustado dentro de cada dobra; não há fine-tuning. '
    'Esta análise somente lê os resultados, sem carregar encoder ou gerar embeddings.')
CONFOUND=('A comparação é entre pipelines executados. ESM-2 usa StandardScaler seguido do regressor; BR tradicional usa normalização L2 legada, e os demais descritores tradicionais mantêm a escala original. '
    'Os defaults dos cinco regressores foram conferidos nos 165 metadados, sem tuning. A seed do estimador na CV é 42 + índice da dobra; '
    'as seeds do ajuste final e do AG dependem da configuração/representação e não estão pareadas entre famílias (paired_representation_seeds=False nos treinos ESM-2). '
    'O AD é próprio da representação, percentil 95 sobre seus atributos: não define a mesma região viável entre modelos. '
    'Logo, não se atribui causalmente toda diferença somente ao embedding.')
ORACLE=('Todas as seis validações externas registram HPEPDOCK/ITScore, UNVERIFIED, comparable=False e zero pares formalmente comparáveis ao treino. '
    'Scores são os da pose de rank 1, conferidos nos arquivos de poses, não médias de poses. Erro = previsão registrada − score externo; '
    'viés negativo indica otimismo numérico. MAE/RMSE/viés externos são diferenças exploratórias, não métricas oficiais de generalização. '
    'Os rankings externos são internos a cada base e condicionados à equivalência ainda não comprovada do oráculo entre campanhas. Não há inferência de significância ou validação biológica.')
COHORT=('O ranking AG principal utiliza a média dos dez candidatos distintos do Top 10 originalmente salvo por previsão. '
    'A associação é exata por model_id + sequência. Entram no ranking apenas listas com 10/10 observações: UESB 55, LHS 50, Random 53. '
    'As sete configurações incompletas permanecem visíveis, sem posição comparativa. DP é entre candidatos, não entre execuções. '
    'A Tabela V do documento de formatos experimentais mantém outro escopo: dez menores scores entre todos os pares já observados por modelo, selecionados posteriormente pelo oráculo. '
    'Os dois Top 10 não são intercambiáveis. Referências reutilizadas não equivalem a consultas inéditas de docking; o orçamento externo por busca não está documentado.')
CONCLUSION=('Na grade ampliada, BR + ESM-2 lidera a CV nas três bases. Liderança preditiva e melhor média externa do Top 10 original coincidem em 2/3 bases (UESB e LHS), '
    'contra 0/3 no conjunto tradicional. Na Random, BR + AAL mantém a menor média externa; o BR + ESM-2 fica em segundo, com diferença descritiva de 1.299. '
    'Nenhum dos três líderes preditivos tem o menor RMSE externo exploratório. O menor RMSE continua útil para seleção preditiva, mas não garante sozinho a melhor qualidade média dos candidatos '
    'ou das execuções do AG. A liderança evolutiva entre buscas independentes permanece condicionada à cobertura, ao orçamento e à comparabilidade do oráculo. '
    'Os resultados apoiam discutir indicadores complementares; não autorizam declarar superioridade estatística ou alterar o protocolo do baseline.')

# Formatos experimentais I-V, preservando ordem e os dois gráficos.
T=OUT/'tabelas_figuras_experimentos/tabelas'
rows=[]
for kind,heading in [('score','Score de docking'),('length','Comprimento da sequência (resíduos)')]:
    rows.append([r'\multicolumn{4}{l}{\textit{'+heading+'}}'])
    rows.append(['Média $\pm$ DP']+[num(stats_base.loc[stats_base.base.eq(b),kind+'_mean'].iloc[0])+r' $\pm$ '+num(stats_base.loc[stats_base.base.eq(b),kind+'_sd'].iloc[0]) for b in BASES])
    rows.append(['Intervalo [mín., máx.]']+['['+num(stats_base.loc[stats_base.base.eq(b),kind+'_min'].iloc[0],3 if kind=='score' else 0)+', '+num(stats_base.loc[stats_base.base.eq(b),kind+'_max'].iloc[0],3 if kind=='score' else 0)+']' for b in BASES])
t1=[r'\begin{center}\captionof{table}{Caracterização das mesmas bases originais. DP amostral. A inclusão de ESM-2 não altera as amostras ou seus alvos.}\label{tab:datasets}',r'\small\begin{tabular}{@{}lccc@{}}\toprule',
    'Estatística & '+' & '.join(b+' ($n='+integer(stats_base.loc[stats_base.base.eq(b),'n'].iloc[0])+'$)' for b in BASES)+r'\\\midrule']
t1+=[' & '.join(r)+r'\\' for r in rows];t1+=[r'\bottomrule\end{tabular}\end{center}'];write('tabelas_figuras_experimentos/tabelas/tabela_01_datasets.tex','\n'.join(t1))
type_int={'n_estimators','min_samples_split','min_samples_leaf','n_neighbors','p','degree','max_iter'}
type_real={'tol','alpha_1','alpha_2','lambda_1','lambda_2','max_features','C','epsilon','alpha','learning_rate_init'}
pr=[]
for model in ['RF','KNN','SVR','MLP','BR']:
    g=params.loc[params.family.eq('Tradicional')&params.model.eq(model)]
    for i,r in enumerate(g.itertuples()):
        other=params.loc[params.family.eq('ESM-2')&params.model.eq(model)&params.parameter.eq(r.parameter)].value.iloc[0]
        assert str(other)==str(r.value)
        kind='Inteiro ou nulo' if r.parameter=='max_depth' else 'Real ou categoria' if r.parameter=='gamma' else 'Inteiro' if r.parameter in type_int else 'Real' if r.parameter in type_real else 'Tupla de inteiros' if r.parameter=='hidden_layer_sizes' else 'Booleano' if r.parameter in ['bootstrap','fit_intercept','early_stopping'] else 'Categórico'
        pr.append([model if i==0 else '',r'\texttt{'+esc(r.parameter)+'}',esc(kind),r'\texttt{\{'+esc(r.value)+r'\}}','Não aplicável'])
t2=table_tex('Configurações fixas dos regressores nas duas famílias. Conjuntos unitários não representam tuning. Pré-processamento distinto é identificado abaixo.',
    ['Modelo','Hiperparâmetro','Tipo','Conjunto fixo','Distribuição'],pr,[.075,.25,.19,.24,.155],number=2,size=8.8)
t2+=r'\noindent\footnotesize ESM-2: StandardScaler (with\_mean=True, with\_std=True) + regressor, em todas as dobras. Tradicionais: BR com centralização/norma L2; demais em escala original. Seeds da CV: 42 + dobra; ajuste final/AG por configuração. Não houve busca.\normalsize'
write('tabelas_figuras_experimentos/tabelas/tabela_02_hiperparametros.tex',t2)
t3=[r'\setcounter{table}{2}{\fontsize{7.9}{8.8}\selectfont\setlength{\tabcolsep}{2pt}',
    r'\begin{longtable}{@{}p{\linewidth}@{}}',
    r'\caption{CV repetida 10$\times$10, seed 42, sem hold-out. Células: RMSE $\pm$ DP / $R^2\pm$ DP entre 100 dobras. Negrito: menor RMSE por regressor/base entre 11 representações. ESM-2 usa StandardScaler; tradicionais mantêm pré-processamento histórico.}\\',
    r'\endfirsthead\multicolumn{1}{c}{Tabela III (continuação)}\\[5pt]\endhead\endfoot\endlastfoot']
for b in BASES:
    g=cv.loc[cv.base.eq(b)];best=set(g.loc[g.groupby('model').rmse_mean.idxmin()].model_id)
    t3.append(r'\begin{minipage}{\linewidth}\centering\begin{tabular}{@{}p{0.225\linewidth}*{5}{>{\centering\arraybackslash}p{0.147\linewidth}}@{}}\toprule')
    t3.append(r'\multicolumn{6}{c}{\textit{Base '+b+r'}}\\\midrule Representação & BR & RF & KNN & SVR & MLP\\\midrule')
    for rep in REPS:
        cells=[desc(rep,True)]
        for model in MODELS:
            r=g.loc[g.descriptors.eq(rep)&g.model.eq(model)].iloc[0]
            cells.append(('\\bestcv' if r.model_id in best else '\\cvcell')+''.join('{'+num(r[x])+'}' for x in ['rmse_mean','rmse_std','r2_mean','r2_std']))
        t3.append(' & '.join(cells)+r' \\*')
    t3[-1]=t3[-1][:-1]
    t3.append(r'\bottomrule\end{tabular}\end{minipage}\\[9pt]')
t3.append(r'\end{longtable}}');write('tabelas_figuras_experimentos/tabelas/tabela_03_validacao_cruzada.tex','\n'.join(t3))
t4=r'''\refstepcounter{table}\begin{center}\small\textsc{Tabela IV}\\\textsc{Avaliação independente hold-out: não executada}\end{center}
As seis grades completas registram test\_fraction=0 e test\_rows vazio. Não há RMSE ou $R^2$ de teste reservado.
As previsões da Figura 2 são OOF da validação cruzada, sem substituir teste independente.'''
write('tabelas_figuras_experimentos/tabelas/tabela_04_holdout.tex',t4)
t5=[r'\setcounter{table}{4}{\small\setlength{\tabcolsep}{5pt}\renewcommand{\arraystretch}{1.04}',r'\begin{longtable}{@{}p{\linewidth}@{}}',
    r'\caption{Dez menores scores de docking já observados por configuração. Seleção posterior pelo oráculo entre todos os pares disponíveis, distinta do Top 10 original por previsão. Base/representação no painel; regressor na coluna. Negrito: menor score e menor média por base.}\\\endfirsthead',
    r'\multicolumn{1}{c}{Tabela V (continuação)}\\[5pt]\endhead\endfoot\endlastfoot']
for b in BASES:
    best_score=posthoc.loc[posthoc.base.eq(b)].observed_docking_score.min();best_mean=poststats.loc[poststats.base.eq(b)].observed_mean.min()
    for rep in REPS:
        t5 += [r'\begin{minipage}{\linewidth}\centering\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}l*{5}{c}@{}}\toprule',r'\multicolumn{6}{c}{\textit{Base '+b+' --- '+desc(rep,True)+r'}}\\*',r'Posição & BR & RF & KNN & SVR & MLP\\*\midrule']
        groups={m:posthoc.loc[posthoc.base.eq(b)&posthoc.model.eq(m)&posthoc.descriptors.eq(rep)].sort_values('rank_observed_posthoc') for m in MODELS}
        def score(x,bold=False):return (r'{\bfseries ' if bold else '')+r'\score{'+num(x)+'}'+('}' if bold else '')
        for rank in range(1,11):
            vals=[]
            for m in MODELS:
                a=groups[m].loc[groups[m].rank_observed_posthoc.eq(rank)].observed_docking_score
                vals.append(score(a.iloc[0],abs(a.iloc[0]-best_score)<1e-9) if len(a) else '')
            t5.append(str(rank)+' & '+' & '.join(vals)+r' \\*')
        t5.append(r'\midrule')
        for field,text in [('observed_mean','Média'),('observed_sd','DP'),('n','$n$')]:
            vals=[]
            for m in MODELS:
                a=poststats.loc[poststats.base.eq(b)&poststats.model.eq(m)&poststats.descriptors.eq(rep)].iloc[0]
                vals.append(integer(a.n) if field=='n' else score(a[field],field=='observed_mean' and abs(a[field]-best_mean)<1e-9))
            t5.append(text+' & '+' & '.join(vals)+(r' \\' if field=='n' else r' \\*'))
        t5 += [r'\bottomrule\end{tabular*}\end{minipage}\\[9pt]']
t5 += [r'\end{longtable}}',r'\noindent\footnotesize Scores rank 1 de HPEPDOCK/ITScore, protocolos UNVERIFIED. Estatísticas entre candidatos, não entre buscas. Seleção posterior não altera o AG e não demonstra superioridade estatística.\normalsize']
write('tabelas_figuras_experimentos/tabelas/tabela_05_top10_docking.tex','\n'.join(t5))
style_main=[PREAMBLE,title('Tabelas e figuras experimentais com ESM-2'),r'\noindent Comparação descritiva dos pipelines executados: 55 configurações por base, sem novos experimentos. Resultados antigos preservados; ESM-2 é a 11ª representação.',
    r'\input{tabelas/tabela_01_datasets.tex}',figure(1,'../figuras/',width='0.65\\linewidth',number=1),r'\clearpage\input{tabelas/tabela_02_hiperparametros.tex}',
    r'\clearpage\input{tabelas/tabela_03_validacao_cruzada.tex}',r'\clearpage',figure(2,'../figuras/',number=2),r'\input{tabelas/tabela_04_holdout.tex}',
    r'\clearpage\input{tabelas/tabela_05_top10_docking.tex}',r'\end{document}']
write('tabelas_figuras_experimentos/resultados_experimentais.tex','\n\n'.join(style_main))

# Cinco tabelas da análise de predição versus AG.
P='predicao_vs_otimizacao/tabelas/'
rank_md=[];rank_tex=[];ag_md=[];ag_tex=[]
for b in BASES:
    for _,r in cv.loc[cv.base.eq(b)].sort_values('rank_cv').iterrows():
        row=[b,integer(r.rank_cv)+('*' if r.rank_cv==1 else ''),r.model,desc(r.descriptors),num(r.rmse_mean),num(r.rmse_std),'ND','ND']
        rank_md.append(['**'+x+'**' for x in row] if r.rank_cv<=3 else row)
        tx=[b,integer(r.rank_cv)+('*' if r.rank_cv==1 else ''),r.model,desc(r.descriptors,True),num(r.rmse_mean),num(r.rmse_std),'ND','ND']
        rank_tex.append([r'\textbf{'+x+'}' for x in tx] if r.rank_cv<=3 else tx)
    for _,r in ag.loc[ag.base.eq(b)].sort_values(['rank_ag','config'],na_position='last').iterrows():
        row=[b,integer(r.rank_ag),conf_name(r.config),num(r.observed_min),pm(r.observed_mean,r.observed_sd),integer(r.n)+'/10',integer(r.rank_cv)]
        ag_md.append(['**'+x+'**' for x in row] if r.predictive_leader else row)
        tx=[b,integer(r.rank_ag),config(r,True)+('*' if r.predictive_leader else ''),num(r.observed_min),esc(pm(r.observed_mean,r.observed_sd)),integer(r.n)+'/10',integer(r.rank_cv)]
        ag_tex.append([r'\textbf{'+x+'}' for x in tx] if r.predictive_leader else tx)
rank_headers=['Base','Pos. CV','Modelo','Representação','RMSE CV','DP CV','RMSE teste','R² teste']
rank_table=md(rank_headers,rank_md);write(P+'tabela_01_ranking_preditivo.md',rank_table)
write(P+'tabela_01_ranking_preditivo.tex',table_tex('Ranking de CV entre 55 configurações por base. Negrito: Top 3. Asterisco: líder ampliado. ND: hold-out não executado.',
    ['Base','Pos. CV','Modelo','Representação','RMSE CV','DP CV','RMSE teste','$R^2$ teste'],rank_tex,[.065,.045,.065,.285,.10,.09,.11,.095],number=1,size=8.3))
write('tabelas_gerais/ranking_preditivo.tex',(OUT/(P+'tabela_01_ranking_preditivo.tex')).read_text(encoding='utf-8').replace(r'\setcounter{table}{0}',''))
ag_table=md(['Base','Pos. AG','Modelo / representação','Melhor externo','Média externa ± DP','N observado','Pos. CV'],ag_md)
write(P+'tabela_04_ranking_evolutivo.md',ag_table)
write(P+'tabela_04_ranking_evolutivo.tex',table_tex('Ranking AG descritivo do Top 10 original completo. Negrito/asterisco: líder de CV ampliado. Configurações incompletas exibem média parcial com posição ND. Sem ranking entre bases.',
    ['Base','Pos. AG','Modelo + representação','Melhor externo','Média $\pm$ DP','N/10','Pos. CV'],ag_tex,[.065,.06,.285,.105,.19,.075,.065],number=4,size=8.4))
lr=[];lt=[];cr=[];ct=[];synth=[];details=[];peptide_blocks=[]
peptide_tex=[r'\setcounter{table}{2}{\small\setlength{\tabcolsep}{5pt}',r'\begin{longtable}{@{}>{\centering\arraybackslash}p{0.06\linewidth}>{\raggedright\arraybackslash}p{0.21\linewidth}*{4}{>{\raggedleft\arraybackslash}p{0.15\linewidth}}@{}}',
    r'\caption{Peptídeos dos líderes ampliados BR + ESM-2. Top 10 original, ordenado posteriormente pelo score externo para exibição. Erro = previsão menos observado. Todos estes candidatos estão fora do treino.}\\',
    r'\toprule Rank & Peptídeo & Previsto & Externo & Erro & Erro absoluto\\\midrule\endfirsthead',r'\multicolumn{6}{c}{Tabela III (continuação)}\\\toprule Rank & Peptídeo & Previsto & Externo & Erro & Erro absoluto\\\midrule\endhead',r'\bottomrule\endfoot']
for b in BASES:
    l=leaders.loc[leaders.base.eq(b)].iloc[0];co=comparison.loc[comparison.base.eq(b)].iloc[0];change=changes.loc[changes.base.eq(b)].iloc[0]
    p=lp.loc[lp.base.eq(b)].sort_values('rank_external');g=cohorts.loc[cohorts.model_id.eq(l.model_id)];a=available.loc[available.model_id.eq(l.model_id)&available.scope.eq('novos_AD')].iloc[0]
    allpairs=external.loc[external.model_id.eq(l.model_id)]
    lr.append([b,conf_name(l.config),num(l.cv_rmse),num(l.observed_min),pm(l.observed_mean,l.observed_sd),num(l.rmse),integer(l.rank_ag)+'/'+integer(l.rank_cohort_n)])
    lt.append([b,config(l,True),num(l.cv_rmse),num(l.observed_min),esc(pm(l.observed_mean,l.observed_sd)),num(l.rmse),integer(l.rank_ag)+'/'+integer(l.rank_cohort_n)])
    cr.append([b,conf_name(co.predictive_config),conf_name(co.evolutionary_config),integer(co.rank_ag_predictive)+'/'+integer(co.rank_cohort_n),'Sim' if co.coincided else 'Não',num(co.difference)])
    ct.append([b,conf_name(co.predictive_config,True),conf_name(co.evolutionary_config,True),integer(co.rank_ag_predictive)+'/'+integer(co.rank_cohort_n),'Sim' if co.coincided else 'Não',num(co.difference)])
    paragraph=(f'**{b}:** BR + ESM-2 lidera a grade ampliada, RMSE de CV {pm(l.cv_rmse,l.cv_sd)}, contra {num(change.previous_rmse)} de {conf_name(change.previous_config)} '
        f'no conjunto tradicional (redução descritiva de {num(change.rmse_reduction_pct,2)}%). No Top 10 original, o melhor score externo é {num(l.observed_min)}, '
        f'a média {pm(l.observed_mean,l.observed_sd)} e a mediana {num(l.observed_median)}. MAE {num(l.mae)}, RMSE externo {num(l.rmse)} e viés {num(l.bias)} são exploratórios. '
        f'A posição AG é {integer(l.rank_ag)}/{integer(l.rank_cohort_n)}; '+
        ('os líderes coincidem. ' if co.coincided else f'{conf_name(co.evolutionary_config)} tem média {pm(co.evolutionary_mean,co.evolutionary_sd)}, diferença de {num(co.difference)} favorável ao líder AG descritivo. ')+
        f'O menor RMSE externo pertence a {conf_name(co.min_external_error_config)}, não ao líder ampliado. Existem dez buscas por modelo, '
        f'mas somente {integer(l.run_winners_observed)}/10 vencedores originalmente previstos têm docking. Escolhendo o melhor observado disponível '
        f'por busca entre candidatos fora do treino e dentro do AD, a cobertura é {integer(a.n)}/10, média parcial {pm(a.observed_mean,a.observed_sd)}; '
        f'o número observado por busca varia de {integer(a.n_available_min)} a {integer(a.n_available_max)}. Não se atribui ranking a essa média parcial ou de orçamento desigual.')
    synth.append(paragraph)
    rows=[[integer(r.rank_external),r.peptide,num(r.predicted_score),num(r.observed_docking_score),num(r.signed_error),num(r.absolute_error)] for r in p.itertuples()]
    note=f'Média prevista {num(l.predicted_mean)}; média externa {pm(l.observed_mean,l.observed_sd)}; mediana {num(l.observed_median)}; MAE {num(l.mae)}; RMSE {num(l.rmse)}; viés {num(l.bias)}; n=10.'
    block='### '+b+' — BR + ESM-2\n\n'+md(['Rank externo','Peptídeo','Previsto','Externo','Erro','Erro absoluto'],rows)+'\n\n'+note;peptide_blocks.append(block)
    peptide_tex.append(r'\multicolumn{6}{l}{\textbf{'+b+r'}: BR + ESM-2}\\*\midrule')
    peptide_tex += [' & '.join([r[0],r'\texttt{'+r[1]+'}']+r[2:])+r' \\*' for r in rows]
    peptide_tex.append(r'\multicolumn{6}{p{0.94\linewidth}}{\footnotesize '+esc(note)+r'}\\[8pt]')
    cohort_rows=[[r.scope,integer(r.n),num(r.predicted_min),num(r.predicted_mean),num(r.observed_min),pm(r.observed_mean,r.observed_sd),num(r.observed_median),num(r.mae),num(r.rmse),num(r.bias)] for r in g.itertuples()]
    rr=runs.loc[runs.model_id.eq(l.model_id)].sort_values('run')
    details += ['## '+b,paragraph,block,'### Estatísticas separadas por conjunto',md(['Conjunto','N','Melhor previsto','Média prevista','Melhor externo','Média externa ± DP','Mediana','MAE*','RMSE*','Viés*'],cohort_rows),
        f'Conjunto completo: {len(allpairs)} pares; {int(allpairs.seen_in_training.sum())} sequências já vistas no treino. Não se usa esse conjunto completo para redefinir o Top 10 ou comparar erros de teste independente.',
        '### Vencedores originalmente previstos por execução',md(['Busca','Seed','Vencedor previsto','Previsão','Score externo'],[[int(r.run),int(r.seed),r.best_peptide,num(r.predicted_ga),num(r.observed_docking_score)] for r in rr.itertuples()]),
        'Ausência ND é mantida; não se substitui docking por previsão. A média de vencedores observados parcialmente não representa as dez execuções.',
        '### Melhor observado disponível por busca',f'Fora do treino e dentro do AD: {integer(a.n)}/10 buscas, média parcial {pm(a.observed_mean,a.observed_sd)}, {integer(a.n_available_min)}–{integer(a.n_available_max)} candidatos observados por busca (inclui zeros). Seleção posterior pelo oráculo, sem ranking comparativo.']
peptide_tex.append(r'\end{longtable}}')
leader_headers=['Base','Líder preditivo','RMSE CV','Melhor externo','Média externa ± DP','RMSE externo*','Posição AG*']
leader_table=md(leader_headers,lr);correspondence=md(['Base','Líder preditivo','Líder AG descritivo','Posição do preditivo','Coincidiram?','Diferença média'],cr)
write(P+'tabela_02_lideres.md',leader_table);write(P+'tabela_03_peptideos.md','\n\n'.join(peptide_blocks));write(P+'tabela_05_correspondencia.md',correspondence)
write(P+'tabela_02_lideres.tex',table_tex('Líderes preditivos da grade ampliada. Média e DP do Top 10 original, n=10 por modelo. Erros externos e ranking são exploratórios.',
    ['Base','Líder preditivo','RMSE CV','Melhor externo','Média $\pm$ DP','RMSE externo','Pos. AG'],lt,[.065,.22,.10,.12,.19,.11,.08],number=2,size=9.1))
write(P+'tabela_03_peptideos.tex','\n'.join(peptide_tex))
write(P+'tabela_05_correspondencia.tex',table_tex('Correspondência entre líderes no Top 10 original completo. Diferença = média do líder preditivo menos média do líder AG descritivo. Zero quando é a mesma configuração.',
    ['Base','Líder preditivo','Líder AG descritivo','Pos. AG','Coincidiram?','Diferença média'],ct,[.065,.23,.23,.10,.13,.12],number=5,size=9.0))

pred_md=['# Predição versus otimização: edição com ESM-2','## Resposta principal',CONCLUSION,
    '## Tabela II — Desempenho final dos líderes ampliados',leader_table,'*Top 10 original, dez candidatos por configuração; erros e posições exploratórios.',
    '## Desempenho dos líderes preditivos após validação externa',*synth,mdfig(3,'figuras/'),mdfig(4,'figuras/'),
    '## Tabela III — Previsões e avaliações dos líderes','\n\n'.join(peptide_blocks),
    '## Tabela V — Correspondência entre líderes',correspondence,mdfig(7),mdfig(5),mdfig(6),
    '## Critério e unidade de análise',METHOD,PROTOCOL,ESM,CONFOUND,COHORT,ORACLE,
    '## Mudança em relação à análise histórica',
    md(['Base','Líder tradicional','RMSE anterior','Novo líder','RMSE novo','Redução RMSE','Pos. AG tradicional antes','Pos. AG tradicional ampliada'],
       [[r.base,conf_name(r.previous_config),num(r.previous_rmse),'BR + ESM-2',num(r.new_rmse),num(r.rmse_reduction_pct,2)+'%',integer(r.previous_ag_rank_family)+'/'+integer(r.previous_cohort_n),integer(r.previous_ag_rank)+'/'+integer(comparison.loc[comparison.base.eq(r.base),'rank_cohort_n'].iloc[0])] for r in changes.itertuples()]),
    'A posição anterior é reproduzida no subconjunto tradicional. A posição ampliada muda pela inclusão de cinco configurações, sem alterar as previsões ou scores antigos.',
    '## Tabela I — Ranking preditivo completo',rank_table,'## Tabela IV — Ranking AG descritivo completo',ag_table,
    '## Conjuntos completos, cobertura por busca e pareamentos',
    'O relatório detalhado apresenta estatísticas de todos os pares, pares fora do treino, Top 10 e vencedores originalmente previstos por execução. Os melhores disponíveis por busca ficam em dados/melhores_disponiveis_execucao.csv, separados do vencedor previsto. Configurações com dados parciais ou orçamento externo desigual não recebem ranking por busca.',
    '## Conclusões por base e integrada',*synth,CONCLUSION,'Fontes, fórmulas, protocolos e hashes: [rastreabilidade](../rastreabilidade.md).']
write('predicao_vs_otimizacao/relatorio_predicao_vs_ag.md','\n\n'.join(pred_md))
write('predicao_vs_otimizacao/avaliacao_externa_lideres.md','\n\n'.join(['# Avaliação externa dos líderes com ESM-2',ORACLE,COHORT,leader_table,*details,'## Conclusão integrada',CONCLUSION]))
pdf_pred=[PREAMBLE,title('Líderes preditivos e otimização com ESM-2'),r'\section*{Desempenho dos líderes ampliados}',esc(CONCLUSION),r'\input{tabelas/tabela_02_lideres.tex}',
    r'\noindent Os líderes são definidos pela CV entre 55 configurações; o oráculo não redefine a seleção preditiva. Posições e erros externos são exploratórios. As tabelas completas I e IV estão nos apêndices.',
    r'\clearpage\section*{Previsões do AG e docking externo}',figure(3,'../figuras/',number=1),figure(4,'../figuras/',number=2),
    r'\clearpage\section*{Resultados individuais dos líderes}',r'\input{tabelas/tabela_03_peptideos.tex}',
    r'\clearpage\section*{Correspondência entre os líderes}',r'\input{tabelas/tabela_05_correspondencia.tex}',figure(7,'../figuras/',number=5),
    r'\noindent A diferença de 1.299 na Random favorece numericamente BR + AAL. Não é evidência de significância. As coincidências da UESB e LHS representam uma única configuração em cada painel.',
    r'\clearpage\section*{Relação entre desempenho preditivo e candidatos}',figure(5,'../figuras/',number=3),figure(6,'../figuras/',number=4),
    r'\clearpage\section*{Conjuntos completos e resultados por busca}']
for b in BASES:
    l=leaders.loc[leaders.base.eq(b)].iloc[0];f=cohorts.loc[cohorts.model_id.eq(l.model_id)&cohorts.scope.eq('todos_pares')].iloc[0]
    a=available.loc[available.model_id.eq(l.model_id)&available.scope.eq('novos_AD')].iloc[0]
    pdf_pred += [r'\subsection*{'+b+'}',f'BR + ESM-2: RMSE de CV {num(l.cv_rmse)}; Top 10 com média externa {num(l.observed_mean)} $\\pm$ {num(l.observed_sd)}, '
        f'MAE {num(l.mae)}, RMSE externo {num(l.rmse)} e viés {num(l.bias)}. No conjunto completo de {int(f.n)} pares, '
        f'a média externa é {num(f.observed_mean)} $\\pm$ {num(f.observed_sd)}, MAE {num(f.mae)}, RMSE {num(f.rmse)}, viés {num(f.bias)}. '
        f'Vencedores previstos com docking: {int(l.run_winners_observed)}/10. Seleção posterior do melhor observado disponível, fora do treino/AD aceito: '
        f'{int(a.n)}/10 buscas; média parcial {num(a.observed_mean)} $\\pm$ {num(a.observed_sd)}; {int(a.n_available_min)} a {int(a.n_available_max)} observações por busca. '
        'Não se atribui ranking a essa seleção de cobertura/orçamento desigual.']
pdf_pred += [r'\clearpage\section*{Protocolo e limites de interpretação}',esc(ORACLE),esc(CONFOUND),esc(COHORT),
    r'\clearpage\section*{Apêndice: ranking preditivo completo}',r'\input{tabelas/tabela_01_ranking_preditivo.tex}',
    r'\clearpage\section*{Apêndice: ranking AG descritivo completo}',r'\input{tabelas/tabela_04_ranking_evolutivo.tex}',r'\end{document}']
write('predicao_vs_otimizacao/predicao_vs_otimizacao.tex','\n\n'.join(pdf_pred))

# Relatório comparativo geral, com as análises completas e inventários.
comparison_rows=[[r.base,r.model,conf_name(r.classical_config),num(r.classical_rmse),num(r.esm_rmse),num(r.delta_rmse),num(r.percent_reduction,2)+'%'] for r in paired.itertuples()]
timing=[]
for b in BASES:
    for fam in ['Tradicional','ESM-2']:
        g=cv.loc[cv.base.eq(b)&cv.family.eq(fam)];gag=gi.loc[gi.base.eq(b)&gi.family.eq(fam)&gi.status.eq('incluído')].iloc[0]
        dom=domain.loc[domain.base.eq(b)&domain.family.eq(fam)];rr=runs.loc[runs.base.eq(b)&runs.family.eq(fam)]
        timing.append([b,fam,integer(len(g)),num(g.cv_seconds.sum(),1),num(gag.elapsed_seconds,1),integer(rr.cached_evaluations.sum()),num(dom.acceptance_rate.mean(),3)])
mlp=pd.concat([cv.loc[cv.base.eq(b)&cv.model.eq('MLP'),['base','family','descriptors','rmse_mean','rmse_std','r2_mean','mlp_max_iter_reached_folds']] for b in BASES],ignore_index=True)
best_scores=[]
for b in BASES:
    r=external.loc[external.base.eq(b)].sort_values(['observed_docking_score','config','peptide']).iloc[0]
    best_scores.append([b,conf_name(r.config),r.peptide,num(r.observed_docking_score)])
base_md=['# Análise comparativa ampliada com ESM-2','## Resultado principal',CONCLUSION,leader_table,
    '## Inventário e comparabilidade',METHOD,PROTOCOL,ESM,CONFOUND,ORACLE,COHORT,
    '## Bases e distribuições',md(['Base','N','Score médio ± DP','Intervalo de score','Comprimento médio ± DP','Intervalo de comprimento'],[[r.base,int(r.n),pm(r.score_mean,r.score_sd),f'[{num(r.score_min)}, {num(r.score_max)}]',pm(r.length_mean,r.length_sd),f'[{int(r.length_min)}, {int(r.length_max)}]'] for r in stats_base.itertuples()]),mdfig(1),
    '## ESM-2 versus representações tradicionais por regressor',md(['Base','Regressor','Melhor tradicional','RMSE tradicional','RMSE ESM-2','Δ RMSE (ESM−trad.)','Redução relativa'],comparison_rows),mdfig(8),
    f'ESM-2 apresenta menor RMSE em {int(paired.esm_better.sum())}/15 comparações por regressor: BR e KNN em cada base. RF, SVR e MLP não superam suas melhores representações tradicionais. Essa escolha da melhor tradicional é retrospectiva na mesma CV e não é teste independente.',
    '## Estabilidade e convergência do treinamento',md(list(mlp.columns),[[num(x) if isinstance(x,float) else x for x in r] for r in mlp.itertuples(index=False,name=None)]),
    'O MLP + ESM-2 alcança max_iter em 34/100 dobras na UESB e 100/100 em LHS/Random. O RMSE e o R² desfavoráveis da UESB são mantidos; não se descarta essa configuração nem se atribui estabilidade a uma única campanha.',
    '## AG e domínio de aplicabilidade',mdfig(9),
    md(['Base','Família','Modelos','CV total (s)','AG total (s)','Avaliações cacheadas somadas','Aceitação AD média'],timing),
    'CV total soma ajuste e previsão nas dobras. Não mede isoladamente extração de embeddings nem inferência. Tempos de AG são os registros das campanhas, sem controle de carga/hardware; não se afirma aceleração ou eficiência em novas consultas ao oráculo. Caches somados podem repetir sequências entre buscas. O AD depende dos atributos da representação, não representa uma mesma região em todas as configurações.',
    '## Avaliação externa e novas lideranças','\n\n'.join(synth),mdfig(5),
    '## Melhores scores individuais observados',md(['Base','Configuração','Peptídeo','Score rank 1'],best_scores),
    'Um extremo favorável não representa a média. Na Random, o menor score individual vem de SVR + ESM-2, mas essa configuração não lidera a média do Top 10.',
    '## Ranking preditivo ampliado completo',rank_table,'## Ranking externo do Top 10 original completo',ag_table,
    '## Hiperparâmetros e representação',md(['Modelo','Parâmetro','Valor fixo'],[[r.model,r.parameter,r.value] for r in params.loc[params.family.eq('Tradicional')].itertuples()]),CONFOUND,
    '## Conclusão para consolidação do baseline',CONCLUSION,
    'As análises anteriores permanecem intactas. Esta edição acrescenta ESM-2 aos rankings; a mudança de denominador não é nova avaliação das configurações históricas. Os CSVs de dados preservam todos os IDs, campanhas, seeds e referências de origem. [Rastreabilidade](rastreabilidade.md).']
write('relatorio_baseline_experimental_com_esm2.md','\n\n'.join(base_md))
base_tex=[PREAMBLE,title('Análise comparativa do framework com ESM-2'),r'\section*{Resultados e escopo}',esc(CONCLUSION),
    table_tex('Liderança preditiva: conjunto tradicional e grade ampliada.', ['Base','Líder tradicional','RMSE anterior','BR + ESM-2','Redução'],
        [[r.base,conf_name(r.previous_config,True),num(r.previous_rmse),num(r.new_rmse),num(r.rmse_reduction_pct,2)+r'\%'] for r in changes.itertuples()],[.07,.35,.16,.16,.12]),
    esc(METHOD),esc(PROTOCOL),
    r'\clearpage\section*{Comparação entre representações por regressor}',figure(8),
    table_tex('ESM-2 versus a melhor representação tradicional do mesmo regressor. Diferença = ESM-2 menos tradicional.',
        ['Base','Modelo','Melhor tradicional','RMSE trad.','RMSE ESM-2','Diferença'],
        [[r.base,r.model,conf_name(r.classical_config,True),num(r.classical_rmse),num(r.esm_rmse),num(r.delta_rmse)] for r in paired.itertuples()],[.065,.065,.38,.13,.13,.11],size=8.5),
    r'\noindent O menor RMSE aparece com ESM-2 em seis das 15 comparações: BR e KNN nas três bases. Não é um ganho uniforme entre regressores.',
    r'\clearpage\section*{Representação, pré-processamento e estabilidade}',esc(ESM).replace(', revisão ',r'.\par\noindent Revisão '),esc(CONFOUND),
    table_tex('MLP: dispersão e limite de iterações nas dobras, identificados por representação.', ['Base','Família','Representação','RMSE médio','DP RMSE','$R^2$ médio','Dobras max\_iter'],
        [[r.base,esc(r.family),desc(r.descriptors,True),num(r.rmse_mean),num(r.rmse_std),num(r.r2_mean),integer(r.mlp_max_iter_reached_folds)+'/100'] for r in mlp.itertuples()],[.065,.12,.25,.115,.10,.105,.145],size=8.3),
    r'\clearpage\section*{Configurações fixas dos regressores}',t2.replace(r'\setcounter{table}{1}',''),
    r'\clearpage\section*{Otimização genética e custos registrados}',figure(9),
    table_tex('Tempos registrados, avaliações cacheadas e aceitação média do domínio. Sem comparação controlada de custo.',
        ['Base','Família','Modelos','CV (s)','AG (s)','Avaliações','Aceitação AD'],[[esc(str(x)) for x in row] for row in timing],[.065,.14,.09,.13,.13,.19,.16]),
    r'\noindent A soma de tempos de CV exclui a extração inicial de embeddings. Tempos históricos não são benchmark controlado. Avaliações cacheadas podem se repetir entre buscas; chamadas inéditas ao docking não estão documentadas.',
    r'\clearpage\section*{Avaliação externa}',esc(ORACLE),esc(COHORT),
    table_tex('Novos líderes preditivos: estatísticas externas do Top 10 original.', ['Base','Modelo','Melhor externo','Média $\pm$ DP','MAE','RMSE','Viés'],
        [[r.base,'BR + ESM-2',num(r.observed_min),esc(pm(r.observed_mean,r.observed_sd)),num(r.mae),num(r.rmse),num(r.bias)] for r in leaders.itertuples()],[.065,.18,.13,.21,.10,.10,.10]),
    table_tex('Melhores scores individuais observados nas amostras disponíveis.', ['Base','Configuração','Peptídeo','Score'],[[r[0],conf_name(r[1],True) if r[1] in set(cv.config) else esc(r[1]),r'\texttt{'+r[2]+'}',r[3]] for r in best_scores],[.08,.44,.24,.15]),
    r'\noindent O melhor indivíduo não representa a média de candidatos nem a média de buscas. Todos os resultados são exploratórios e restritos às amostras observadas.',
    r'\clearpage\section*{Apêndice: ranking preditivo completo}',r'\input{tabelas_gerais/ranking_preditivo.tex}',r'\end{document}']
write('relatorio_comparativo_esm2.tex','\n\n'.join(base_tex))

# Rastreabilidade compartilhada, dados derivados completos e índice de entregas.
trace=['# Rastreabilidade da edição ampliada com ESM-2','## Escopo e comparabilidade',METHOD,PROTOCOL,ESM,CONFOUND,ORACLE,COHORT,
    '## Campanhas efetivamente usadas',md(['Base','Família','Treinamento','Modelos','Status'],[[r.base,r.family,r.training,int(r.n_models),r.status] for r in load('inventario_treinamentos.csv').itertuples()]),
    md(['Base','Família','AG','Execuções','Status'],[[r.base,r.family,r.folder,int(r.n_runs),r.status] for r in gi.itertuples()]),
    md(['Base','Família','Validação externa','Pares','Sequências','Poses'],[[r.base,r.family,r.folder,int(r.n_pairs),int(r.n_sequences),int(r.poses)] for r in ei.itertuples()]),
    '## Mapa dos elementos',
    '- Estatísticas das bases e violino: CSVs originais; média, DP amostral (ddof=1), intervalo e KDE gaussiana/Scott.\n'
    '- CV: surrogate_cv_summary.csv conferidos em surrogate_cv_folds.csv; 165 células, 100 dobras por modelo. Partições verificadas nos CSVs OOF, sem geração de previsões.\n'
    '- Hiperparâmetros e checkpoint: 165 metadata.json; parâmetros prefixados model__ na Pipeline ESM-2, sem misturar scaler e regressor.\n'
    '- Figura OOF: somente BR + ESM-2, novo líder de cada base; R² agrupado recalculado e separado da média por dobra.\n'
    '- Hold-out: ausente em todas as seis grades; nenhuma matriz artificial.\n'
    '- Documento de formatos: Tabela V escolhe até dez menores scores entre todos os pares do modelo (posterior ao oráculo).\n'
    '- Predição versus AG: Tabela IV usa a lista Top 10 original de cada AG, e não o ranking posterior do oráculo. Pareamento model_id + peptide.\n'
    '- Líderes: dados/lideres_peptideos.csv contém previsão, referência externa, erros e índice da linha no CSV de origem.\n'
    '- Vencedores por busca: ga_runs.csv pareado por best_peptide; ausências mantidas.\n'
    '- Melhor disponível por busca: runs_evaluated do registro externo, universo dentro do AD, com/sem treino, seleção posterior entre observações disponíveis. Sem ranking comparativo por orçamento/cobertura desigual.\n'
    '- Curvas: ga_history.csv; melhor fitness previsto, média e DP de dez seeds, não docking.\n'
    '- Custos: soma de seconds dos folds e elapsed_seconds do experimento AG; extração inicial não está incluída nos tempos de CV.\n'
    '- Apresentação: tabelas e gráficos editáveis derivados dos mesmos CSVs; roteiro e fontes acompanham os slides.',
    '## Fórmulas',
    'Erro = previsão − observado. MAE = mean(abs(erro)); RMSE = sqrt(mean(erro²)); viés = mean(erro). DP = sqrt(sum((x−mean(x))²)/(n−1)); indefinido quando n<2. '
    'Redução de RMSE = 100×(tradicional−ESM)/tradicional. Diferença entre líderes = média externa do preditivo menos média externa do líder AG, no mesmo Top 10 original completo. '
    'R² OOF = 1−SSE/SST nos pares armazenados. Spearman é exploratório, sem p-valores ou independência presumida entre dobras/modelos/candidatos.',
    '## Preservação e reprodução',
    'A fotografia inicial registra 2.641 arquivos antes da nova edição. Nenhum dado, modelo, métrica ou entrega anterior é regravado. Alterações de pacote limitam-se à versão candidata 0.9.1 em pyproject.toml, CLI e metadados; changelog recebe entrada Unreleased. '
    'As mudanças locais ESM-2 da candidata 0.9.0 e a candidata documental 0.8.3 permanecem preservadas. Não se cria tag/release nem se reescreve histórico.',
    'Na raiz do repositório, executar sequencialmente scripts/analise.py, scripts/figuras.py e scripts/documentos.py deste diretório com .venv/Scripts/python.exe -B. '
    'A compilação usa scripts/compilar.ps1. A apresentação usa scripts/apresentacao.mjs com o runtime indicado no próprio arquivo e exportação pelo PowerPoint. '
    'Antes da auditoria independente, executar scripts/verificar_associacoes.py: ele lê os seis ga_evaluations.csv em blocos e confere os vínculos de execução, previsões e AD contra os registros externos. Em seguida executar scripts/verificar.py. Todos os cálculos são sobre arquivos salvos; scripts analíticos não importam sagapep, sklearn, torch, transformers ou joblib.',
    '## Evidências',
    'evidencias/preservacao_inicio.json: hashes da árvore no início. evidencias/fontes_sha256.json: fontes efetivamente lidas e seus tamanhos/hashes. '
    'evidencias/verificacoes_dados.json: conferências numéricas do gerador. evidencias/verificacao_final.json: recálculo independente e preservação. '
    'evidencias/associacoes_execucoes.json: seis campanhas conferidas diretamente nas avaliações do AG. evidencias/revisao_visual.json: inventário e revisão dos PDFs e apresentações finais. '
    'evidencias/testes_metricas.log: nove testes existentes de métricas aprovados, sem novo fit/AG. A auditoria independente passou nas 218 verificações, além das 413 conferências do gerador. A suíte integral contém treinos/AG sintéticos e fica pendente neste escopo; o CI não é declarado executado.'
]
write('rastreabilidade.md','\n\n'.join(trace))
write('README.md','\n\n'.join(['# Comparações experimentais com ESM-2',CONCLUSION,
    '- Relatório geral: relatorio_baseline_experimental_com_esm2.md e relatorio_comparativo_esm2.pdf/.tex.\n'
    '- Formatos experimentais: tabelas_figuras_experimentos/resultados_experimentais.pdf/.tex e tabelas I–V.\n'
    '- Predição versus AG: predicao_vs_otimizacao/relatorio_predicao_vs_ag.md, avaliacao_externa_lideres.md e PDF/LaTeX.\n'
    '- Apresentação principal e apoio completo: apresentacao/.\n'
    '- Dados derivados: dados/. Nove figuras vetoriais e PNGs 600 dpi: figuras/.\n'
    '- Scripts reproduzíveis: scripts/. Fontes, protocolos e auditoria: rastreabilidade.md e evidencias/.',
    'Os resultados anteriores permanecem intactos. Esta edição é comparativa e não executa novos experimentos. A ausência de hold-out e a interpretação exploratória do docking são explícitas.',
    'Versão candidata documental: 0.9.1. Validação: 218 verificações independentes, 413 conferências do gerador, nove testes de métricas e seis campanhas com vínculos de execução conferidos. A apresentação principal tem 20 slides; o apoio tem 19. O pacote ZIP inclui PDFs, PPTX editáveis, fontes LaTeX, dados derivados, scripts e evidências.']))
print('Relatórios geral e de líderes, três documentos LaTeX, tabelas I-V e rastreabilidade gerados.')
