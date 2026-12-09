import fs from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL,fileURLToPath} from 'node:url';
const ROOT=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../../..');
const OUT=path.join(ROOT,'analises/comparativo_com_esm2');
const BUILD=path.join(OUT,'.build/pptx');
const RUNTIME='C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1105-1297-0_26.1105.1297.0_x64__3k8sg7r9htsxt/dependencies';
const MODULES=path.join(RUNTIME,'node/node_modules');
const SKILL='C:/Users/amaur/.codex/plugins/cache/openai-primary-runtime/presentations/26.1105.12137/skills/presentations';
process.env.RUNTIME_NODE_MODULES=MODULES;
const {Presentation,PresentationFile}=await import(pathToFileURL(path.join(MODULES,'@oai/artifact-tool/dist/artifact_tool.mjs')).href);
const {finalizePresentation,resolvePresentationFont,applyPresentationChartFont,makeNativeBulletParagraphs}=await import(pathToFileURL(path.join(SKILL,'container_tools/artifact_tool_utils.mjs')).href);
await fs.mkdir(BUILD,{recursive:true});
const D=JSON.parse(await fs.readFile(path.join(OUT,'dados/apresentacao.json'),'utf8'));
const FONT=resolvePresentationFont({fontFamily:'Arial'});
const C={blue:'#164c78',teal:'#087e83',ink:'#172b3b',gray:'#536571',light:'#edf3f8',line:'#d2dde6',white:'#ffffff',traditional:'#8996a1',both:'#7c4ba1',green:'#24864a'};
const BASES=['UESB','LHS','Random'];const W=1600,H=900;
const main=Presentation.create({slideSize:{width:W,height:H}});const support=Presentation.create({slideSize:{width:W,height:H}});
const tables=[],charts=[],notes=[];
const f=(x,n=3)=>x===null||x===undefined?'ND':Number(x).toLocaleString('pt-BR',{minimumFractionDigits:n,maximumFractionDigits:n,useGrouping:false});
const desc=x=>x.replaceAll('esm2_vinicius','ESM-2').replaceAll('CKSNAP_k5','CKSNAP(5)').replaceAll('CKSAAGP_k1','CKSAAGP(1)').replaceAll('+',' + ');
const cfg=r=>r.model+' + '+desc(r.descriptors);
const conf=c=>cfg(D.ranking.find(r=>r.config===c));
function txt(s,text,x,y,w,h,size=32,color=C.ink,bold=false,align='left'){
 const a=s.shapes.add({geometry:'textbox',position:{left:x,top:y,width:w,height:h},fill:'none',line:{fill:'none',width:0}});
 a.text=String(text);a.text.style={typeface:FONT,fontSize:size,color,bold,alignment:align,verticalAlignment:'top',wrap:'square',autoFit:'none',insets:0};return a;
}
function title(s,text,n,total){s.background.fill=C.white;txt(s,text,72,55,1456,90,46,C.blue,true);txt(s,`${String(n).padStart(2,'0')} / ${total}`,1428,848,100,30,22,C.gray,false,'right');}
function foot(s,text){txt(s,text,72,786,1420,52,23,C.gray);}
function table(s,headers,rows,{x=72,y=180,w=1456,h=455,widths,size=28,highlight=[]}={}){
 const values=[headers,...rows].map(row=>row.map(v=>String(v??'ND')));
 const t=s.tables.add({rows:values.length,columns:headers.length,left:x,top:y,width:w,height:h,columnWidths:widths,values});
 t.styleOptions={headerRow:true,bandedRows:false};t.borders.assign({style:'solid',fill:C.line,width:.8});
 for(let i=0;i<values.length;i++){
  t.rows[i].height=h/values.length;
  for(let j=0;j<headers.length;j++){
   const c=t.getCell(i,j);c.fill=i===0?C.blue:highlight.includes(i)?C.light:C.white;
   c.text.style={typeface:FONT,fontSize:size,bold:i===0||highlight.includes(i),color:i===0?C.white:C.ink,verticalAlignment:'middle',autoFit:'none'};
  }
 }
 t.cells.block({row:0,column:0,rowCount:values.length,columnCount:headers.length}).assign({margins:{left:12,right:10,top:8,bottom:8}});return t;
}
function bullets(s,items,{y=185,size=35,h=555}={}){
 const t=txt(s,'',80,y,1430,h,size);t.text=makeNativeBulletParagraphs(items,{marginLeftPoints:22,hangingPoints:11,spaceAfterPoints:22});
 t.text.style={typeface:FONT,fontSize:size,color:C.ink,autoFit:'none',wrap:'square',insets:0};
}
function chart(s,type,options){
 if(type==='scatter'){
  const values=options.series.flatMap(r=>r.values).filter(Number.isFinite);
  const ymin=options.yAxis?.min??Math.floor(Math.min(...values)/10)*10-10;
  const ymax=options.yAxis?.max??Math.ceil(Math.max(...values)/10)*10+10;
  options.xAxis={position:'bottom',tickLabelPosition:'low',crossesAt:options.xAxis?.min??0,...options.xAxis};
  options.yAxis={position:'left',tickLabelPosition:'low',crossesAt:ymin,min:ymin,max:ymax,...options.yAxis};
  for(const series of options.series){if(series.marker?.fill)series.fill=series.marker.fill;}
 }
 const c=s.charts.add(type,{chartFill:C.white,plotAreaFill:C.white,titlePlacement:options.title?'aboveChart':'none',...options});applyPresentationChartFont(c,{fontFamily:FONT});return c;
}
function add(n,name,kind='text',items=[],time=1.3){
 const s=main.slides.add();title(s,name,n,20);if(kind==='table')tables.push(n);if(kind==='chart')charts.push(n);
 const note={slide:n,title:name,time,points:items};notes.push(note);
 s.speakerNotes.text=`Tempo sugerido: ${time} min.\n\n${items.join('\n\n')}\n\nFontes locais: analises/comparativo_com_esm2/dados/; rastreabilidade.md; evidencias/fontes_sha256.json.\nNão houve treino, inferência, AG ou docking nesta análise.`;
 return s;
}
function box(s,text,x,y,w=310,h=125){const a=s.shapes.add({geometry:'rect',position:{left:x,top:y,width:w,height:h},fill:C.light,line:{fill:C.blue,width:1.5}});a.text=text;a.text.style={typeface:FONT,fontSize:28,color:C.ink,alignment:'center',verticalAlignment:'middle',insets:12,autoFit:'none'};return a;}
function arrow(s,a,b,fromSide='right',toSide='left'){s.shapes.connect(a,b,{kind:'straight',fromSide,toSide,line:{fill:C.blue,width:2.2},tail:{type:'triangle',width:'sm',length:'sm'}});}
{
 const s=add(1,'Comparação experimental com ESM-2','text',['BR + ESM-2 lidera a CV nas três bases. A melhor média externa do Top 10 coincide em UESB e LHS; Random mantém BR + AAL.','165 combinações, seis campanhas AG completas. As evidências externas continuam exploratórias.'],.8);
 txt(s,'BR + ESM-2 lidera a validação cruzada\nnas três bases',78,195,1435,160,56,C.blue,true);
 txt(s,'UESB • LHS • Random',78,410,1435,70,40,C.teal,true);
 txt(s,'55 configurações por base\n2 de 3 coincidências entre liderança preditiva e melhor média externa',78,535,1435,145,35);
 foot(s,'Edição ampliada de 11/11/2026. Modelos estáticos, resultados existentes e docking exploratório.');
}
{
 const s=add(2,'Critérios de comparação','text',['Separar a qualidade preditiva no desenvolvimento da qualidade dos candidatos e da média entre execuções.','Não usar os retornos externos para redefinir o líder de CV. O conjunto ampliado inclui os cinco novos modelos ESM-2.']);
 bullets(s,['Predição: menor RMSE médio da CV original, dentro de cada base.','Candidatos: média externa do Top 10 salvo por previsão, com cobertura 10/10.','Buscas: vencedores previstos e melhores observados disponíveis são agregações separadas.','Um indivíduo extremo não substitui média, cobertura ou dispersão.']);
 foot(s,'DP entre dobras, candidatos e buscas descreve unidades distintas.');
}
{
 const s=add(3,'Arquitetura avaliada','text',['A representação ESM-2 entra como rota opcional de atributos, sem realimentação de docking para retreino.','Modelo e domínio ficam congelados; a validação externa associa referências de rank 1.']);
 const a=box(s,'Bases auditadas\nSequência + score',72,190),b=box(s,'Atributos\nTradicionais ou ESM-2',455,190),c=box(s,'CV 10 × 10\nSeleção por RMSE',838,190),d=box(s,'Ajuste final\nModelo + AD',1220,190,310);
 arrow(s,a,b);arrow(s,b,c);arrow(s,c,d);
 const e=box(s,'AG: dez buscas\nModelo congelado',1220,465,310),f1=box(s,'Candidatos\nTop 10 por previsão',838,465),g=box(s,'Oráculo externo\nHPEPDOCK / ITScore',455,465),h=box(s,'Associação e análise\nSem atualização online',72,465);
 arrow(s,d,e,'bottom','top');arrow(s,e,f1,'left','right');arrow(s,f1,g,'left','right');arrow(s,g,h,'left','right');
 foot(s,'ESM-2 fornece atributos para regressão. Não é preditor direto de docking nem aprendizagem ativa.');
}
{
 const s=add(4,'Bases de dados preservadas','table',['Mesmos CSVs e alvos nas duas famílias; fingerprints e associações de CV conferidos.','LHS e Random compartilham 28 sequências na análise histórica; não são réplicas independentes.']);
 table(s,['Base','Peptídeos','Comprimento','Score médio ± DP'],D.bases.map(r=>[r.base,r.n,`${r.length_min}–${r.length_max}`,`${f(r.score_mean)} ± ${f(r.score_sd)}`]),{h:270,widths:[205,240,300,711],size:31});
 bullets(s,['UESB: sequências de 7 a 46 resíduos; AG procura comprimentos de 2 a 10.','LHS e Random: 296 sequências, incluindo 20 monômeros por base.'],{y:530,h:220,size:33});
 foot(s,'O acréscimo de uma representação não acrescenta observações ao dataset.');
}
{
 const s=add(5,'Contrato ESM-2 executado','table',['Checkpoint facebook/esm2_t6_8M_UR50D, revisão fixa c731040fcd8d73dceaa04b0a8e6329b345b0f5df.','Pooling inclui BOS/EOS com máscara 1, interpretação operacional registrada. Não há fine-tuning.']);
 table(s,['Componente','Configuração observada'],[
 ['Checkpoint','ESM-2 t6 / 8M, pesos congelados'],['Camada e dimensão','Último bloco (6), 320 atributos'],['Tokenização','Padding fixo de 50 tokens; sem truncamento'],['Pooling','Média das posições com attention_mask = 1, incluindo BOS/EOS'],['Precisão / execução','Float32, CPU, lotes de 32, cache bruto por sequência'],['Regressão','StandardScaler + BR / RF / KNN / SVR / MLP']
 ],{y:170,h:545,widths:[370,1086],size:29});
 foot(s,'A representação foi extraída nos experimentos existentes. Esta análise não carregou pesos ou gerou embeddings.');
}
{
 const s=add(6,'Pré-processamento e protocolo de validação','table',['Comparar os pipelines como executados. A diferença de pré-processamento impede atribuição causal somente ao embedding.','Na CV, seed do estimador 42 + fold. Ajuste final e seeds do AG variam com configuração; pareamento de representações não foi ativado.']);
 table(s,['Família','Pré-processamento antes do regressor'],[['BR tradicional','Centralização e normalização L2 legada'],['Outros tradicionais','Atributos na escala histórica'],['Todos com ESM-2','StandardScaler ajustado em cada dobra']],{y:175,h:285,widths:[390,1066],size:31});
 bullets(s,['CV repetida 10 × 10, seed 42 e mesmas associações fold/linha nas duas famílias.','Nenhuma das seis grades usa hold-out: test_fraction = 0.','AD próprio de cada representação; seeds finais e de busca não pareadas.'],{y:515,h:250,size:31});
 foot(s,'Não houve tuning. Mesmos defaults dos regressores, dados e protocolo nominal de AG.');
}
{
 const s=add(7,'Inventário de campanhas e cobertura','table',['Três grades tradicionais e três ESM-2; 165 combinações válidas. O AAC LHS inicial não entra em dobro.','LHS tem uma tentativa incompleta sem ga_runs.csv, não contada como réplica. O docking ESM-2 usa a campanha LHS concluída de 15:13 UTC.']);
 table(s,['Base','Família','Modelos','Buscas AG','Top 10 observado'],BASES.flatMap(b=>['Tradicional','ESM-2'].map(fam=>{const g=D.ag.filter(r=>r.base===b&&r.family===fam);return[b,fam,g.length,g.reduce((a,r)=>a+r.n_runs,0),`${g.reduce((a,r)=>a+r.n,0)}/${g.length*10}`];})),{y:170,h:500,widths:[180,310,230,300,436],size:29});
 txt(s,'Total: 1.650 buscas concluídas; 1.640 dos 1.650 candidatos selecionados têm referência externa.',78,700,1430,65,31);
 foot(s,'Ausências não são preenchidas por previsões. Somente listas completas recebem posição AG.');
}
{
 const s=add(8,'BR + ESM-2 lidera a CV nas três bases','table',['Os rankings passam a ter 55 modelos por base. Os valores históricos não foram recalculados por modelos novos.','ESM-2 supera o antigo líder em 11,00%, 42,24% e 34,83% de RMSE, descritivamente.']);
 BASES.forEach((b,i)=>{txt(s,b,78+i*500,165,460,45,34,C.blue,true);const g=D.ranking.filter(r=>r.base===b).sort((a,b)=>a.rank_cv-b.rank_cv).slice(0,3);table(s,['#','Pipeline','RMSE ± DP'],g.map(r=>[r.rank_cv,cfg(r),`${f(r.rmse_mean)} ± ${f(r.rmse_std)}`]),{x:72+i*500,y:225,w:475,h:340,widths:[45,255,175],size:25,highlight:[1]});const change=D.changes.find(r=>r.base===b);txt(s,`Redução frente ao líder tradicional:\n${f(change.rmse_reduction_pct,2)}%`,78+i*500,625,460,110,31,C.teal,true);});
 foot(s,'DP entre 100 dobras correlacionadas. Não é intervalo de confiança ou prova de superioridade estatística.');
}
{
 const s=add(9,'ESM-2 por família de regressor','chart',['ESM-2 tem menor RMSE em seis de 15 comparações: BR e KNN nas três bases.','RF, SVR e MLP não superam a melhor representação tradicional correspondente.']);
 BASES.forEach((b,i)=>{const g=['BR','RF','KNN','SVR','MLP'].map(m=>D.paired.find(r=>r.base===b&&r.model===m));chart(s,'bar',{position:{left:62+i*500,top:175,width:480,height:530},title:b,titleTextStyle:{fontSize:30,bold:true,fill:C.blue},categories:g.map(r=>r.model),
 series:[{name:'Melhor tradicional',values:g.map(r=>r.classical_rmse),fill:C.traditional},{name:'ESM-2',values:g.map(r=>r.esm_rmse),fill:C.teal}],hasLegend:true,legend:{position:'bottom',textStyle:{fontSize:21}},barOptions:{direction:'column',grouping:'clustered',gapWidth:55},xAxis:{textStyle:{fontSize:22}},yAxis:{min:0,title:'RMSE CV',textStyle:{fontSize:21},majorGridlines:{fill:C.line,width:1}}});});
 foot(s,'Melhor tradicional selecionada dentro do mesmo regressor e da mesma base. Escalas verticais por painel.');
}
{
 const s=add(10,'Instabilidade do MLP e limites de interpretação','table',['Manter o MLP desfavorável na comparação. Sua baixa qualidade não pode ser removida do inventário para favorecer ESM-2.','Max_iter é aviso de convergência do otimizador, não resultado de docking.']);
 table(s,['Base','Representação','RMSE ± DP','R² médio','Dobras max_iter'],BASES.map(b=>D.ranking.find(r=>r.base===b&&r.model==='MLP'&&r.family==='ESM-2')).map(r=>[r.base,'ESM-2',`${f(r.rmse_mean)} ± ${f(r.rmse_std)}`,f(r.r2_mean),`${r.mlp_max_iter_reached_folds}/100`]),{y:185,h:315,widths:[180,280,470,240,286],size:30});
 bullets(s,['UESB: dispersão elevada e R² médio negativo.','LHS e Random: limite de 300 iterações alcançado em todas as dobras.','Uma campanha por configuração não demonstra estabilidade entre treinamentos.'],{y:545,h:225,size:31});
 foot(s,'As métricas e os avisos são reproduzidos dos folds armazenados. Não houve ajuste de hiperparâmetros.');
}
{
 const s=add(11,'Protocolo do algoritmo genético','table',['Os seis AGs completos têm mesmo orçamento nominal e operadores históricos.','A aceitação pelo AD é calculada em atributos de cada representação; os espaços viáveis não são idênticos.']);
 table(s,['Parâmetro','Configuração'],[['Buscas por modelo','10 seeds distintas; modelo e AD congelados'],['População / torneio','50 indivíduos / torneio de tamanho 3'],['Gerações','50, sem parada antecipada'],['Cruzamento / mutação','1,0 / 0,30'],['Comprimento / objetivo','2–10 resíduos / minimizar previsão'],['Domínio de aplicabilidade','Percentil 95, próprio de cada representação']],{y:170,h:550,widths:[450,1006],size:30});
 foot(s,'As curvas previstas não são curvas do oráculo. O ciclo avaliado não atualiza o surrogate com docking.');
}
{
 const s=add(12,'Convergência do fitness previsto','chart',['Comparar o antigo líder tradicional e BR + ESM-2, sempre dez buscas por configuração.','A tabela inferior traz média e DP finais. Fitness de surrogates diferentes não define ranking de qualidade externa.']);
 BASES.forEach((b,i)=>{const t=D.traces[b];chart(s,'scatter',{position:{left:62+i*500,top:170,width:480,height:365},title:b,titleTextStyle:{fontSize:30,bold:true,fill:C.blue},
 series:[{name:'Líder tradicional',xValues:t.trad.map(r=>r.generation),values:t.trad.map(r=>r.mean),line:{fill:C.traditional,width:2.5},marker:{symbol:'none'}},{name:'BR + ESM-2',xValues:t.esm.map(r=>r.generation),values:t.esm.map(r=>r.mean),line:{fill:C.teal,width:2.5},marker:{symbol:'none'}}],scatterOptions:{style:'line'},hasLegend:true,legend:{position:'bottom',textStyle:{fontSize:19}},xAxis:{min:0,max:50,title:'Geração',textStyle:{fontSize:20}},yAxis:{title:'Fitness previsto',textStyle:{fontSize:20},majorGridlines:{fill:C.line,width:1}}});});
 table(s,['Base','Final tradicional: média ± DP','Final BR + ESM-2: média ± DP'],BASES.map(b=>{const a=D.traces[b].trad.at(-1),e=D.traces[b].esm.at(-1);return[b,`${f(a.mean)} ± ${f(a.std)}`,`${f(e.mean)} ± ${f(e.std)}`];}),{y:555,h:215,widths:[220,618,618],size:24});
 foot(s,'DP entre dez buscas do modelo congelado. Não é docking nem comparação controlada de tempos de execução.');
}
{
 const s=add(13,'Resultados externos dos líderes BR + ESM-2','table',['Top 10 original com dez observações em cada líder e sem sequências de treino.','Os três modelos têm os menores RMSEs de CV, mas não os menores erros externos exploratórios.']);
 table(s,['Base','CV RMSE','Melhor externo','Média externa ± DP','RMSE externo','Pos. AG'],BASES.map(b=>D.leaders.find(r=>r.base===b)).map(r=>[r.base,f(r.cv_rmse),f(r.observed_min),`${f(r.observed_mean)} ± ${f(r.observed_sd)}`,f(r.rmse),`${r.rank_ag}/${r.rank_cohort_n}`]),{y:190,h:300,widths:[170,205,260,380,245,196],size:28});
 txt(s,'A média externa do Top 10 é diferente da média dos melhores indivíduos por execução.',78,555,1430,105,37,C.blue,true);
 foot(s,'Scores rank 1. MAE, RMSE e viés externos são diferenças exploratórias sob protocolos UNVERIFIED.');
}
{
 const s=add(14,'Previsão registrada versus docking externo','chart',['Trinta pareamentos exatos de sequência e modelo, não previsões de treinamento.','Na Random, BR + ESM-2 prevê scores numericamente mais favoráveis que os observados, com viés otimista. Não se afirma degradação de generalização sem protocolo comparável.']);
 BASES.forEach((b,i)=>{const g=D.pairs.filter(r=>r.base===b),l=D.leaders.find(r=>r.base===b);chart(s,'scatter',{position:{left:62+i*500,top:170,width:480,height:475},title:b,titleTextStyle:{fontSize:30,bold:true,fill:C.blue},series:[{name:'Candidatos',xValues:g.map(r=>r.observed_docking_score),values:g.map(r=>r.predicted_score),marker:{symbol:'circle',size:7,fill:C.teal},line:{fill:'none',width:0}},{name:'Identidade',xValues:[-320,-210],values:[-320,-210],line:{fill:C.gray,width:1.4},marker:{symbol:'none'}}],scatterOptions:{style:'lineWithMarkers'},hasLegend:false,xAxis:{min:-320,max:-210,title:'Score externo',textStyle:{fontSize:21},majorGridlines:{fill:C.line,width:1}},yAxis:{min:-320,max:-210,title:'Previsão no AG',textStyle:{fontSize:21},majorGridlines:{fill:C.line,width:1}}});txt(s,`MAE ${f(l.mae)}\nRMSE ${f(l.rmse)}; viés ${f(l.bias)}`,78+i*500,670,455,95,26);});
 foot(s,'A linha indica y = x. Nenhum ponto foi gerado a partir de métricas agregadas.');
}
{
 const s=add(15,'Coincidência entre líderes: duas das três bases','table',['Na UESB e LHS, o líder de CV e o líder da média externa são o mesmo modelo; não duplicar a configuração.','Na Random, a diferença de médias é 1,299 a favor de BR + AAL, sem evidência de significância estatística.']);
 const rows=[];for(const b of BASES){const c=D.comparison.find(r=>r.base===b);rows.push([b,c.coincided?'Ambos os critérios':'Preditivo',conf(c.predictive_config),`${f(c.predictive_mean)} ± ${f(c.predictive_sd)}`,`${c.rank_ag_predictive}/${c.rank_cohort_n}`]);if(!c.coincided)rows.push([b,'AG descritivo',conf(c.evolutionary_config),`${f(c.evolutionary_mean)} ± ${f(c.evolutionary_sd)}`,`1/${c.rank_cohort_n}`]);}
 table(s,['Base','Critério','Configuração','Média externa ± DP','Pos. AG'],rows,{y:190,h:420,widths:[160,315,360,400,221],size:28});
 txt(s,'Antes do ESM-2: 0/3 coincidências no conjunto tradicional.\nGrade ampliada: 2/3, usando o mesmo Top 10 original completo.',78,660,1430,105,33,C.blue,true);
 foot(s,'O ranking é descritivo, entre configurações com cobertura 10/10 de cada base.');
}
{
 const s=add(16,'Melhor indivíduo e melhor média são distintos','table',['Mostrar o menor score individual de cada base entre todos os pares associados. Isso não reordena a seleção preditiva ou o Top 10 original.','Random: SVR + ESM-2 produz o extremo -301,079, mas não a melhor média.']);
 table(s,['Base','Configuração','Peptídeo','Score externo'],BASES.map(b=>D.best_external.find(r=>r.base===b)).map(r=>[r.base,conf(r.config),r.peptide,f(r.observed_docking_score)]),{y:190,h:330,widths:[170,600,420,266],size:30});
 bullets(s,['As médias utilizam dez candidatos por configuração.','Selecionar somente o extremo favorece amostras e orçamentos diferentes.','Referências reaproveitadas não equivalem a novas chamadas ao oráculo.'],{y:565,h:210,size:31});
 foot(s,'Não há validação biológica, comparação entre bases ou inferência estatística a partir dos extremos.');
}
{
 const s=add(17,'RMSE de CV e qualidade média dos candidatos','chart',['Cada configuração é um ponto. Valores menores são favoráveis nos dois eixos.','Correlação exploratória entre configurações relacionadas não demonstra causalidade ou regra geral de seleção.']);
 BASES.forEach((b,i)=>{const g=D.ag.filter(r=>r.base===b&&r.complete_top10),c=D.comparison.find(r=>r.base===b);const series=['Tradicional','ESM-2'].map((fam,j)=>{const z=g.filter(r=>r.family===fam);return{name:fam,xValues:z.map(r=>r.cv_rmse),values:z.map(r=>r.observed_mean),marker:{symbol:j?'square':'circle',size:5,fill:j?C.teal:C.traditional},line:{fill:'none',width:0}};});const p=g.find(r=>r.model_id===c.predictive_model_id);series.push({name:c.coincided?'Ambos os líderes':'Líder de CV',xValues:[p.cv_rmse],values:[p.observed_mean],marker:{symbol:c.coincided?'star':'circle',size:10,fill:c.coincided?C.both:C.blue},line:{fill:'none',width:0}});if(!c.coincided){const e=g.find(r=>r.model_id===c.evolutionary_model_id);series.push({name:'Líder AG',xValues:[e.cv_rmse],values:[e.observed_mean],marker:{symbol:'diamond',size:10,fill:C.green},line:{fill:'none',width:0}});}
 chart(s,'scatter',{position:{left:62+i*500,top:175,width:480,height:565},title:b,titleTextStyle:{fontSize:30,bold:true,fill:C.blue},series,scatterOptions:{style:'marker'},hasLegend:true,legend:{position:'bottom',textStyle:{fontSize:18}},xAxis:{min:0,title:'RMSE CV',textStyle:{fontSize:20}},yAxis:{min:-280,max:-70,title:'Média externa',textStyle:{fontSize:20},majorGridlines:{fill:C.line,width:1}}});});
 foot(s,'55, 50 e 53 configurações com Top 10 completo. Eixos X variam por base; protocolo externo não certificado.');
}
{
 const s=add(18,'Cobertura por execução e por candidato','table',['O vencedor predito por busca e o melhor docking disponível dentro da busca são seleções distintas.','A segunda seleção é posterior ao oráculo. Nem cobertura completa prova orçamento externo uniforme ou independência das referências.']);
 table(s,['Base','Vencedores previstos com docking','Melhor disponível fora do treino','Observados por busca'],BASES.map(b=>{const l=D.leaders.find(r=>r.base===b),a=D.available.find(r=>r.model_id===l.model_id&&r.scope==='novos_AD');return[b,`${l.run_winners_observed}/10`,`${a.n}/10`,`${a.n_available_min}–${a.n_available_max}`];}),{y:190,h:330,widths:[170,500,500,286],size:29});
 bullets(s,['A média do Top 10 não é uma média de dez buscas.','Ausências e orçamento desigual impedem um ranking comparativo por execução.','Todos os pareamentos, seeds e universos observados ficam nos dados de apoio.'],{y:565,h:210,size:31});
 foot(s,'Configurações incompletas permanecem visíveis sem posição AG; não há preenchimento por previsão.');
}
{
 const s=add(19,'Limites das evidências disponíveis','text',['Os resultados são suficientes para uma comparação descritiva do baseline, com limites explícitos.','Não transformar uma melhora numérica em significância ou alegação de generalização externa.']);
 bullets(s,['Sem hold-out independente ou divisão por homologia; seleção e avaliação na mesma CV.','Pipelines com pré-processamento, seeds finais e domínios de aplicabilidade próprios.','Uma campanha de treinamento por configuração; MLP com avisos de convergência.','Docking UNVERIFIED, candidatos selecionados e orçamento de novas consultas não documentado.']);
 foot(s,'Nenhum dado ausente foi convertido em score desfavorável; nenhuma conclusão do artigo de referência foi usada.');
}
{
 const s=add(20,'Decisões para o baseline da tese','text',['Manter RMSE para qualidade preditiva e discutir indicadores externos complementares para busca.','Confirmar a equivalência do oráculo e a unidade de avaliação antes de declarar um vencedor evolutivo entre execuções.'],1.8);
 bullets(s,['BR + ESM-2 é a candidata preditiva das três bases na grade ampliada.','O ganho não se estende a todos os regressores: BR e KNN vencem suas referências tradicionais.','A melhor média externa coincide em UESB/LHS; Random mantém BR + AAL.','Complementar RMSE com qualidade, dispersão, cobertura e orçamento do oráculo.']);
 foot(s,'Discutir a regra de seleção sem alterar retrospectivamente os experimentos ou declarar validação conclusiva.');
}

let ns=0;
for(const b of BASES){
 const records=D.ranking.filter(r=>r.base===b).sort((a,b)=>a.rank_cv-b.rank_cv);
 for(let start=0;start<records.length;start+=10){
  const s=support.slides.add();title(s,`${b}: ranking ${start+1} a ${Math.min(start+10,records.length)}`,++ns,19);
  const rows=records.slice(start,start+10);
  table(s,['#','Modelo','Representação','RMSE ± DP','MAE','R²','CV (s)'],rows.map(r=>[r.rank_cv,r.model,desc(r.descriptors),`${f(r.rmse_mean)} ± ${f(r.rmse_std)}`,f(r.mae_mean),f(r.r2_mean),f(r.cv_seconds,2)]),{y:165,h:600,widths:[65,125,425,330,165,150,196],size:27,highlight:rows.flatMap((r,i)=>r.family==='ESM-2'?[i+1]:[])});
  foot(s,'ESM-2 destacado. CV 10×10; DP entre dobras. CV (s): ajuste + previsão, exclui extração inicial.');
  s.speakerNotes.text=`Fonte: dados/ranking_preditivo.csv, ${b}, posições ${start+1}–${Math.min(start+10,records.length)}. Protocolos e hashes em rastreabilidade.md e evidencias/fontes_sha256.json. Três grades de 55, sem réplicas independentes de treino.`;
 }
}
{
 const s=support.slides.add();title(s,'LHS: AAC inicial, preservado separadamente',++ns,19);
 table(s,['Modelo','Representação','RMSE ± DP','MAE','R²'],D.initial_aac.map(r=>[r.model,r.descriptors,`${f(r.rmse_mean)} ± ${f(r.rmse_std)}`,f(r.mae_mean),f(r.r2_mean)]),{y:190,h:440,widths:[180,290,470,260,256],size:30});
 txt(s,'Os cinco resultados reaparecem na grade tradicional LHS.\nNão se agregam como uma nova réplica de treinamento.',78,670,1430,100,33);
 foot(s,'170 artefatos de treinamento inventariados, 165 combinações na comparação ampliada.');
 s.speakerNotes.text='Fonte: results/modular/training_20261030T212538_b0600ed85b77/surrogate_cv_summary.csv. Não contar essa execução em dobro.';
}
const local='analises/comparativo_com_esm2/';
const slideSources={
 1:[local+'dados/mudanca_lideres.csv',local+'dados/correspondencia_lideres.csv'],
 2:['src/sagapep/training.py',local+'rastreabilidade.md'],
 3:['docs/architecture.md','docs/esm2.md','src/sagapep/optimization.py'],
 4:['data/base_uesb.csv','data/datasets/base_lhs.csv','data/datasets/base_random.csv',local+'dados/estatisticas_bases.csv'],
 5:[local+'dados/metadados_modelos.json','docs/esm2.md'],
 6:['src/sagapep/training.py','src/sagapep/surrogates.py',local+'dados/metadados_modelos.json'],
 7:[local+'dados/inventario_treinamentos.csv',local+'dados/inventario_ag.csv',local+'dados/inventario_docking.csv'],
 8:[local+'dados/ranking_preditivo.csv',local+'dados/mudanca_lideres.csv'],
 9:[local+'dados/comparacao_por_regressor.csv'],
 10:[local+'dados/ranking_preditivo.csv',local+'dados/folds_todos.csv'],
 11:[local+'dados/inventario_ag.csv',local+'dados/dominio_aplicabilidade.csv'],
 12:[local+'dados/historico_ag.csv',local+'dados/execucoes_ag.csv'],
 13:[local+'dados/lideres_ampliados.csv',local+'dados/top10_original_pareado.csv'],
 14:[local+'dados/lideres_peptideos.csv'],
 15:[local+'dados/correspondencia_lideres.csv',local+'dados/ranking_ag_top10_original.csv'],
 16:[local+'dados/pares_externos_completos.csv',local+'dados/inventario_docking.csv'],
 17:[local+'dados/ranking_preditivo.csv',local+'dados/ranking_ag_top10_original.csv',local+'dados/correlacoes_exploratorias.csv'],
 18:[local+'dados/execucoes_vencedores.csv',local+'dados/melhores_disponiveis_resumos.csv'],
 19:[local+'rastreabilidade.md',local+'dados/inventario_docking.csv'],
 20:[local+'relatorio_baseline_experimental_com_esm2.md',local+'dados/correspondencia_lideres.csv']
};
const questions={2:'Qual unidade deve orientar a comparação: erro preditivo, Top 10 ou melhor candidato por execução?',6:'O próximo estudo deve padronizar o pré-processamento e parear as seeds entre representações?',10:'Como tratar convergência e estabilidade antes de consolidar uma configuração?',15:'A diferença descritiva da Random justifica preservar mais de uma candidata?',18:'Qual cobertura e orçamento externo comum serão exigidos por busca?',19:'Quais evidências de receptor, preparo, sítio e referência rank 1 ainda precisam ser confirmadas?',20:'Como complementar o menor RMSE sem redefinir retrospectivamente a seleção?'};
let script='# Roteiro da apresentação ampliada com ESM-2\n\n20 slides principais e 19 slides de apoio.\n\n';
for(const n of notes){
 n.sources=slideSources[n.slide];n.discussion=questions[n.slide]||'Relacionar o resultado com o protocolo e os limites apresentados, sem inferir significância.';
 main.slides.items[n.slide-1].speakerNotes.text=`Tempo sugerido: ${n.time} min.\n\n${n.points.join('\n\n')}\n\nDiscussão: ${n.discussion}\n\nFontes locais:\n${n.sources.join('\n')}`;
 script+=`## Slide ${n.slide} — ${n.title}\n\nTempo sugerido: ${n.time} min.\n\n${n.points.join('\n\n')}\n\nDiscussão: ${n.discussion}\n\nFontes:\n${n.sources.map(x=>'- '+x).join('\n')}\n\n`;
}
script+=`Tempo total sugerido: ${notes.reduce((a,n)=>a+n.time,0).toFixed(1)} minutos. Apoio: rankings completos das 165 configurações e AAC inicial preservado.\n`;
await fs.writeFile(path.join(OUT,'apresentacao/roteiro.md'),script);
await fs.writeFile(path.join(OUT,'apresentacao/fontes.md'),'# Fontes dos slides\n\nAs fontes primárias e hashes estão em ../evidencias/fontes_sha256.json. As tabelas e gráficos são editáveis.\n\n'+notes.map(n=>`## Slide ${n.slide} — ${n.title}\n\n${n.sources.map(x=>'- '+x).join('\n')}`).join('\n\n')+'\n\nApoio: dados/ranking_preditivo.csv para os 165 modelos; última página: AAC LHS inicial, identificado como duplicado.\n');
await fs.writeFile(path.join(BUILD,'manifest.json'),JSON.stringify({main:20,support:19,tables,charts,notes},null,2));
for(const [deck,name,count,tableOwners,chartOwners] of [[main,'apresentacao_esm2',20,tables,charts],[support,'apoio_rankings',19,Array.from({length:19},(_,i)=>i+1),[]]]){
 const rev=process.env.DECK_REVISION||'r1';
 const candidate=path.join(BUILD,name+'-'+rev+'-candidate.pptx');await(await PresentationFile.exportPptx(deck)).save(candidate);
 const validated=path.join(BUILD,'validated-'+rev);await fs.mkdir(validated,{recursive:true});
 const final=path.join(validated,name+'.pptx');
 const result=await finalizePresentation({workspaceDir:OUT,candidatePath:candidate,finalPath:final,explicitTotalSlideCount:count,
  requiredNativeTableOwnerSlides:tableOwners,requiredNativeChartOwnerSlides:chartOwners,materializeLiteralChartWorkbooks:true,nativeChartTargetApplication:'powerpoint',
  pythonExecutable:path.join(RUNTIME,'python/python.exe'),integrityValidatorPath:path.join(SKILL,'container_tools/inspect_presentation_package_integrity.py'),
  layoutValidatorPath:path.join(SKILL,'container_tools/inspect_presentation_layout_geometry.py'),
  layoutArgs:['--expected-slide-size-emu','15240000,8572500','--validate-bullet-geometry','--validate-heading-fit',...tableOwners.flatMap(n=>['--require-native-table-slide',String(n)])],
  fontPolicy:{basis:'design',families:[FONT]},verifyArtifactToolImport:true,receiptPath:path.join(BUILD,name+'-'+rev+'.validation.json')});
 await fs.copyFile(final,path.join(OUT,'apresentacao',name+'.pptx'));
 console.log(JSON.stringify({name,slides:count,sha256:result.finalSha256,warnings:result.presentationLayout?.warnings}));
}
