"""Confere memberships e previsões externas nas avaliações originais de cada AG."""
from pathlib import Path
import hashlib,json
import numpy as np
import pandas as pd
R=Path(__file__).resolve().parents[3];O=R/'analises/comparativo_com_esm2'
inventory=pd.read_csv(O/'dados/inventario_ag.csv');external=pd.read_csv(O/'dados/pares_externos_completos.csv');evidence=[]
for row in inventory.loc[inventory.status.eq('incluído')].itertuples():
    path=R/row.folder/'ga_evaluations.csv'
    e=external.loc[external.base.eq(row.base)&external.family.eq(row.family)]
    lookup=e.set_index(['model_id','peptide']);seen={key:set() for key in lookup.index}
    for chunk in pd.read_csv(path,usecols=['model_id','peptide','run','predicted_score','within_applicability_domain'],chunksize=150000):
        matched=chunk.merge(e[['model_id','peptide','predicted_score','within_applicability_domain']],on=['model_id','peptide'],suffixes=('_ga','_external'),validate='many_to_one')
        assert np.allclose(matched.predicted_score_ga,matched.predicted_score_external,atol=1e-9,rtol=0)
        assert matched.within_applicability_domain_ga.eq(matched.within_applicability_domain_external).all()
        for key,g in matched.groupby(['model_id','peptide']):seen[key].update(g.run.astype(int))
    expected={key:{int(x.strip()) for x in str(v.runs_evaluated).split(';') if x.strip()} for key,v in lookup.iterrows()}
    assert seen==expected
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(2**20),b''):h.update(block)
    evidence.append(dict(base=row.base,family=row.family,path=path.relative_to(R).as_posix(),sha256=h.hexdigest(),passed=True,n_pairs=len(e)))
    print(row.base,row.family,len(e),'associações conferidas nas avaliações originais.')
(O/'evidencias/associacoes_execucoes.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
