from pathlib import Path
import json
import numpy as np
import pandas as pd
R=Path(__file__).resolve().parents[3];O=R/'analises/comparativo_com_esm2';D=O/'dados'
files={'ranking':'ranking_preditivo.csv','ag':'ranking_ag_top10_original.csv','leaders':'lideres_ampliados.csv',
       'pairs':'lideres_peptideos.csv','comparison':'correspondencia_lideres.csv','changes':'mudanca_lideres.csv',
       'paired':'comparacao_por_regressor.csv','bases':'estatisticas_bases.csv','ga_inventory':'inventario_ag.csv',
       'external_inventory':'inventario_docking.csv','available':'melhores_disponiveis_resumos.csv'}
frames={k:pd.read_csv(D/v) for k,v in files.items()}
data={k:json.loads(df.to_json(orient='records')) for k,df in frames.items()}
h=pd.read_csv(D/'historico_ag.csv');traces={}
for c in frames['changes'].itertuples():
    traces[c.base]={}
    for kind,mid in [('trad',c.previous_model_id),('esm',c.new_model_id)]:
        g=h.loc[h.model_id.eq(mid)].groupby('generation').best_fitness.agg(['mean','std']).reset_index()
        traces[c.base][kind]=json.loads(g.to_json(orient='records'))
data['traces']=traces
ext=pd.read_csv(D/'pares_externos_completos.csv')
data['best_external']=json.loads(ext.sort_values(['observed_docking_score','config','peptide']).groupby('base').head(1).to_json(orient='records'))
data['coverage']=[]
for b in ['UESB','LHS','Random']:
    g=frames['ag'].loc[frames['ag'].base.eq(b)]
    data['coverage'].append(dict(base=b,selected=int(g.selected_n.sum()),observed=int(g.n.sum()),ranked=int(g.complete_top10.sum())))
data['initial_aac']=json.loads(pd.read_csv(R/'results/modular/training_20261030T212538_b0600ed85b77/surrogate_cv_summary.csv').to_json(orient='records'))
data['source_files']=[str(x) for x in files.values()]
(D/'apresentacao.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print('Dados da apresentação: 165 configurações, 20 slides principais e apoio de 19 slides.')
