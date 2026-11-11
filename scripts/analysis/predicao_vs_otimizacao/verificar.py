"""Auditoria independente de resultados salvos; somente biblioteca padrão.

Não executa SAGAPEP, treinamentos, predições, buscas ou docking.
"""
from pathlib import Path
from collections import defaultdict
import ast
import csv
import hashlib
import json
import math
import re
import statistics as st
import tomllib

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'analises/predicao_vs_otimizacao'
TAB = OUT / 'tabelas'
BASES = ['UESB', 'LHS', 'Random']
checks = []


def check(name, passed, context=None):
    checks.append(dict(check=name, passed=bool(passed), context=context))
    if not passed: raise AssertionError(f'{name}: {context}')
def rows(path):
    with Path(path).open(encoding='utf-8', newline='') as f: return list(csv.DictReader(f))
def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(2**20), b''): h.update(block)
    return h.hexdigest()
def close(a, b):
    # DP com uma observação é indefinido e permanece vazio no CSV.
    if a == '' or a is None: return math.isnan(float(b))
    return math.isclose(float(a), float(b), abs_tol=1e-9, rel_tol=1e-11)
def groups(data, key):
    out = defaultdict(list)
    for r in data: out[key(r)].append(r)
    return out
def true(x): return str(x).lower() == 'true'
def stats(g):
    p = [float(r['predicted_score']) for r in g]
    y = [float(r['observed_docking_score']) for r in g]
    error = [a-b for a, b in zip(p, y)]
    return dict(n=len(g), predicted_min=min(p), predicted_mean=st.mean(p), observed_min=min(y),
                observed_mean=st.mean(y), observed_median=st.median(y),
                observed_sd=st.stdev(y) if len(g) >= 2 else math.nan,
                mae=st.mean(abs(x) for x in error), rmse=math.sqrt(st.mean(x*x for x in error)), bias=st.mean(error))
def rank(values):
    return [(sum(v < x for v in values) + 1 + sum(v <= x for v in values)) / 2 for x in values]


manifest = json.loads((OUT / 'evidencias/fontes_sha256.json').read_text(encoding='utf-8'))
check('Todas as fontes preservadas por SHA-256', all(sha(ROOT / r['path']) == r['sha256'] for r in manifest), len(manifest))
protected = json.loads((ROOT / 'analises/evidencias_baseline/preservacao_antes.json').read_text(encoding='utf-8'))
allowed_versions = {'pyproject.toml', 'src/sagapep/cli.py', 'src/sagapep/artifacts.py'}
changed, unexpected = [], []
for path, expected in protected.items():
    p = ROOT / path
    if not p.exists() or sha(p) != expected:
        changed.append(path)
        if path not in allowed_versions:
            unexpected.append(path)
        else:
            data = p.read_bytes().replace(b'0.8.3', b'0.8.2')
            check('Mudança exclusiva da identificação de versão', hashlib.sha256(data).hexdigest() == expected, path)
check('Arquivos científicos originais inalterados', not unexpected,
      dict(inventariados=len(protected), alteracoes_esperadas=changed, inesperadas=unexpected))
versions = [tomllib.loads((ROOT / 'pyproject.toml').read_text(encoding='utf-8'))['project']['version']]
for file, pattern in [('src/sagapep/cli.py', r'version="SAGAPEP ([^"]+)"'),
                      ('src/sagapep/artifacts.py', r'"sagapep": "([^"]+)"')]:
    versions.append(re.search(pattern, (ROOT / file).read_text(encoding='utf-8')).group(1))
check('Pacote, CLI e metadados sincronizados na candidata', versions == ['0.8.3']*3)

cv = rows(TAB / 'tabela_01_ranking_preditivo.csv')
summary = rows(TAB / 'tabela_04_ranking_evolutivo.csv')
leaders = rows(TAB / 'tabela_02_lideres_preditivos.csv')
pairs = rows(TAB / 'tabela_03_peptideos_lideres.csv')
comparison = rows(TAB / 'tabela_05_correspondencia.csv')
top = rows(TAB / 'top10_original_pareado.csv')
runs = rows(TAB / 'vencedores_por_execucao.csv')
cohorts = rows(TAB / 'estatisticas_coortes_completas.csv')
check('150 combinações e 30 candidatos líderes sem duplicação de IDs', len(cv) == len(summary) == 150
      and len(pairs) == 30 and len({(r['base'], r['model_id']) for r in cv}) == 150)
raw_external = {}
for r in manifest:
    path = r['path']
    if path.endswith('/external_validation_peptides.csv'):
        raw_external.update({(x['model_id'], x['peptide']): x for x in rows(ROOT / path)})
raw_top = {}
raw_runs = {}
raw_cv = {}
for r in manifest:
    path = r['path']
    if path.endswith('/top10_by_model.csv'):
        raw_top.update({(x['model_id'], x['peptide']): x for x in rows(ROOT / path)})
    if path.endswith('/ga_runs.csv'):
        raw_runs.update({(x['model_id'], x['run']): x for x in rows(ROOT / path)})
    if path.endswith('/surrogate_cv_summary.csv'):
        data = rows(ROOT / path)
        if len(data) == 50: raw_cv.update({x['model_id']: x for x in data})
for base in BASES:
    g = sorted((r for r in cv if r['base'] == base), key=lambda r: int(r['predictive_rank']))
    orig = sorted((raw_cv[r['model_id']] for r in g), key=lambda r: (float(r['rmse_mean']), r['config']))
    check('Ranking CV reproduz o critério original', [r['model_id'] for r in g] == [r['model_id'] for r in orig], base)
    check('RMSE e DP originais, sem hold-out substituto', all(
        close(r['rmse_mean'], o['rmse_mean']) and close(r['rmse_std'], o['rmse_std'])
        and not r['holdout_rmse'] and not r['holdout_r2'] for r, o in zip(g, orig)), base)
    l = next(r for r in leaders if r['base'] == base)
    check('Líder fixado pelo critério original de CV', l['model_id'] == g[0]['model_id'], base)
check('Coorte Top 10 exatamente igual ao arquivo original, sem seleção pelo oráculo',
      {(r['model_id'], r['peptide']) for r in top} == set(raw_top) and len(top) == 1500)
for r in top:
    key = (r['model_id'], r['peptide'])
    original = raw_top[key]
    assert int(r['predicted_top10_rank']) == int(original['rank'])
    assert close(r['ga_recorded_prediction'], original['predicted_score'])
    if r['observed_docking_score']:
        e = raw_external[key]
        assert close(r['observed_docking_score'], e['observed_docking_score'])
        assert close(r['predicted_score'], original['predicted_score'])
    else:
        assert key not in raw_external
check('1.500 pares conferidos, incluindo as dez ausências', sum(bool(r['observed_docking_score']) for r in top) == 1490)

for r in summary:
    g = [x for x in top if x['model_id'] == r['model_id'] and x['observed_docking_score']]
    independent = stats(g)
    check('Estatísticas da configuração recalculadas independentemente',
          all(close(r[key], value) for key, value in independent.items()), r['base'] + ':' + r['config'])
    complete = len(g) == 10
    assert true(r['complete_top10']) == complete
    peer = [x for x in summary if x['base'] == r['base'] and true(x['complete_top10'])]
    if complete:
        expected_rank = 1 + sum(float(x['observed_mean']) < float(r['observed_mean']) for x in peer)
        assert int(float(r['ag_rank'])) == expected_rank
        expected_error_rank = 1 + sum(float(x['rmse']) < float(r['rmse']) for x in peer)
        assert int(float(r['external_error_rank'])) == expected_error_rank
    else:
        assert not r['ag_rank'] and not r['external_error_rank']
check('Rankings de média e erro restritos a Top 10 completos', True)
check('Cobertura completa por base', [sum(r['base'] == b and true(r['complete_top10']) for r in summary) for b in BASES] == [50, 45, 48])

for r in pairs:
    e = raw_external[(r['model_id'], r['peptide'])]
    error = float(e['predicted_score']) - float(e['observed_docking_score'])
    assert close(error, r['signed_error']) and close(abs(error), r['absolute_error'])
    assert not true(r['seen_in_training']) and true(r['within_applicability_domain'])
check('30 erros pareados com sinais corretos, fora do treino e dentro do AD', True)
for r in runs:
    original = raw_runs[(r['model_id'], r['run'])]
    assert original['best_peptide'] == r['best_peptide'] and original['seed'] == r['seed']
    assert close(original['predicted_score'], r['ga_recorded_prediction'])
    key = (r['model_id'], r['best_peptide'])
    assert bool(r['observed_docking_score']) == (key in raw_external)
    if key in raw_external:
        assert close(r['observed_docking_score'], raw_external[key]['observed_docking_score'])
check('1.500 vencedores por execução preservam seeds, identidade e ausências', len(runs) == 1500)
check('Cobertura dos vencedores dos líderes 4/10, 2/10 e 2/10',
      [int(float(r['n_run_winners_external'])) for r in leaders] == [4, 2, 2])

for r in cohorts:
    mid = r['model_id']
    if r['cohort'] == 'top10_original_observado':
        g = [x for x in top if x['model_id'] == mid and x['observed_docking_score']]
    elif r['cohort'] == 'todos_pareados':
        g = [x for (m, p), x in raw_external.items() if m == mid]
    elif r['cohort'] == 'todos_pareados_fora_treino':
        g = [x for (m, p), x in raw_external.items() if m == mid and not true(x['seen_in_training'])]
    else:
        g = [x for x in runs if x['model_id'] == mid and x['observed_docking_score']]
    calculated = stats(g)
    assert all(close(r[key], value) for key, value in calculated.items())
check('600 resumos de coorte reproduzidos sem confundir candidatos e execuções', len(cohorts) == 600)
for r in comparison:
    l = next(x for x in summary if x['model_id'] == r['predictive_model_id'])
    e = min((x for x in summary if x['base'] == r['base'] and true(x['complete_top10'])), key=lambda x: (float(x['observed_mean']), x['config']))
    assert r['evolutionary_model_id'] == e['model_id']
    assert close(r['mean_difference'], float(l['observed_mean']) - float(e['observed_mean']))
    assert not true(r['coincided']) and not true(r['complete_seed_average_available'])
check('Diferenças entre líderes na mesma unidade de agregação', True)
for r in rows(TAB / 'correlacao_exploratoria.csv'):
    g = [x for x in summary if x['base'] == r['base'] and true(x['complete_top10'])]
    rho = st.correlation(rank([float(x['cv_rmse']) for x in g]), rank([float(x['observed_mean']) for x in g]))
    check('Spearman recalculado por ranks médios', close(r['spearman'], rho), r['base'])

extra_sources = json.loads((OUT/'evidencias/fontes_melhores_execucoes_sha256.json').read_text(encoding='utf-8'))
membership_checks = json.loads((OUT/'evidencias/verificacao_membership.json').read_text(encoding='utf-8'))
check('Três fontes complementares preservadas e membership original conferido',
      len(extra_sources) == len(membership_checks) == 3 and all(x['passed'] for x in membership_checks)
      and all(sha(ROOT/r['path']) == r['sha256'] for r in extra_sources))
available = rows(TAB/'melhor_observado_disponivel_por_execucao.csv')
available_summary = rows(TAB/'estatisticas_melhores_disponiveis_por_execucao.csv')
external_by_model = groups(list(raw_external.values()), lambda r: r['model_id'])
for r in available:
    g = [x for x in external_by_model[r['model_id']] if int(r['run']) in {int(t.strip()) for t in x['runs_evaluated'].split(';')}
         and true(x['within_applicability_domain']) and (r['scope'] != 'novos_AD' or not true(x['seen_in_training']))]
    assert len(g) == int(r['n_observed_available'])
    if not g: assert not r['peptide'] and not r['observed_docking_score']
    else:
        best=min(g,key=lambda x:(float(x['observed_docking_score']), x['peptide']))
        assert r['peptide'] == best['peptide'] and close(r['observed_docking_score'], best['observed_docking_score'])
for r in available_summary:
    g=[x for x in available if (x['model_id'],x['scope']) == (r['model_id'],r['scope']) and x['observed_docking_score']]
    assert len(g) == int(r['n_runs_with_any_observation']) and not r['ag_rank']
    if g:
        calculated=stats(g)
        assert close(r['observed_mean'],calculated['observed_mean']) and close(r['observed_sd'],calculated['observed_sd'])
check('3.000 melhores disponíveis por busca e 300 resumos conferidos, sem ranking artificial',len(available)==3000 and len(available_summary)==300)

tex1 = (TAB / 'tabela_01_ranking_preditivo.tex').read_text(encoding='utf-8')
tex4 = (TAB / 'tabela_04_ranking_evolutivo.tex').read_text(encoding='utf-8')
check('Destaques dos nove Top 3 e três líderes', tex1.count(r'\textbf{') == 9*8 and tex4.count(r'\textbf{') == 3*7)
check('Tabelas de ranking contêm todas as 150 configurações',
      sum(' & ' in line and 'ND & ND' in line for line in tex1.splitlines()) +
      sum(' & ' in line and r'\textbf{ND} & \textbf{ND}' in line for line in tex1.splitlines()) == 150
      and sum(bool(re.match(r'(?:\\textbf\{)?(?:UESB|LHS|Random)\}?\s*&', line))
              for line in tex4.splitlines()) == 150)
log = (OUT / '.build/predicao_vs_otimizacao.log').read_text(encoding='utf-8', errors='replace')
check('LaTeX sem caixas excedentes ou insuficientes', 'Overfull' not in log and 'Underfull' not in log)
check('Cinco figuras PDF/PNG e documento compilado disponíveis',
      len(list((OUT/'figuras').glob('*.pdf'))) == len(list((OUT/'figuras').glob('*.png'))) == 5
      and (OUT/'predicao_vs_otimizacao.pdf').stat().st_size > 10000)
for script in ['analisar.py', 'documentar.py']:
    tree = ast.parse((Path(__file__).parent/script).read_text(encoding='utf-8'))
    imports = [a.name.split('.')[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
    imports += [n.module.split('.')[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module]
    check('Composição sem importar framework, estimadores ou bundles', not {'sagapep', 'sklearn', 'joblib'} & set(imports), script)
test_log = (OUT / 'evidencias/testes_metricas.log').read_text(encoding='utf-8', errors='replace')
check('Nove testes existentes de métricas aprovados, sem treino ou AG', 'Ran 9 tests' in test_log and test_log.strip().endswith('OK'))
internal = json.loads((OUT / 'evidencias/verificacoes_dados.json').read_text(encoding='utf-8'))
check('Verificações do gerador aprovadas', internal['total'] == internal['aprovadas'] == 205)
report = dict(total=len(checks), aprovadas=sum(r['passed'] for r in checks), verificacoes_gerador=internal['total'],
              testes_metricas=9, fontes_preservadas=len(manifest), originais_inventariados=len(protected),
              alteracoes_somente_versao=changed, sha256_pdf=sha(OUT/'predicao_vs_otimizacao.pdf'), checks=checks)
(OUT / 'evidencias/verificacao_final.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
print(json.dumps({k: v for k, v in report.items() if k != 'checks'}, ensure_ascii=False, indent=2))
