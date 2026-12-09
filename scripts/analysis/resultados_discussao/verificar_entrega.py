"""Confere a entrega acadêmica e seus vínculos com os resultados recalculados."""
from pathlib import Path
import hashlib
import json
import re
import subprocess
import sys
from decimal import Decimal, ROUND_HALF_UP

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'analises/resultados_discussao'
errors = []
checks = []


def check(condition, name):
    checks.append(name)
    if not condition:
        errors.append(name)


required = ['inventario_experimentos.md','comparacao_sagapep.md','resultados_discussao.md',
            'rastreabilidade.md','lacunas_experimentais.md','README.md','revisao_critica.md']
for name in required:
    check((OUT/name).exists(), 'Documento: '+name)

manuscript = (OUT/'resultados_discussao.md').read_text(encoding='utf-8')
for n in range(1,8):
    check(len(re.findall(r'\*\*Figura '+str(n)+r'\.',manuscript))==1, f'Legenda única Figura {n}')
for n in range(1,7):
    check(len(re.findall(r'\*\*Tabela '+str(n)+r'\.',manuscript))==1, f'Legenda única Tabela {n}')
links = 0
for path in OUT.rglob('*.md'):
    for target in re.findall(r'\]\(([^)]+)\)',path.read_text(encoding='utf-8')):
        if '://' in target or target.startswith('#'):
            continue
        target=target.split('#')[0].split(' "')[0]
        links+=1
        check((path.parent/target).exists(),f'Link local em {path.name}: {target}')

summary=json.loads((OUT/'evidencias/resumo.json').read_text(encoding='utf-8'))
published=json.loads((OUT/'evidencias/sagapep_recalculado.json').read_text(encoding='utf-8'))
cv=pd.read_csv(OUT/'tabelas/tabela_1_cv.csv').set_index('config')
ga=pd.read_csv(OUT/'tabelas/tabela_3_ag.csv').set_index('config')
ext=pd.read_csv(OUT/'tabelas/tabela_4_externa.csv')
ext=ext[ext.evaluation_set=='top10'].set_index('config')

def number(value, digits=3):
    # Remove apenas ruído binário além da precisão editorial e usa meio para fora.
    exact=Decimal(str(round(float(value),10)))
    rounded=exact.quantize(Decimal(1).scaleb(-digits),rounding=ROUND_HALF_UP)
    return f'{rounded:.{digits}f}'.replace('.',',').replace('-','−')

# Confere a representação textual dos resultados, inclusive sinais e arredondamentos.
for cfg in ['BR_AAL_CKSNAP_k5','RF_AAC_CKSAAGP_k1','BR_CKSNAP_k5','RF_AAC','BR_AAL','SVR_AAL','MLP_AAL','KNN_CKSNAP_k5']:
    for column in ['rmse_mean','rmse_std','mae_mean','r2_mean']:
        check(number(cv.loc[cfg,column]) in manuscript,f'Tabela1: {cfg}/{column}')
for cfg in ['BR_AAL_CKSNAP_k5','BR_CKSNAP_k5','BR_AAL','RF_AAC']:
    for column in ['mean','sd','ci95_low','ci95_high']:
        check(number(ga.loc[cfg,column]) in manuscript,f'Tabela3: {cfg}/{column}')
for cfg in ['RF_CKSAAGP_k1','BR_AAL','BR_AAL_CKSNAP_k5','BR_CKSNAP_k5','MLP_CKSAAGP_k1']:
    for column in ['rmse','bias','observed_min','observed_mean']:
        check(number(ext.loc[cfg,column]) in manuscript,f'Tabela4: {cfg}/{column}')
for key in ['mae','rmse','bias','spearman','kendall','selection_regret']:
    check(number(published[key]) in manuscript,'Reanálise publicada: '+key)
best=pd.read_csv(OUT/'tabelas/tabela_5_candidatos.csv')
for row in best.itertuples():
    check(row.peptide in manuscript and number(row.observed_docking_score) in manuscript,
          'Candidato/score: '+row.peptide)
check('9,89%' in manuscript and np.isclose(summary['cv_relative_reduction'],.098887586677), 'Ganho relativo interno')
check(summary['external_unique']==483 and summary['top10_unique']==480,'Denominadores externos/Top10 distintos')
check(summary['top10_constant_models']==9,'Previsões constantes identificadas')

preservation=json.loads((OUT/'evidencias/preservacao.json').read_text(encoding='utf-8'))
check(not preservation.get('unexpected_changes',preservation.get('changed')), 'Fontes científicas preservadas')
for path in ['docs/references/sagapep_cec2024.pdf','docs/references/Proposta_Tese.pdf']:
    check((ROOT/path).read_bytes().startswith(b'%PDF-'),'PDF de referência: '+path)
pyproject=(ROOT/'pyproject.toml').read_text(encoding='utf-8')
version=re.search(r'^version = "([^"]+)"',pyproject,re.M).group(1)
check(f'SAGAPEP {version}' in (ROOT/'src/sagapep/cli.py').read_text(encoding='utf-8'),'Versão CLI sincronizada')
check(f'"sagapep": "{version}"' in (ROOT/'src/sagapep/artifacts.py').read_text(encoding='utf-8'),'Versão metadados sincronizada')
check(version=='0.7.1','Candidata PATCH 0.7.1')
log=(OUT/'evidencias/testes_unittest.log').read_text(encoding='utf-8',errors='replace')
check(bool(re.search(r'Ran 212 tests',log)) and bool(re.search(r'^OK(?:\s|$)',log,re.M)), 'Suíte obrigatória de 212 testes concluída')
result=dict(checks=len(checks),local_links=links,errors=errors,version=version,
            git_head_before_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
            manuscript_sha256=hashlib.sha256(manuscript.encode()).hexdigest())
(OUT/'evidencias/verificacao_entrega.json').write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False,indent=2))
sys.exit(bool(errors))
