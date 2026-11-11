"""Audita artefatos existentes, sem importar ou executar o framework.

Executar da raiz com Python 3.11+ após gerar e compilar o documento.
Esta verificação usa somente a biblioteca padrão.
"""
from pathlib import Path
import ast
import csv
import hashlib
import json
import math
import re
import statistics
from collections import defaultdict

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'analises/figuras_tabelas_experimentos'
DATA = OUT / 'dados_derivados'
BASES = ['UESB', 'LHS', 'Random']
MODELS = ['BR', 'RF', 'KNN', 'SVR', 'MLP']
DESCRIPTORS = ['AAC', 'AAL', 'CKSNAP_k5', 'CKSAAGP_k1', 'AAC+AAL',
               'AAC+CKSNAP_k5', 'AAC+CKSAAGP_k1', 'AAL+CKSNAP_k5',
               'AAL+CKSAAGP_k1', 'CKSNAP_k5+CKSAAGP_k1']
checks = []


def check(name, passed, details=None):
    checks.append(dict(check=name, passed=bool(passed), details=details))
    if not passed:
        raise AssertionError(f'{name}: {details}')


def rows(path):
    with path.open(encoding='utf-8', newline='') as stream:
        return list(csv.DictReader(stream))


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(2**20), b''):
            h.update(block)
    return h.hexdigest()


def close(a, b):
    return math.isclose(float(a), float(b), rel_tol=1e-11, abs_tol=1e-9)


def groups(data, key):
    result = defaultdict(list)
    for row in data:
        result[key(row)].append(row)
    return result


sources = json.loads((DATA / 'fontes_sha256.json').read_text(encoding='utf-8'))
check('SHA-256 de todas as fontes permanece igual',
      all(digest(ROOT / r['path']) == r['sha256'] for r in sources), len(sources))
protected = json.loads((ROOT / 'analises/evidencias_baseline/preservacao_antes.json').read_text(encoding='utf-8'))
changed = [p for p, expected in protected.items()
           if not (ROOT / p).exists() or digest(ROOT / p) != expected]
check('Dados, código, modelos e resultados originais preservados', not changed,
      dict(arquivos=len(protected), alterados=changed))
previous = json.loads((DATA / 'verificacoes.json').read_text(encoding='utf-8'))
check('Todas as conferências do gerador aprovadas',
      previous['total'] == previous['aprovadas'] == 245)

dataset_files = dict(UESB='data/base_uesb.csv', LHS='data/datasets/base_lhs.csv',
                     Random='data/datasets/base_random.csv')
stats = rows(DATA / 'tabela_01_estatisticas.csv')
for r in stats:
    original = rows(ROOT / dataset_files[r['base']])
    targets = [float(x['best_docking_score']) for x in original]
    lengths = [len(x['peptide_fasta_sequence']) for x in original]
    check(f'Tabela I: {r["base"]}', int(r['n']) == len(original) and all(
        close(r[f'{variable}_{stat}'], function(values))
        for variable, values in [('score', targets), ('length', lengths)]
        for stat, function in [('mean', statistics.mean), ('sd', statistics.stdev),
                               ('min', min), ('max', max)]))

cv = rows(DATA / 'tabela_03_metricas.csv')
check('Grade completa de 150 células sem duplicações', len(cv) == 150 and
      len({(r['base'], r['representation'], r['model']) for r in cv}) == 150)
for key, g in groups(cv, lambda r: (r['base'], r['model'])).items():
    best = min(g, key=lambda r: float(r['rmse_mean']))
    check(f'Negrito do menor RMSE: {key}', sum(r['bold'] == 'True' for r in g) == 1
          and best['bold'] == 'True')
cv_tex = (OUT / 'tabelas/tabela_03_validacao_cruzada.tex').read_text(encoding='utf-8')
cells = re.findall(r'\\(bestcv|cvcell)\{([^}]+)\}\{([^}]+)\}\{([^}]+)\}\{([^}]+)\}', cv_tex)
expected_cells = [('bestcv' if r['bold'] == 'True' else 'cvcell',
                   *(f'{float(r[k]):.3f}' for k in ['rmse_mean', 'rmse_std', 'r2_mean', 'r2_std'])) for r in cv]
check('150 valores e destaques da Tabela III correspondem ao CSV', cells == expected_cells)

oof = rows(DATA / 'figura_02_previsoes_oof.csv')
oof_metrics = rows(DATA / 'figura_02_metricas.csv')
for r in oof_metrics:
    points = [p for p in oof if p['base'] == r['base']]
    mean = statistics.mean(float(p['observed']) for p in points)
    sse = sum((float(p['predicted']) - float(p['observed']))**2 for p in points)
    sst = sum((float(p['observed']) - mean)**2 for p in points)
    best = min((x for x in cv if x['base'] == r['base']), key=lambda x: float(x['rmse_mean']))
    check(f'Figura 2: líder de CV e R² OOF {r["base"]}',
          best['model_id'] == r['model_id'] and close(r['pooled_oof_r2'], 1 - sse / sst)
          and len(points) == int(r['n_points']) == 10 * int(r['n_sequences']))

top = rows(DATA / 'tabela_05_peptideos_scores.csv')
summary = rows(DATA / 'tabela_05_resumo_configuracoes.csv')
by_config = groups(top, lambda r: (r['base'], r['model_id']))
check('Tabela V: 1.500 posições e 150 configurações', len(top) == 1500 and len(by_config) == len(summary) == 150)
for r in summary:
    g = sorted(by_config[(r['base'], r['model_id'])], key=lambda x: int(x['rank']))
    scores = [float(x['observed_score']) for x in g]
    assert len(g) == int(r['n']) == len({x['peptide'] for x in g}) == 10
    assert [int(x['rank']) for x in g] == list(range(1, 11)) and scores == sorted(scores)
    assert close(r['mean'], statistics.mean(scores)) and close(r['sd'], statistics.stdev(scores))
check('Ranks, sequências distintas, ordenação, médias e DP de todas as configurações', True)
source_tables = {p: rows(ROOT / p) for p in {r['source_file'] for r in top}}
for r in top:
    original = source_tables[r['source_file']][int(r['source_record_index_0base'])]
    assert original['model_id'] == r['model_id'] and original['peptide'] == r['peptide']
    assert close(original['observed_docking_score'], r['observed_score'])
check('Cada um dos 1.500 scores e sequências corresponde ao registro original', True)

tex = (OUT / 'tabelas/tabela_05_top10_docking.tex').read_text(encoding='utf-8')
panels = re.findall(r'\\begin\{minipage\}.*?\\end\{minipage\}', tex, re.S)
check('30 painéis indivisíveis da Tabela V', len(panels) == 30)
for panel, (base, descriptor) in zip(panels, ((b, d) for b in BASES for d in DESCRIPTORS)):
    g = {m: sorted((r for r in top if (r['base'], r['representation'], r['model']) == (base, descriptor, m)),
                  key=lambda r: int(r['rank'])) for m in MODELS}
    s = {r['model']: r for r in summary if (r['base'], r['representation']) == (base, descriptor)}
    expected = [float(g[m][i]['observed_score']) for i in range(10) for m in MODELS]
    expected += [float(s[m][field]) for field in ['mean', 'sd'] for m in MODELS]
    actual = [float(x) for x in re.findall(r'\\score\{([^}]+)\}', panel)]
    # Os CSVs têm 14 algarismos significativos; um valor no ponto médio pode
    # arredondar em direções distintas após serialização. Verificar meia unidade
    # da última casa exibida, sem exigir igualdade de floats nos empates.
    assert len(actual) == len(expected) and all(abs(a - b) <= .0005000001 for a, b in zip(expected, actual))
    global_min = min(float(r['observed_score']) for r in top if r['base'] == base)
    best_mean = min(float(r['mean']) for r in summary if r['base'] == base)
    actual_bold = [float(x) for x in re.findall(r'\{\\bfseries \\score\{([^}]+)\}\}', panel)]
    expected_bold = [v for v in expected[:50] if close(v, global_min)]
    expected_bold += [float(s[m]['mean']) for m in MODELS if close(s[m]['mean'], best_mean)]
    assert len(actual_bold) == len(expected_bold) and all(abs(a - b) <= .0005000001 for a, b in zip(expected_bold, actual_bold))
check('1.800 números e seis destaques da Tabela V correspondem às estatísticas',
      len(re.findall(r'\\score\{', tex)) == 1800 and tex.count(r'{\bfseries \score') == 6)
main = (OUT / 'resultados_experimentais.tex').read_text(encoding='utf-8')
order = ['tabela_01_', 'figura_01_', 'tabela_02_', 'tabela_03_', 'figura_02_', 'tabela_04_', 'tabela_05_']
check('Ordem exigida dos sete elementos', [main.index(x) for x in order] == sorted(main.index(x) for x in order))
check('PDF principal e figuras PDF/PNG existem', all((OUT / p).stat().st_size > 1000 for p in
      ['resultados_experimentais.pdf'] + [f'figuras/{n}.{s}' for n in
       ['figura_01_distribuicao_scores', 'figura_02_observado_previsto'] for s in ['pdf', 'png']]))
log = (OUT / '.build/resultados_experimentais.log').read_text(encoding='utf-8', errors='replace')
check('Compilação sem caixas excedentes ou insuficientes', 'Overfull' not in log and 'Underfull' not in log)
tree = ast.parse((Path(__file__).parent / 'gerar_resultados.py').read_text(encoding='utf-8'))
imports = [name.name.split('.')[0] for node in ast.walk(tree) if isinstance(node, ast.Import) for name in node.names]
imports += [node.module.split('.')[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module]
check('Gerador sem imports de treino, inferência, AG ou bundles', not {'sagapep', 'sklearn', 'joblib'} & set(imports))
report = dict(total=len(checks), aprovadas=sum(r['passed'] for r in checks),
              verificacoes_gerador=previous['total'], fontes_preservadas=len(sources),
              originais_preservados=len(protected), sha256_pdf=digest(OUT / 'resultados_experimentais.pdf'), checks=checks)
(DATA / 'verificacao_final.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print(json.dumps({k: v for k, v in report.items() if k != 'checks'}, ensure_ascii=False, indent=2))
