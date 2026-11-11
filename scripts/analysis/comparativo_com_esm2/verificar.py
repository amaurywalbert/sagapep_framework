"""Auditoria independente de tabelas e fontes com biblioteca padrão.

Não importa framework ou modelos. Dados externos permanecem exploratórios.
"""
from pathlib import Path
from collections import defaultdict
from decimal import Decimal,ROUND_HALF_UP
import ast
import csv
import hashlib
import json
import math
import re
import statistics as st
import tomllib
from zipfile import ZipFile
from xml.etree import ElementTree as ET

ROOT=Path(__file__).resolve().parents[3];OUT=ROOT/'analises/comparativo_com_esm2';DATA=OUT/'dados'
BASES=['UESB','LHS','Random'];MODELS=['BR','RF','KNN','SVR','MLP'];checks=[]
def check(name,ok,context=None):
    checks.append(dict(check=name,passed=bool(ok),context=context))
    if not ok:raise AssertionError((name,context))
def rows(p):
    with p.open(encoding='utf-8',newline='') as f:return list(csv.DictReader(f))
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(2**20),b''):h.update(b)
    return h.hexdigest()
def true(x):return str(x).lower()=='true'
def close(a,b):
    if a=='' or a is None:return math.isnan(float(b))
    return math.isclose(float(a),float(b),abs_tol=1e-9,rel_tol=1e-11)
def groups(records,key):
    d=defaultdict(list)
    for r in records:d[key(r)].append(r)
    return d
def metrics(g):
    p=[float(r['predicted_score']) for r in g];y=[float(r['observed_docking_score']) for r in g];e=[a-b for a,b in zip(p,y)]
    return dict(n=len(g),predicted_min=min(p),predicted_mean=st.mean(p),observed_min=min(y),observed_mean=st.mean(y),observed_median=st.median(y),
                observed_sd=st.stdev(y) if len(y)>1 else math.nan,mae=st.mean(abs(x) for x in e),rmse=math.sqrt(st.mean(x*x for x in e)),bias=st.mean(e))
def rounded(x):return str(Decimal(str(x)).quantize(Decimal('.001'),rounding=ROUND_HALF_UP))

manifest=json.loads((OUT/'evidencias/fontes_sha256.json').read_text(encoding='utf-8'))
check('Fontes primárias permanecem idênticas',all(sha(ROOT/r['path'])==r['sha256'] for r in manifest),len(manifest))
snapshot=json.loads((OUT/'evidencias/preservacao_inicio.json').read_text(encoding='utf-8'))
allowed={'pyproject.toml','src/sagapep/cli.py','src/sagapep/artifacts.py','CHANGELOG.md'};changed=[];unexpected=[]
for name,expected in snapshot.items():
    p=ROOT/name
    if not p.exists() or sha(p)!=expected:
        changed.append(name)
        if name not in allowed:unexpected.append(name)
        elif name!='CHANGELOG.md':check('Mudança exclusiva de versão candidata',hashlib.sha256(p.read_bytes().replace(b'0.9.1',b'0.9.0')).hexdigest()==expected,name)
        else:
            old=(OUT/'.build/changelog_inicio.md').read_bytes()
            new=p.read_bytes()
            prefix=(OUT/'.build/changelog_bloco.md').read_bytes()
            check('Changelog anterior preservado fora da entrada nova',new.replace(prefix,b'',1)==old)
check('Árvore anterior preservada, exceto versão e changelog autorizados',not unexpected,dict(total=len(snapshot),changed=changed,unexpected=unexpected))
versions=[tomllib.loads((ROOT/'pyproject.toml').read_text(encoding='utf-8'))['project']['version'],
          re.search(r'version="SAGAPEP ([^"]+)"',(ROOT/'src/sagapep/cli.py').read_text(encoding='utf-8')).group(1),
          re.search(r'"sagapep": "([^"]+)"',(ROOT/'src/sagapep/artifacts.py').read_text(encoding='utf-8')).group(1)]
check('Versões sincronizadas',len(set(versions))==1 and versions[0] in ['0.9.0','0.9.1'],versions)

cv=rows(DATA/'ranking_preditivo.csv');summary=rows(DATA/'ranking_ag_top10_original.csv');top=rows(DATA/'top10_original_pareado.csv')
leaders=rows(DATA/'lideres_ampliados.csv');pairs=rows(DATA/'lideres_peptideos.csv');comparison=rows(DATA/'correspondencia_lideres.csv')
external=rows(DATA/'pares_externos_completos.csv');runs=rows(DATA/'execucoes_vencedores.csv');cohorts=rows(DATA/'estatisticas_coortes.csv')
by_model=groups(external,lambda r:r['model_id']);raw_cv={};raw_top={};raw_ext={};raw_runs={};raw_folds=[]
for record in manifest:
    p=ROOT/record['path']
    if p.name=='surrogate_cv_summary.csv':
        records=rows(p)
        if len(records)==50 or all(r['descriptors']=='esm2_vinicius' for r in records):raw_cv.update({r['model_id']:r for r in records})
    elif p.name=='top10_by_model.csv':raw_top.update({(r['model_id'],r['peptide']):r for r in rows(p)})
    elif p.name=='external_validation_peptides.csv':raw_ext.update({(r['model_id'],r['peptide']):r for r in rows(p)})
    elif p.name=='ga_runs.csv':raw_runs.update({(r['model_id'],r['run']):r for r in rows(p)})
    elif p.name=='surrogate_cv_folds.csv':raw_folds.extend(rows(p))
fold_groups=groups(raw_folds,lambda r:r['model_id'])
check('Grade ampliada de 165 combinações, sem AAC inicial duplicado',len(cv)==len(raw_cv)==len(summary)==165 and len({r['model_id'] for r in cv})==165)
data_paths={'UESB':'data/base_uesb.csv','LHS':'data/datasets/base_lhs.csv','Random':'data/datasets/base_random.csv'}
for r in rows(DATA/'estatisticas_bases.csv'):
    original=rows(ROOT/data_paths[r['base']]);scores=[float(x['best_docking_score']) for x in original];lengths=[len(x['peptide_fasta_sequence']) for x in original]
    check('Estatísticas da base conferidas independentemente',int(r['n'])==len(original) and all(close(r[f'{variable}_{name}'],fn(v))
          for variable,v in [('score',scores),('length',lengths)] for name,fn in [('mean',st.mean),('sd',st.stdev),('min',min),('max',max)]),r['base'])
for b in BASES:
    g=sorted((r for r in cv if r['base']==b),key=lambda r:int(r['rank_cv']))
    original=sorted((raw_cv[r['model_id']] for r in g),key=lambda r:(float(r['rmse_mean']),r['config']))
    check('Ranking original por RMSE/config no conjunto ampliado',[r['model_id'] for r in g]==[r['model_id'] for r in original] and len(g)==55,b)
    check('Somente cinco modelos ESM-2 por base',sum(r['family']=='ESM-2' for r in g)==5,b)
    for r in g:
        orig=raw_cv[r['model_id']]
        assert all(close(r[k],orig[k]) for k in ['rmse_mean','rmse_std','mae_mean','mae_std','r2_mean','r2_std'])
        folds=fold_groups[r['model_id']];assert len(folds)==100
        for metric in ['rmse','mae','r2']:
            values=[float(x[metric]) for x in folds]
            assert close(r[metric+'_mean'],st.mean(values)) and close(r[metric+'_std'],st.stdev(values))
        assert close(r['cv_seconds'],sum(float(x['seconds']) for x in folds))
        assert not r['holdout_rmse'] and not r['holdout_r2']
    check('Métricas originais e ausência de hold-out preservadas',True,b)
    l=next(r for r in leaders if r['base']==b)
    check('Líder ampliado definido somente pela CV',l['model_id']==g[0]['model_id'] and l['config']=='BR_esm2_vinicius',b)
check('Top 10 original exatamente preservado',len(top)==len(raw_top)==1650 and {(r['model_id'],r['peptide']) for r in top}==set(raw_top))
for r in external:
    orig=raw_ext[(r['model_id'],r['peptide'])]
    assert close(r['predicted_score'],orig['predicted_score']) and close(r['observed_docking_score'],orig['observed_docking_score'])
    assert r['runs_evaluated']==orig['runs_evaluated'] and true(r['seen_in_training'])==true(orig['seen_in_training'])
check('Todos os 3.551 pares externos completos conferidos no arquivo original',len(external)==len(raw_ext)==3551)
for r in top:
    key=(r['model_id'],r['peptide']);orig=raw_top[key]
    assert int(r['rank_predicted_top10'])==int(orig['rank']) and close(r['predicted_ga'],orig['predicted_score'])
    assert bool(r['observed_docking_score'])==(key in raw_ext)
    if key in raw_ext:
        assert close(r['predicted_score'],raw_ext[key]['predicted_score']) and close(r['observed_docking_score'],raw_ext[key]['observed_docking_score'])
check('1.640 observações e dez ausências mantidas',sum(bool(r['observed_docking_score']) for r in top)==1640)
for r in summary:
    g=[x for x in top if x['model_id']==r['model_id'] and x['observed_docking_score']]
    m=metrics(g)
    check('Métricas do Top 10 recalculadas independentemente',all(close(r[k],v) for k,v in m.items()),r['base']+':'+r['config'])
    full=len(g)==10
    assert true(r['complete_top10'])==full
    peer=[x for x in summary if x['base']==r['base'] and true(x['complete_top10'])]
    if full:
        assert int(float(r['rank_ag']))==1+sum(float(x['observed_mean'])<float(r['observed_mean']) for x in peer)
        assert int(float(r['rank_external_error']))==1+sum(float(x['rmse'])<float(r['rmse']) for x in peer)
    else:assert not r['rank_ag'] and not r['rank_external_error']
check('Ranking restrito a 55/50/53 listas completas',[sum(r['base']==b and true(r['complete_top10']) for r in summary) for b in BASES]==[55,50,53])
for r in pairs:
    orig=raw_ext[(r['model_id'],r['peptide'])];e=float(orig['predicted_score'])-float(orig['observed_docking_score'])
    assert close(r['signed_error'],e) and close(r['absolute_error'],abs(e))
    assert not true(r['seen_in_training']) and true(r['within_applicability_domain'])
check('Trinta pareamentos líderes fora do treino e erros com sinal correto',len(pairs)==30)
for r in runs:
    orig=raw_runs[(r['model_id'],r['run'])]
    assert r['seed']==orig['seed'] and r['best_peptide']==orig['best_peptide'] and close(r['predicted_ga'],orig['predicted_score'])
    assert bool(r['observed_docking_score'])==((r['model_id'],r['best_peptide']) in raw_ext)
check('1.650 vencedores por execução com seeds e ausências originais',len(runs)==1650)
for r in cohorts:
    if r['scope']=='top10_original':g=[x for x in top if x['model_id']==r['model_id'] and x['observed_docking_score']]
    elif r['scope']=='todos_pares':g=by_model[r['model_id']]
    elif r['scope']=='todos_fora_treino':g=[x for x in by_model[r['model_id']] if not true(x['seen_in_training'])]
    else:g=[x for x in runs if x['model_id']==r['model_id'] and x['observed_docking_score']]
    assert all(close(r[k],v) for k,v in metrics(g).items())
check('660 resumos com unidades de análise separadas',len(cohorts)==660)
for r in comparison:
    g=[x for x in summary if x['base']==r['base'] and true(x['complete_top10'])];best=min(g,key=lambda x:(float(x['observed_mean']),x['config']))
    l=next(x for x in leaders if x['base']==r['base'])
    assert best['model_id']==r['evolutionary_model_id'] and close(r['difference'],float(l['observed_mean'])-float(best['observed_mean']))
    assert true(r['coincided'])==(l['model_id']==best['model_id'])
check('Duas coincidências e nenhum líder com menor erro externo',sum(true(r['coincided']) for r in comparison)==2 and not any(true(r['predictive_has_lowest_external_error']) for r in comparison))
for r in rows(DATA/'comparacao_por_regressor.csv'):
    g=[x for x in cv if x['base']==r['base'] and x['model']==r['model'] and x['family']=='Tradicional']
    best=min(g,key=lambda x:float(x['rmse_mean']));esm=next(x for x in cv if x['base']==r['base'] and x['model']==r['model'] and x['family']=='ESM-2')
    assert best['model_id']==r['classical_model_id'] and esm['model_id']==r['esm_model_id']
    assert close(r['delta_rmse'],float(esm['rmse_mean'])-float(best['rmse_mean']))
check('Comparações por regressor: seis melhorias descritivas',sum(true(r['esm_better']) for r in rows(DATA/'comparacao_por_regressor.csv'))==6)
available=rows(DATA/'melhores_disponiveis_execucao.csv');available_summary=rows(DATA/'melhores_disponiveis_resumos.csv')
for r in available:
    g=[x for x in by_model[r['model_id']] if int(r['run']) in {int(t) for t in x['runs_evaluated'].split(';')}
       and true(x['within_applicability_domain']) and (r['scope']!='novos_AD' or not true(x['seen_in_training']))]
    assert len(g)==int(r['n_available'])
    if g:
        best=min(g,key=lambda x:(float(x['observed_docking_score']),x['peptide']))
        assert best['peptide']==r['peptide'] and close(best['observed_docking_score'],r['observed_docking_score'])
    else:assert not r['peptide'] and not r['observed_docking_score']
for r in available_summary:
    g=[x for x in available if x['model_id']==r['model_id'] and x['scope']==r['scope'] and x['observed_docking_score']]
    assert not r['rank_ag']
    if g:assert all(close(r[k],v) for k,v in metrics(g).items())
    else:assert int(r['n'])==0
check('3.300 melhores disponíveis por busca sem ranking artificial',len(available)==3300 and len(available_summary)==330)

post=rows(DATA/'top10_observado_posthoc.csv');post_stats=rows(DATA/'top10_posthoc_resumos.csv')
for r in post_stats:
    selected=sorted(by_model[r['model_id']],key=lambda x:(float(x['observed_docking_score']),x['peptide']))[:10]
    g=sorted((x for x in post if x['model_id']==r['model_id']),key=lambda x:int(x['rank_observed_posthoc']))
    assert [x['peptide'] for x in selected]==[x['peptide'] for x in g]
    assert all(close(r[k],v) for k,v in metrics(g).items())
check('Top 10 posterior separado da lista original e estatísticas conferidas',len(post)==1650)
style=OUT/'tabelas_figuras_experimentos'
t3=(style/'tabelas/tabela_03_validacao_cruzada.tex').read_text(encoding='utf-8')
cells=re.findall(r'\\(bestcv|cvcell)\{([^}]+)\}\{([^}]+)\}\{([^}]+)\}\{([^}]+)\}',t3)
reps=['AAC','AAL','CKSNAP_k5','CKSAAGP_k1','AAC+AAL','AAC+CKSNAP_k5','AAC+CKSAAGP_k1','AAL+CKSNAP_k5','AAL+CKSAAGP_k1','CKSNAP_k5+CKSAAGP_k1','esm2_vinicius']
expected=[]
for b in BASES:
    for rep in reps:
        for model in MODELS:
            r=next(x for x in cv if (x['base'],x['descriptors'],x['model'])==(b,rep,model))
            best=min((x for x in cv if x['base']==b and x['model']==model),key=lambda x:float(x['rmse_mean']))
            expected.append(('bestcv' if r['model_id']==best['model_id'] else 'cvcell',*[rounded(r[k]) for k in ['rmse_mean','rmse_std','r2_mean','r2_std']]))
check('165 células e 15 destaques da matriz LaTeX correspondem aos dados',cells==expected and sum(c[0]=='bestcv' for c in cells)==15)
t5=(style/'tabelas/tabela_05_top10_docking.tex').read_text(encoding='utf-8')
check('33 painéis completos e 1.980 valores na Tabela V',t5.count(r'\begin{minipage}')==33 and t5.count(r'\score{')==1980)
panels=re.findall(r'\\begin\{minipage\}.*?\\end\{minipage\}',t5,re.S)
for panel,(b,rep) in zip(panels,((b,rep) for b in BASES for rep in reps)):
    g={m:sorted((r for r in post if (r['base'],r['descriptors'],r['model'])==(b,rep,m)),key=lambda r:int(r['rank_observed_posthoc'])) for m in MODELS}
    s={r['model']:r for r in post_stats if (r['base'],r['descriptors'])==(b,rep)}
    expected=[float(g[m][i]['observed_docking_score']) for i in range(10) for m in MODELS]
    expected += [float(s[m][field]) for field in ['observed_mean','observed_sd'] for m in MODELS]
    actual=[float(x) for x in re.findall(r'\\score\{([^}]+)\}',panel)]
    assert len(actual)==len(expected) and all(abs(a-b)<=.00050001 for a,b in zip(actual,expected))
check('Todos os scores e agregados exibidos na Tabela V conferidos',True)
hyper=(style/'tabelas/tabela_02_hiperparametros.tex').read_text(encoding='utf-8')
check('Parâmetro max_depth=None preservado como nulo, não como NaN',r'\texttt{\{None\}}' in hyper and r'\{nan\}' not in hyper)
main=(style/'resultados_experimentais.tex').read_text(encoding='utf-8')
tokens=['tabela_01_','01_distribuicao','tabela_02_','tabela_03_','02_observado','tabela_04_','tabela_05_']
check('Ordem obrigatória dos formatos experimentais preservada',[main.index(x) for x in tokens]==sorted(main.index(x) for x in tokens))
for name in ['.build/relatorio_comparativo_esm2.log','tabelas_figuras_experimentos/.build/resultados_experimentais.log','predicao_vs_otimizacao/.build/predicao_vs_otimizacao.log']:
    log=(OUT/name).read_text(encoding='utf-8',errors='replace');check('LaTeX sem caixas excedentes ou insuficientes','Overfull' not in log and 'Underfull' not in log,name)
for script in ['analise.py','figuras.py','documentos.py','preparar_apresentacao.py']:
    tree=ast.parse((Path(__file__).parent/script).read_text(encoding='utf-8'))
    imports=[a.name.split('.')[0] for n in ast.walk(tree) if isinstance(n,ast.Import) for a in n.names]
    imports += [n.module.split('.')[0] for n in ast.walk(tree) if isinstance(n,ast.ImportFrom) and n.module]
    check('Análise sem imports de encoder, framework, estimadores ou bundles',not {'sagapep','sklearn','torch','transformers','joblib'}&set(imports),script)
testlog=(OUT/'evidencias/testes_metricas.log').read_text(encoding='utf-8',errors='replace')
check('Nove testes de métricas aprovados sem novo treinamento','Ran 9 tests' in testlog and testlog.strip().endswith('OK'))
associations=json.loads((OUT/'evidencias/associacoes_execucoes.json').read_text(encoding='utf-8'))
check('Associações nas avaliações originais dos seis AGs',len(associations)==6 and all(r['passed'] and sha(ROOT/r['path'])==r['sha256'] for r in associations))
ns={'a':'http://schemas.openxmlformats.org/drawingml/2006/main','p':'http://schemas.openxmlformats.org/presentationml/2006/main'}
with ZipFile(OUT/'apresentacao/apoio_rankings.pptx') as z:
    slides=sorted((n for n in z.namelist() if re.fullmatch(r'ppt/slides/slide\d+\.xml',n)),key=lambda n:int(re.search(r'slide(\d+)',n).group(1)))
    check('Apoio tem 19 slides e 165 linhas comparativas',len(slides)==19)
    records=[]
    for name in slides[:18]:
        root=ET.fromstring(z.read(name));table=root.find('.//a:tbl',ns)
        rr=table.findall('a:tr',ns)[1:]
        records.extend([[''.join(tc.itertext()) if False else ''.join(t.text or '' for t in tc.findall('.//a:t',ns)) for tc in row.findall('a:tc',ns)] for row in rr])
    check('Todos os 165 modelos constam nas tabelas editáveis do apoio',len(records)==165 and sum(r[2]=='ESM-2' for r in records)==15)
    expected=[r for b in BASES for r in sorted((r for r in cv if r['base']==b),key=lambda r:int(r['rank_cv']))]
    for row,r in zip(records,expected):
        assert row[0]==r['rank_cv'] and row[1]==r['model']
        representation=r['descriptors'].replace('esm2_vinicius','ESM-2').replace('CKSNAP_k5','CKSNAP(5)').replace('CKSAAGP_k1','CKSAAGP(1)').replace('+',' + ')
        assert row[2]==representation
        meansd=row[3].split('±')
        actual=[*meansd,*row[4:]]
        for text,key in zip(actual,['rmse_mean','rmse_std','mae_mean','r2_mean','cv_seconds']):
            tolerance=.00500001 if key=='cv_seconds' else .00050001
            assert abs(float(text.strip().replace(',','.'))-float(r[key]))<=tolerance
    check('Números das 165 linhas do PowerPoint conferidos com os dados',True)
with ZipFile(OUT/'apresentacao/apresentacao_esm2.pptx') as z:
    count=len([n for n in z.namelist() if re.fullmatch(r'ppt/slides/slide\d+\.xml',n)])
    charts=len([n for n in z.namelist() if re.fullmatch(r'ppt/(?:slides/)?charts/chart\d+\.xml',n)])
    check('Apresentação principal completa com gráficos nativos editáveis',count==20 and charts>=12,dict(slides=count,charts=charts))
internal=json.loads((OUT/'evidencias/verificacoes_dados.json').read_text(encoding='utf-8'))
check('Verificações internas aprovadas',internal['total']==internal['aprovadas'])
report=dict(total=len(checks),aprovadas=sum(x['passed'] for x in checks),verificacoes_gerador=internal['total'],testes_metricas=9,
            fontes=len(manifest),arquivos_protegidos=len(snapshot),alteracoes_autorizadas=changed,versao=versions[0],checks=checks)
(OUT/'evidencias/verificacao_final.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k!='checks'},ensure_ascii=False,indent=2))
