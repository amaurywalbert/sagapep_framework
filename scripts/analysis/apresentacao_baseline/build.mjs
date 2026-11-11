import fs from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL,fileURLToPath} from 'node:url';
import {Presentation, PresentationFile} from '@oai/artifact-tool';

const ROOT=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../../..');
const OUT=path.join(ROOT,'analises/apresentacao_baseline');
const BUILD=path.join(OUT,'.build');
const QA=path.join(ROOT,'analises/.apresentacao_baseline_qa');
await fs.mkdir(QA,{recursive:true});
await fs.writeFile(path.join(QA,'.gitignore'),'*\n');
const SKILL='C:/Users/amaur/.codex/plugins/cache/openai-primary-runtime/presentations/26.1105.12137/skills/presentations';
const PYTHON='C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1105-1297-0_26.1105.1297.0_x64__3k8sg7r9htsxt/dependencies/python/python.exe';
process.env.RUNTIME_NODE_MODULES='C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1105-1297-0_26.1105.1297.0_x64__3k8sg7r9htsxt/dependencies/node/node_modules';
const {finalizePresentation,resolvePresentationFont,applyPresentationChartFont,makeNativeBulletParagraphs}=await import(pathToFileURL(path.join(SKILL,'container_tools/artifact_tool_utils.mjs')).href);
const D=JSON.parse(await fs.readFile(path.join(BUILD,'data.json'),'utf8'));
const FONT=resolvePresentationFont({fontFamily:'Arial'});
const C={blue:'#164c78',ink:'#172b3b',gray:'#536571',light:'#edf3f8',line:'#d2dde6',white:'#ffffff',mid:'#8ca9bf',soft:'#b4c7d6'};
const W=1600,H=900;
const f=(x,n=4)=>Number(x).toLocaleString('pt-BR',{minimumFractionDigits:n,maximumFractionDigits:n,useGrouping:false});
const pm=r=>`${f(r.rmse_mean)} ± ${f(r.rmse_std)}`;
const desc=x=>x.replaceAll('CKSNAP_k5','CKSNAP(5)').replaceAll('CKSAAGP_k1','CKSAAGP(1)').replaceAll('+',' + ');
const config=x=>x.replaceAll('CKSNAP_k5','CKSNAP(5)').replaceAll('CKSAAGP_k1','CKSAAGP(1)').replaceAll('_',' + ');
const main=Presentation.create({slideSize:{width:W,height:H}});
const support=Presentation.create({slideSize:{width:W,height:H}});
const notes=[];
const journal=[];

function txt(s,text,x,y,w,h,size=32,color=C.ink,bold=false,align='left'){
  const sh=s.shapes.add({geometry:'textbox',name:`text-${s.shapes.items.length+1}`,position:{left:x,top:y,width:w,height:h},fill:'none',line:{fill:'none',width:0}});
  sh.text=text;
  sh.text.style={typeface:FONT,fontSize:size,bold,color,alignment:align,verticalAlignment:'top',autoFit:'none',wrap:'square',insets:0};
  return sh;
}
function title(s,name,n,total=20){
  s.background.fill=C.white;
  txt(s,name,72,55,1456,90,46,C.blue,true);
  txt(s,`${String(n).padStart(2,'0')} / ${total}`,1430,847,98,30,22,C.gray,false,'right');
}
function caption(s,text){txt(s,text,72,786,1440,54,23,C.gray);}
function table(s,headers,rows,{x=72,y=180,w=1456,h=500,widths,size=27,highlights=[]}={}){
  const values=[headers,...rows].map(row=>row.map(v=>String(v??'')));
  const t=s.tables.add({rows:values.length,columns:headers.length,left:x,top:y,width:w,height:h,
    columnWidths:widths,values});
  t.styleOptions={headerRow:true,bandedRows:false};
  t.borders.assign({style:'solid',fill:C.line,width:0.8});
  for(let i=0;i<values.length;i++){
    t.rows[i].height=h/values.length;
    for(let j=0;j<headers.length;j++){
      const c=t.getCell(i,j);
      c.fill=i===0?C.blue:(highlights.includes(i)?C.light:C.white);
      c.text.style={typeface:FONT,fontSize:size,bold:i===0||highlights.includes(i),color:i===0?C.white:C.ink,verticalAlignment:'middle',autoFit:'none'};
    }
  }
  t.cells.block({row:0,column:0,rowCount:values.length,columnCount:headers.length}).assign({margins:{left:12,right:10,top:8,bottom:8}});
  return t;
}
function bullets(s,items,{x=80,y=190,w=1430,h=540,size=36,space=20}={}){
  const sh=txt(s,'',x,y,w,h,size);
  sh.text=makeNativeBulletParagraphs(items,{marginLeftPoints:22,hangingPoints:11,spaceAfterPoints:space});
  sh.text.style={typeface:FONT,fontSize:size,color:C.ink,autoFit:'none',wrap:'square',insets:0};
  return sh;
}
function note(s,n,name,time,message,technical,interpretation,discussion,sources){
  const item={n,title:name,time,message,technical,interpretation,discussion,sources};
  notes.push(item);
  s.speakerNotes.text=`Tempo sugerido: ${time} min\n\nMensagem principal: ${message}\n\nAspectos técnicos: ${technical}\n\nInterpretação: ${interpretation}\n\nDiscussão: ${discussion}\n\nFontes locais:\n${sources.join('\n')}`;
}
function add(n,name){const s=main.slides.add();title(s,name,n);journal.push({slide:n,title:name});return s;}
function box(s,text,x,y,w=310,h=120){
  const sh=s.shapes.add({geometry:'rect',position:{left:x,top:y,width:w,height:h},fill:C.light,line:{fill:C.blue,width:1.5}});
  sh.text=text;
  sh.text.style={typeface:FONT,fontSize:28,color:C.ink,alignment:'center',verticalAlignment:'middle',insets:12,autoFit:'none'};
  return sh;
}
function connect(s,a,b,fromSide='right',toSide='left'){
  s.shapes.connect(a,b,{kind:'straight',fromSide,toSide,line:{style:'solid',fill:C.blue,width:2.2},tail:{type:'triangle',width:'sm',length:'sm'}});
}
function nativeChart(s,type,opts){
  const c=s.charts.add(type,{chartFill:C.white,plotAreaFill:C.white,titlePlacement:opts.title?'aboveChart':'none',...opts});
  applyPresentationChartFont(c,{fontFamily:FONT});
  return c;
}
const report='analises/relatorio_baseline_experimental.md';
const cvsrc=Object.values(D.metric_sources);
const gasrc=D.gaInventory.map(x=>`${x.pasta}/ga_runs.csv`);
const extsrc=D.external.map(x=>`${x.pasta}/external_validation_peptides.csv`);

// 1
{
 const s=main.slides.add();s.background.fill=C.white;
 txt(s,'Framework para Otimização\nda Descoberta de\nPeptídeos Bioativos',78,155,1420,270,68,C.blue,true);
 txt(s,'Implementação, Configuração Experimental\ne Resultados Preliminares',80,465,1380,105,36,C.ink);
 txt(s,'Projeto de doutorado em Ciência da Computação\nReunião interna do grupo de pesquisa',80,660,1350,83,27,C.gray);
 txt(s,'09 de novembro de 2026',80,790,1000,38,24,C.gray);
 note(s,1,'Capa',0.5,'Apresentar a implementação estática e as evidências disponíveis para discussão do baseline.',
  'O projeto de tese propõe meta-aprendizado e aprendizagem ativa. A implementação e os experimentos apresentados pertencem à etapa estática.',
  'A identificação acadêmica disponível é doutorado em Ciência da Computação. Não se atribui instituição, orientador ou autoria pessoal sem fonte inequívoca.',
  'A decisão final sobre o baseline cabe ao grupo.',[report,'docs/thesis_baseline.md']);
}
// 2
{
 const s=add(2,'Objetivo da reunião');
 bullets(s,['Apresentar os componentes implementados e seu funcionamento.','Explicar as bases, configurações e execuções históricas.','Comparar modelos e descritores dentro de cada base.','Identificar candidatas a baseline e seus limites.','Definir com o grupo o que falta para a validação.'],{y:185,h:570,size:34,space:22});
 caption(s,'Escopo: resultados existentes do projeto. A validação científica permanece em discussão.');
 note(s,2,'Objetivo da reunião',1,'Organizar a discussão sobre a adoção do baseline.',
  'A tese se intitula “Framework Adaptativo com Meta-Aprendizado e Aprendizagem Ativa para Otimização de Descoberta de Peptídeos Bioativos”. O escopo desta apresentação é a implementação estática.',
  'Separar funcionamento do software, erro de validação cruzada e qualidade observada no docking.',
  'Alinhar o domínio de interesse da tese antes de escolher uma configuração.',[report,'docs/baseline_v082.md']);
}
// 3
{
 const s=add(3,'Arquitetura implementada');
 const a=box(s,'CSV\nSequência + score',72,195);
 const b=box(s,'Preparação\nDescritores + cache',455,195);
 const c=box(s,'Treinamento\nCV + ajuste final',838,195);
 const d=box(s,'Catálogo persistente\nModelo + AD',1221,195,307);
 connect(s,a,b);connect(s,b,c);connect(s,c,d);
 const e=box(s,'AG\nSurrogate congelado',1221,475,307);
 const f1=box(s,'Candidatos\nRankings e Top 10',838,475);
 const g=box(s,'Oráculo externo\nHPEPDOCK / ITScore',455,475);
 const h=box(s,'Validação externa\nSQLite + métricas',72,475);
 connect(s,d,e,'bottom','top');connect(s,e,f1,'left','right');connect(s,f1,g,'left','right');connect(s,g,h,'left','right');
 txt(s,'A importação de docking associa avaliações. Modelo e domínio de aplicabilidade permanecem fixos.',78,672,1430,85,30);
 caption(s,'AD = domínio de aplicabilidade. Sem atualização online, aprendizagem ativa ou meta-aprendizado no ciclo avaliado.');
 note(s,3,'Arquitetura implementada',1.5,'O framework usa quatro módulos científicos e persistência transversal.',
  'workflow.py compõe preparo, treino e AG. O docking ocorre fora do pipeline. external_validation.py associa retornos ao experimento congelado, sem executar fit ou atualizar o AD.',
  'O diagrama não contém realimentação de docking para treinamento porque essa etapa adaptativa não está implementada no ciclo avaliado.',
  'Distinguir a proposta adaptativa da tese da referência estática atual.',['docs/architecture.md','src/sagapep/workflow.py','src/sagapep/training.py','src/sagapep/optimization.py','src/sagapep/external_validation.py']);
}
// 4
{
 const s=add(4,'Fluxo operacional');
 const steps=[['Preparação','Auditoria do CSV, identidade dos dados e extração de atributos.'],['Avaliação preditiva','CV 10×10, previsões fora da dobra e consolidação de métricas.'],['Persistência','Ajuste final separado, armazenamento do modelo e do AD.'],['Otimização evolutiva','Dez buscas por modelo, inferência congelada e ranking de candidatos.'],['Avaliação externa','Associação do score de rank 1 e análise exploratória do docking.']];
 steps.forEach(([a,b],i)=>{const y=170+i*115;txt(s,String(i+1).padStart(2,'0'),78,y,100,75,48,C.blue,true);txt(s,a,202,y,1280,47,34,C.ink,true);txt(s,b,202,y+50,1280,49,28,C.gray);});
 caption(s,'Métricas da CV pertencem à avaliação preditiva. O ajuste final gera o modelo usado pelo AG.');
 note(s,4,'Fluxo operacional',1,'A avaliação preditiva antecede o ajuste final e a busca.',
  'O estimador ajustado com todos os dados não gera as métricas de CV. As previsões da CV são fora da dobra. O AG consulta o estimador persistido e o AD já ajustado.',
  'Essa separação evita apresentar erro de treino como desempenho fora da amostra.',
  'Confirmar se a próxima etapa da tese exigirá um teste independente antes da busca.', ['src/sagapep/training.py','src/sagapep/workflow.py',report]);
}
// 5
{
 const s=add(5,'Implementação computacional');
 table(s,['Componente','Implementação verificada'],[
  ['Ambiente dos treinos','Python 3.11.9, NumPy 2.4.1, pandas 3.0.0, scikit-learn 1.8.0'],
  ['Preparação e atributos','data.py, descriptors.py e descriptor_policy.py'],
  ['Treinamento e seleção','surrogates.py, training.py e registry.py'],
  ['Busca e domínio','ga.py, optimization.py e domain.py'],
  ['Persistência e avaliação','Bundles joblib, CSV/JSON, hashes SHA-256 e SQLite']
 ],{h:455,widths:[355,1101],size:29});
 txt(s,'Implementado e avaliado: surrogates estáticos, AG e docking externo.\nPlanejado para a tese: aprendizagem ativa e meta-aprendizado.',78,680,1440,95,31);
 caption(s,'Código atual do software: 0.8.2. Os artefatos históricos registram versões 0.5.0, 0.8.0, 0.8.1 e 0.8.2.');
 note(s,5,'Implementação computacional',1,'O sistema separa módulos científicos de interfaces e persistência.',
  'CLI e menu reutilizam os mesmos serviços. Dataset Builder gerencia Random/LHS e o estado READY. O catálogo registra parâmetros, assinatura do extrator, fingerprints e versões. Não há embeddings avaliados.',
  'Uma funcionalidade existir, como teste reservado opcional, não significa que ela tenha sido usada nas campanhas.',
  'Preservar o ambiente original ao reutilizar bundles de scikit-learn 1.8.0.', ['docs/architecture.md','src/sagapep/registry.py','src/sagapep/dataset_finalize.py',...cvsrc.map(x=>x.replace('surrogate_cv_summary.csv','training_configuration.json'))]);
}
// 6
{
 const s=add(6,'Bases de dados experimentais');
 table(s,['Base','Peptídeos','Comprimento','Alvo médio ± DP'],D.bases.map(r=>[r.base,r.n,r.comprimento,`${f(r.alvo_media,2)} ± ${f(r.alvo_dp,2)}`]),{x:72,y:180,w:1456,h:225,widths:[200,230,300,726],size:28});
 nativeChart(s,'bar',{position:{left:72,top:435,width:950,height:305},categories:D.histogram.categories,
  series:D.histogram.series.map((r,i)=>({...r,fill:[C.blue,C.mid,C.soft][i]})),
  hasLegend:true,legend:{position:'bottom',textStyle:{fontSize:22}},
  barOptions:{direction:'column',grouping:'clustered',gapWidth:55},
  xAxis:{textStyle:{fontSize:19,fill:C.gray},title:'Faixa de score'},
  yAxis:{min:0,title:'Peptídeos',textStyle:{fontSize:20,fill:C.gray},majorGridlines:{fill:C.line,width:1}}});
 txt(s,'Alvo: best_docking_score\nValores menores são favoráveis.',1065,455,460,105,30,C.ink,true);
 txt(s,'O CSV contém sequência e score.\nAuditoria e metadados registram a preparação.',1065,605,460,115,28,C.gray);
 caption(s,'UESB é a identificação da base no projeto. LHS e Random são bases geradas pelo Dataset Builder, seed 42.');
 note(s,6,'Bases de dados experimentais',1.5,'As bases diferem em distribuição do alvo e comprimento.',
  'UESB tem 295 sequências de 7 a 46 resíduos. LHS e Random têm 296 de 1 a 10. O CSV possui apenas peptide_fasta_sequence e best_docking_score. O histograma usa contagens em faixas de 40 pontos, sem agregar as bases. Todos os registros atuais são únicos e finitos.',
  'A diferença de distribuição impede interpretar RMSE ou R² de bases distintas como um ranking global. A origem documental inequívoca da UESB é o CSV local, sem atribuir uma instituição ao pesquisador.',
  'A busca usa 2 a 10 resíduos. Confirmar a adequação da UESB para esse domínio.', ['data/base_uesb.csv','data/datasets/base_lhs.csv','data/datasets/base_random.csv','data/manifests/base_lhs.json','data/manifests/base_random.json',report]);
}
// 7
{
 const s=add(7,'Modelos e representações avaliados');
 table(s,['Surrogate','Configuração principal'],[
  ['BR','Bayesian Ridge, normalização legada por atributo'],['RF','200 árvores, bootstrap, sem limite de profundidade'],
  ['SVR','Kernel polinomial, grau 3, C = 1'],['MLP','Camadas 100–300–500, tanh, Adam, 300 iterações'],['KNN','10 vizinhos, pesos uniformes']
 ],{x:72,y:180,w:745,h:410,widths:[170,575],size:27});
 txt(s,'10 representações',875,180,650,50,34,C.blue,true);
 txt(s,'AAC (20), AAL (400),\nCKSNAP k=5 (400), CKSAAGP k=1 (25)\ne os seis pares entre esses descritores.',875,255,650,175,29);
 txt(s,'5 modelos × 10 representações\n= 50 combinações por base',875,490,650,95,34,C.ink,true);
 txt(s,'3 grades completas = 150 pares base × configuração.\nO treino LHS inicial acrescenta cinco artefatos AAC, com métricas repetidas na grade completa.',78,658,1435,115,31);
 caption(s,'Total operacional: 155 artefatos de modelo. Sem embeddings ou varreduras adicionais de k nos resultados usados.');
 note(s,7,'Modelos e representações avaliados',1.5,'A grade científica completa contém cinco modelos e dez representações.',
  'As seis representações híbridas são AAC+AAL, AAC+CKSNAP, AAC+CKSAAGP, AAL+CKSNAP, AAL+CKSAAGP e CKSNAP+CKSAAGP. Suas dimensões são 420, 420, 45, 800, 425 e 425. Arquivos com nome k_sweep não comprovam execução de outros valores de k.',
  'Cinco artefatos do treino AAC inicial reaparecem com as mesmas métricas no LHS completo. Não contar como replicação independente.',
  'O grupo deve decidir se manterá a grade completa ou fixará uma candidata para as próximas extensões.', [...cvsrc,'src/sagapep/surrogates.py','analises/tabelas_baseline/parametros_modelos.csv']);
}
// 8
{
 const s=add(8,'Configuração da avaliação preditiva');
 table(s,['Parâmetro','Protocolo efetivamente executado'],[
  ['Divisão','Todos os dados em desenvolvimento, sem teste reservado'],['Validação','10 dobras × 10 repetições aleatórias'],
  ['Sementes','Seed base 42, seed da CV por dobra = 42 + índice'],['Hiperparâmetros','Fixos por modelo, sem tuning automatizado'],
  ['Métricas e seleção','RMSE médio crescente, MAE e R² complementares'],['Dispersão','DP amostral entre 100 dobras, ddof = 1']
 ],{y:180,h:500,widths:[360,1096],size:30});
 caption(s,'CV repetida compartilha dados entre repetições. As 100 dobras não são 100 campanhas independentes.');
 note(s,8,'Configuração da avaliação preditiva',1.5,'A evidência preditiva é validação cruzada repetida, sem holdout.',
  'test_fraction=0 e test_rows vazio nas quatro configurações. Normalização do BR é ajustada dentro da dobra. Os metadados contêm os parâmetros completos e as seeds finais derivadas da configuração. A CV usa seed 42+fold.',
  'Média e DP das dobras descrevem o protocolo atual. A seleção e a estimativa de desempenho usam a mesma CV e podem carregar otimismo de seleção.',
  'Discutir um teste independente ou protocolo por família antes de concluir sobre generalização.', [...cvsrc.map(x=>x.replace('surrogate_cv_summary.csv','training_configuration.json')),'src/sagapep/surrogates.py','src/sagapep/training.py']);
}
// 9
{
 const s=add(9,'Execução e rastreabilidade');
 table(s,['Etapa','Registros históricos'],[
  ['Preparação e atributos','CSV auditado, dataset.json, cleaned_data.csv e caches'],
  ['Treinamento e avaliação','training_configuration.json e surrogate_cv_predictions.csv'],
  ['Consolidação preditiva','surrogate_cv_folds.csv e surrogate_cv_summary.csv'],
  ['Busca e avaliação externa','experiment.json, ga_runs.csv e external_validation_*.csv']
 ],{y:175,h:355,widths:[405,1051],size:28});
 txt(s,'Entrada operacional documentada',78,575,1430,47,32,C.blue,true);
 txt(s,'python -m sagapep interactive',78,635,1430,55,35,C.ink,true);
 txt(s,'Resultados em results/modular/ e results/external_validations/.\nOs metadados registram o protocolo. O comando histórico exato de cada campanha não está disponível.',78,714,1430,80,27,C.gray);
 note(s,9,'Execução e rastreabilidade',1,'Os artefatos registram as etapas e a configuração das execuções.',
  'O comando exibido consta no README e abre a interface comum. Ele não é apresentado como log histórico exato. results/modular reúne quatro treinos e três campanhas de AG. results/external_validations reúne três associações externas.',
  'É possível recalcular as métricas a partir das previsões salvas, sem treinar. Reexecutar o experimento completo exigiria as mesmas bases, configurações e bibliotecas, além da autorização apropriada.',
  'Preservar IDs, fingerprints, seeds, hashes e arquivos de configuração ao congelar o baseline.', ['README.md',report,'src/sagapep/workflow.py','analises/tabelas_baseline/inventario_treinamentos.csv']);
}
// 10
{
 const s=add(10,'Melhores resultados preditivos por base');
 const rows=[];
 for(const base of ['UESB','LHS','Random']) D.cohorts[base].slice(0,3).forEach((r,i)=>rows.push([base,String(i+1),r.model,desc(r.descriptors),pm(r),f(r.mae_mean),f(r.r2_mean)]));
 table(s,['Base','#','Modelo','Representação','RMSE ± DP','MAE','R²'],rows,{y:170,h:545,widths:[130,55,115,465,305,155,231],size:26,highlights:[1,4,7]});
 caption(s,'Médias das 100 dobras. DP entre dobras, sem inferência de superioridade estatística. Rankings completos no arquivo de apoio.');
 note(s,10,'Melhores resultados preditivos por base',2,'O vencedor muda com a base e o domínio representado.',
  'As três linhas de cada base estão ordenadas por RMSE médio. Todos os valores foram conferidos com surrogate_cv_summary.csv. UESB: BR+AAL+CKSNAP lidera em RMSE, MAE e R². LHS e Random: RF+AAC+CKSAAGP lidera nas três métricas.',
  'Não comparar o 12,5414 da UESB com o 16,9890 da LHS como vantagem universal: as distribuições e comprimentos são diferentes.',
  'Usar o arquivo de apoio para examinar qualquer uma das 155 linhas, com a execução AAC inicial em seção própria.', [report,...cvsrc]);
}
// 11
{
 const s=add(11,'Comparação visual dos menores RMSE');
 const gaps=[];
 for(const [i,base] of ['UESB','LHS','Random'].entries()){
   const rs=D.cohorts[base].slice(0,3);
   const display=rs.slice().reverse();
   nativeChart(s,'bar',{position:{left:60+i*500,top:175,width:485,height:365},title:base,titleTextStyle:{fontSize:32,bold:true,fill:C.blue},
    categories:display.map(r=>`${r.rank}º ${r.model} ${r.descriptors.replaceAll('_k5','').replaceAll('_k1','').replaceAll('+','/')}`),
    series:[{name:'RMSE médio',values:display.map(r=>r.rmse_mean),fill:C.blue,
      points:display.map((r,j)=>({idx:j,fill:r.rank===1?C.blue:(r.rank===2?C.mid:C.soft)})),
      dataLabelOverrides:display.map((r,j)=>({idx:j,text:f(r.rmse_mean,2),position:'inEnd',showValue:true,textStyle:{fontSize:23,bold:true,fill:r.rank===1?C.white:C.ink}}))}],
    barOptions:{direction:'bar',grouping:'clustered',gapWidth:70},hasLegend:false,
    xAxis:{textStyle:{fontSize:22},majorGridlines:null},
    yAxis:{min:0,max:25,majorUnit:5,title:'RMSE',textStyle:{fontSize:22},majorGridlines:{fill:C.line,width:1}},
    dataLabels:{showValue:true,position:'inEnd',numberFormatCode:'0.00',textStyle:{fontSize:23,bold:true}}});
   gaps.push([base,`${f(rs[1].rmse_mean-rs[0].rmse_mean)} pontos`,`${f(100*(rs[1].rmse_mean-rs[0].rmse_mean)/rs[1].rmse_mean,2)}%`]);
 }
 table(s,['Líder frente ao segundo','Redução de RMSE','Redução relativa'],gaps,{x:255,y:575,w:1080,h:204,widths:[370,370,340],size:24});
 caption(s,'RMSE médio, menor é melhor. CKSNAP k=5 e CKSAAGP k=1. DP entre dobras no slide 10.');
 note(s,11,'Comparação visual dos menores RMSE',1.5,'Os líderes apresentam as menores médias nos respectivos painéis.',
  'As reduções relativas usam o segundo colocado como denominador. UESB: diferença 1,0078, cerca de 7,44%. LHS: 1,8723, cerca de 9,93%. Random: 1,8739, cerca de 9,70%. Barras partem de zero e os rótulos identificam os três primeiros colocados de cada base.',
  'As diferenças são numéricas, sem teste estatístico. Não se usam barras de erro como intervalos de confiança porque não há réplicas preditivas independentes.',
  'Discutir se as diferenças de erro justificam a dimensão adicional dos híbridos.', [report,...cvsrc]);
}
// 12
{
 const s=add(12,'Estabilidade e limites da validação');
 table(s,['Base','Candidata de menor RMSE','RMSE ± DP entre dobras'],['UESB','LHS','Random'].map(base=>{const r=D.cohorts[base][0];return [base,config(r.config),pm(r)];}),{y:175,h:230,widths:[170,820,466],size:30,highlights:[1,2,3]});
 bullets(s,['Uma campanha completa por base, sem réplicas independentes de treino.','LHS e Random compartilham 28 sequências exatas.','O treino AAC inicial repete métricas da grade LHS completa.','MLP atinge o limite de 300 iterações em 1000/1000, 981/1000 e 974/1000 dobras.'],{y:455,h:300,size:29,space:15});
 caption(s,'Sem boxplot de execuções independentes: os dados disponíveis são dobras de CV correlacionadas.');
 note(s,12,'Estabilidade e limites da validação',1.5,'Os desvios disponíveis não medem estabilidade entre campanhas independentes.',
  'Os avisos do MLP correspondem às grades completas UESB, LHS e Random, nessa ordem. A execução AAC inicial registra 83/100 dobras no limite. Variabilidade baixa, inclusive de modelos quase constantes, não é prova de qualidade.',
  'A concordância do RF híbrido nas bases curtas é descritiva. As bases compartilham observações e apenas uma realização de amostragem cada.',
  'Definir réplicas, unidade experimental e estratégia de teste independente. Não fabricar distribuição para um boxplot.', [report,'analises/tabelas_baseline/inventario_treinamentos.csv','analises/tabelas_baseline/sobreposicao_bases.csv']);
}
// 13
{
 const s=add(13,'Configuração da otimização evolutiva');
 table(s,['Parâmetro','Configuração histórica'],[
  ['População e seleção','50 indivíduos, torneio de tamanho 3'],['Gerações e parada','50 gerações, sem parada antecipada'],
  ['Cruzamento','Taxa 1,0, troca de segmento entre dois pontos'],['Mutação','Taxa 0,30, substituição e permutação independentes'],
  ['Reinserção e domínio','Melhores entre pais e filhos, AD fixo no percentil 95'],['Objetivo e orçamento','Minimizar score previsto, comprimentos 2–10'],
  ['Execuções','50 modelos × 10 seeds = 500 AGs por base']
 ],{y:170,h:535,widths:[410,1046],size:29});
 caption(s,'Modelos e AD congelados durante a busca. Um protocolo de AG, sem ablação de operadores ou ajuste de hiperparâmetros.');
 note(s,13,'Configuração da otimização evolutiva',1.5,'A variação operacional é o surrogate congelado que orienta cada busca.',
  'A taxa de mutação gera ceil(0,30 × número de filhos) eventos de substituição e, separadamente, a mesma quantidade de eventos de permutação. Não descrevê-la como simples probabilidade individual. elitism=None mantém a reinserção ordenada dos melhores entre pais e filhos. Não há consulta online ao oráculo no ciclo.',
  'Dez seeds por modelo permitem examinar a variabilidade da busca condicionada a um único surrogate treinado.',
  'O protocolo de AG permanece fixo para que futuras comparações isolem mudanças autorizadas.', ['src/sagapep/ga.py','src/sagapep/optimization.py','src/sagapep/domain.py',...D.gaInventory.map(x=>`${x.pasta}/experiment.json`)]);
}
// 14
{
 const s=add(14,'Convergência do fitness previsto');
 const limits={UESB:[-265,-170],LHS:[-325,-180],Random:[-335,-180]};
 for(const [i,base] of ['UESB','LHS','Random'].entries()){
   const bestCV=D.cohorts[base][0];
   const bestGA=D.ga.filter(r=>r.base===base).sort((a,b)=>a.media_melhor_final-b.media_melhor_final)[0];
   const a=D.convergence[base][bestCV.config],b=D.convergence[base][bestGA.config];
   nativeChart(s,'scatter',{position:{left:62+i*500,top:175,width:480,height:445},title:base,titleTextStyle:{fontSize:30,bold:true,fill:C.blue},
    series:[{name:'Líder da CV',xValues:a.map(r=>r.generation),values:a.map(r=>r.mean),line:{fill:C.blue,width:3},marker:{symbol:'none'}},
      {name:'Menor previsão média',xValues:b.map(r=>r.generation),values:b.map(r=>r.mean),line:{fill:C.mid,width:3},marker:{symbol:'none'}}],
    scatterOptions:{style:'line'},hasLegend:true,legend:{position:'bottom',textStyle:{fontSize:20}},
    xAxis:{min:0,max:50,majorUnit:10,title:'Geração',textStyle:{fontSize:21},majorGridlines:{fill:C.line,width:.8}},
    yAxis:{min:limits[base][0],max:limits[base][1],majorUnit:20,textStyle:{fontSize:21},majorGridlines:{fill:C.line,width:1}}});
   txt(s,`CV: ${config(bestCV.config)}\nAG: ${config(bestGA.config)}`,76+i*500,650,470,95,23,C.gray);
 }
 caption(s,'Média de 10 AGs por modelo, com minimização. Escalas preditas por modelos diferentes. DP disponível na tabela seguinte.');
 note(s,14,'Convergência do fitness previsto',1.5,'As buscas reduzem o fitness previsto ao longo das gerações.',
  'As curvas usam a média do melhor fitness de dez AGs em cada uma das 51 gerações, de 0 a 50. O líder da CV é comparado ao modelo de menor média final prevista da mesma base. As curvas achatam no final do orçamento, sem evidência de ótimo global.',
  'Em LHS e Random, BR pode prever valores muito menores do que RF. Essa diferença entre aproximações do oráculo não demonstra candidatos melhores. A referência é o score previsto com a política de AD.',
  'Avaliar as previsões frente ao docking documentado antes de atribuir sucesso de otimização.', [report,...D.gaInventory.map(x=>`${x.pasta}/ga_history.csv`)]);
}
// 15
{
 const s=add(15,'Resultados da busca e do oráculo');
 const gaBest=['UESB','LHS','Random'].map(base=>D.ga.filter(r=>r.base===base).sort((a,b)=>a.media_melhor_final-b.media_melhor_final)[0]);
 table(s,['Base','Menor média final prevista','Melhor previsto','Média melhor final ± DP'],gaBest.map(r=>[r.base,config(r.config),f(r.melhor_previsto),`${f(r.media_melhor_final)} ± ${f(r.dp_melhor_final)}`]),{y:170,h:220,widths:[150,570,295,441],size:26});
 txt(s,'Melhores scores observados no docking da própria campanha',78,425,1430,45,32,C.blue,true);
 table(s,['Base','Configuração geradora','Peptídeo','Score rank 1'],D.external.map(r=>[r.base,config(r.configuracoes),r.melhor_peptideo,f(r.melhor_score,3)]),{y:490,h:210,widths:[150,690,340,276],size:27});
 txt(s,`Tempo total de 500 AGs/base: ${D.gaInventory.map(r=>`${r.base} ${f(r.segundos,2)} s`).join(', ')}.`,78,726,1435,43,25,C.gray);
 caption(s,'Docking exploratório, protocolos UNVERIFIED e zero pares formalmente comparáveis. Chamadas inéditas ao oráculo por AG: não registradas.');
 note(s,15,'Resultados da busca e do oráculo',2,'O gerador do melhor candidato dockado difere do surrogate de menor erro preditivo.',
  `UESB: BR_CKSNAP_k5 tem menor média final prevista ${f(gaBest[0].media_melhor_final)}. LHS e Random: BR_AAL_CKSAAGP_k1, respectivamente ${f(gaBest[1].media_melhor_final)} e ${f(gaBest[2].media_melhor_final)}. A menor previsão pontual da UESB é BR_AAC_CKSNAP_k5, -258,4625. As médias da população final dos líderes são ${gaBest.map(r=>`${r.base} ${f(r.media_populacao_final)}`).join(', ')}. Tempos totais das campanhas: ${D.gaInventory.map(r=>`${r.base} ${f(r.segundos,2)} s`).join(', ')}. Não há tempo por configuração nem tempo de docking.`,
  'Os scores observados são mínimos na amostra selecionada, com cobertura desigual. Não comparar como superioridade causal de estratégias. Os melhores candidatos estão no Top 10, dentro do AD e fora da base de treino respectiva.',
  'Confirmar receptor, preparo, sítio e referência do docking. Não confundir o número de poses, referências reutilizadas e consultas novas ao oráculo.', [report,...gasrc,...extsrc]);
}
// 16
{
 const s=add(16,'Síntese das melhores configurações');
 table(s,['Base','Líder preditivo','RMSE','MAE','R²'],['UESB','LHS','Random'].map(base=>{const r=D.cohorts[base][0];return [base,config(r.config),f(r.rmse_mean),f(r.mae_mean),f(r.r2_mean)];}),{y:170,h:245,widths:[150,680,210,208,208],size:29,highlights:[1,2,3]});
 const fast=['UESB','LHS','Random'].map(base=>[base,...D.cohorts[base].slice().sort((a,b)=>a.cv_seconds-b.cv_seconds).slice(0,1).map(r=>`${config(r.config)}: ${f(r.cv_seconds)} s`)]);
 txt(s,'Menor tempo acumulado de CV, ajuste + previsão',78,465,1420,47,33,C.blue,true);
 table(s,['Base','Configuração e tempo'],fast,{y:535,h:195,widths:[200,1256],size:29});
 caption(s,'Estabilidade preditiva entre campanhas e eficiência em chamadas ao oráculo ainda não têm vencedor sustentado pelos dados.');
 note(s,16,'Síntese das melhores configurações',1,'Cada líder preditivo também minimiza MAE e maximiza R² na respectiva base.',
  'A coluna de tempo soma os segundos das 100 dobras, que incluem ajuste e previsão. Não é tempo isolado de inferência. Os modelos mais rápidos não são os mais precisos. O melhor docking observado foi apresentado separadamente no slide anterior, em caráter exploratório.',
  'O baseline deve atender ao domínio da tese. Não escolher apenas a menor métrica entre bases distintas nem apenas o menor tempo.',
  'Confirmar o compromisso entre custo preditivo, representação e qualidade de candidatos.', [report,'analises/tabelas_baseline/ranking_preditivo_completo.csv',...cvsrc]);
}
// 17
{
 const s=add(17,'Principais observações');
 bullets(s,['BR + AAL + CKSNAP(k=5) lidera a predição na base UESB.','RF + AAC + CKSAAGP(k=1) lidera nas duas bases curtas.','O vencedor preditivo difere do gerador do melhor candidato dockado.','As curvas confirmam melhoria do fitness previsto no orçamento usado.','CV repetida e docking exploratório ainda limitam a conclusão científica.'],{y:185,size:34,space:20,h:570});
 caption(s,'As observações descrevem as campanhas existentes. Nenhuma diferença de médias comprova superioridade estatística.');
 note(s,17,'Principais observações',1,'Os experimentos sustentam candidatas distintas conforme a base.',
  'O RF híbrido usa 45 atributos, enquanto o líder UESB usa 800. A diferença de dimensão é factual e não prova ganho em tempo de inferência, que não foi medido isoladamente. Nenhuma ablação isola o efeito da amostragem ou de mecanismos adaptativos.',
  'Há evidência suficiente para uma referência computacional estática rastreável. A validade científica depende de confirmar generalização e protocolo do oráculo.',
  'Concentrar a decisão do grupo na configuração e no protocolo que serão congelados.', [report,...cvsrc,...extsrc]);
}
// 18
{
 const s=add(18,'Avaliação preliminar do baseline');
 txt(s,'Apto com ressalvas',78,177,1435,82,56,C.blue,true);
 table(s,['Domínio de referência','Candidata técnica'],[
  ['Peptídeos curtos','RF + AAC + CKSAAGP(k=1), 45 atributos'],
  ['Base UESB','BR + AAL + CKSNAP(k=5), 800 atributos']
 ],{y:305,h:175,widths:[445,1011],size:32});
 bullets(s,['Evidência favorável: resultados rastreáveis e liderança consistente do RF nas bases curtas.','Pendências: teste independente, réplicas e comparabilidade do docking.','A recomendação técnica deve ser discutida e aprovada pelo grupo.'],{y:540,h:225,size:31,space:17});
 caption(s,'Classificação refere-se ao uso como referência computacional estática. A validação científica conclusiva permanece pendente.');
 note(s,18,'Avaliação preliminar do baseline',1.5,'A recomendação técnica é condicional ao domínio da tese.',
  'RF+AAC+CKSAAGP(k=1) é a candidata principal para o domínio curto. Caso a referência seja a UESB, o candidato é BR+AAL+CKSNAP(k=5). O status Apto com ressalvas decorre da existência de artefatos auditáveis e das limitações experimentais concretas, sem limiares arbitrários.',
  'Não declarar baseline cientificamente validado, nem tratar a release 0.8.2 como evidência de generalização.',
  'Fixar explicitamente base, protocolo, modelo, contrato de monômeros e AD, além das métricas.', [report,'docs/baseline_v082.md']);
}
// 19
{
 const s=add(19,'Questões para decisão do grupo');
 bullets(s,['Qual base e qual domínio de comprimentos representarão a tese?','Como definir réplicas e um teste independente, inclusive por família?','Qual configuração será congelada como referência estática?','Que documentação comprovará a comparabilidade do docking?','Quais versões, dados, seeds e artefatos integrarão o baseline preservado?'],{y:185,size:34,space:23,h:570});
 caption(s,'Encaminhamentos propostos para deliberação. Nenhum novo experimento faz parte desta apresentação.');
 note(s,19,'Questões para decisão do grupo',2,'Converter as limitações conhecidas em decisões experimentais explícitas.',
  'Discutir a necessidade de replicar amostragem e treinamento, organizar teste por famílias, usar um conjunto comum de candidatos e orçamento de oráculo e documentar receptor, preparo, sítio e score rank 1.',
  'Uma comparação justa de extensões adaptativas requer referência congelada e mudanças isoladas. As etapas ainda não executadas devem entrar como protocolo futuro autorizado.',
  'Registrar responsáveis, artefatos preservados e critérios de conclusão da validação após a reunião.', [report,'AGENTS.md','CONTRIBUTING.md']);
}
// 20
{
 const s=add(20,'Encaminhamento para validação');
 txt(s,'RF + AAC + CKSAAGP(k=1)',78,200,1435,80,53,C.blue,true);
 txt(s,'Candidata para o domínio curto, com liderança em LHS e Random.',78,300,1400,95,36);
 txt(s,'BR + AAL + CKSNAP(k=5)',78,460,1435,65,43,C.ink,true);
 txt(s,'Candidata quando a base de referência for UESB.',78,540,1435,75,34);
 txt(s,'Próximo passo: o grupo define o protocolo complementar\ne a configuração que será preservada como baseline.',78,675,1435,105,34,C.blue);
 caption(s,'Os resultados atuais fundamentam a discussão. A decisão final e a validação científica cabem ao grupo.');
 note(s,20,'Encaminhamento para validação',0.5,'Encerrar com as candidatas e o encaminhamento, sem declarar validação concluída.',
  'Recapitular que o menor RMSE de bases diferentes não decide sozinho o baseline. O arquivo de apoio contém os 150 pares base×configuração e os cinco artefatos AAC iniciais em seção separada.',
  'A referência estática permite organizar futuras comparações de mecanismos adaptativos, desde que o grupo confirme o domínio e o protocolo.',
  'Registrar a decisão e preservar os artefatos. Não alterar descritores, operadores ou padrões sem autorização.', [report,'AGENTS.md']);
}

// Apoio separado: 15 páginas com 10 combinações por página e uma página AAC inicial.
let sn=0;
for(const base of ['UESB','LHS','Random']){
 const rows=D.cohorts[base];
 for(let start=0;start<rows.length;start+=10){
  const s=support.slides.add();title(s,`${base}: ranking ${start+1} a ${Math.min(start+10,rows.length)}`,++sn,16);
  table(s,['#','Modelo','Representação','RMSE ± DP','MAE','R²','CV (s)'],rows.slice(start,start+10).map(r=>[r.rank,r.model,desc(r.descriptors),pm(r),f(r.mae_mean),f(r.r2_mean),f(r.cv_seconds,2)]),
    {y:165,h:600,widths:[65,125,425,330,165,150,196],size:28});
  caption(s,'RMSE/MAE/R²: médias da CV 10×10. DP entre dobras. CV (s): ajuste + previsão. Comparação restrita à mesma base.');
  s.speakerNotes.text=`Resultados completos para consulta. Base ${base}, posições ${start+1} a ${Math.min(start+10,rows.length)}. Uma campanha completa, seed 42, sem teste reservado.\nFonte primária: ${D.metric_sources[base]}\nFonte consolidada: analises/tabelas_baseline/ranking_preditivo_completo.csv`;
 }
}
{
 const s=support.slides.add();title(s,'LHS: treinamento AAC inicial',++sn,16);
 table(s,['#','Modelo','Representação','RMSE ± DP','MAE','R²','CV (s)'],D.cohorts['LHS/AAC inicial'].map(r=>[r.rank,r.model,r.descriptors,pm(r),f(r.mae_mean),f(r.r2_mean),f(r.cv_seconds,2)]),
  {y:185,h:375,widths:[65,110,435,300,170,160,216],size:29});
 txt(s,'As métricas dos cinco modelos AAC reaparecem na grade LHS completa.\nA execução usa as mesmas seeds e não é uma réplica independente.',78,635,1435,115,33);
 caption(s,'Protocolo histórico próprio, preservado separadamente. Os cinco artefatos completam o inventário de 155 modelos.');
 s.speakerNotes.text=`Fonte: ${D.metric_sources['LHS/AAC inicial']}. Não agregar esta execução à grade LHS para estimar desvio entre campanhas. A assinatura do preparo muda no contrato posterior de monômeros, mas AAC preserva métricas e CSV.`;
}

const totalTime=notes.reduce((a,n)=>a+n.time,0);
let script=`# Roteiro do apresentador\n\nApresentação principal: 20 slides, duração sugerida de ${f(totalTime,1)} minutos, incluindo discussão. O arquivo de apoio possui 16 slides para consulta e não integra o tempo da exposição.\n\n`;
for(const n of notes){
 script+=`## Slide ${n.n} — ${n.title}\n\n**Tempo:** ${f(n.time,1)} min.\n\n**Mensagem principal:** ${n.message}\n\n**Aspectos técnicos:** ${n.technical}\n\n**Interpretação:** ${n.interpretation}\n\n**Discussão:** ${n.discussion}\n\n`;
}
script+='## Apoio\n\nSlides A1–A5: UESB, 50 combinações. A6–A10: LHS, 50 combinações. A11–A15: Random, 50 combinações. A16: cinco modelos AAC da execução LHS inicial. Use apenas para responder a perguntas específicas.\n';
await fs.writeFile(path.join(OUT,'roteiro.md'),script);
await fs.writeFile(path.join(BUILD,'slide_manifest.json'),JSON.stringify({slides:20,apoio:16,minutos:totalTime,slides_main:notes},null,2));

async function exportDeck(presentation,stem,tableOwners,chartOwners){
 const stage=path.join(BUILD,stem);await fs.mkdir(stage,{recursive:true});
 const candidate=path.join(stage,'candidate.pptx');
 await (await PresentationFile.exportPptx(presentation)).save(candidate);
 console.log(`Exportado ${stem}: ${presentation.slides.items.length} slides`);
 const validated=path.join(BUILD,`validated-${process.env.DECK_REVISION||'initial'}`);
 await fs.mkdir(validated,{recursive:true});
 const final=path.join(validated,`${stem}.pptx`);
 const result=await finalizePresentation({workspaceDir:ROOT,candidatePath:candidate,finalPath:final,
  explicitTotalSlideCount:presentation.slides.items.length,requiredNativeTableOwnerSlides:tableOwners,requiredNativeChartOwnerSlides:chartOwners,
  materializeLiteralChartWorkbooks:true,nativeChartTargetApplication:'powerpoint',
  pythonExecutable:PYTHON,integrityValidatorPath:path.join(SKILL,'container_tools/inspect_presentation_package_integrity.py'),
  layoutValidatorPath:path.join(SKILL,'container_tools/inspect_presentation_layout_geometry.py'),
  layoutArgs:['--expected-slide-size-emu','15240000,8572500','--validate-bullet-geometry','--validate-heading-fit',...tableOwners.flatMap(x=>['--require-native-table-slide',String(x)])],
  fontPolicy:{basis:'design',families:[FONT]},verifyArtifactToolImport:true,
  receiptPath:path.join(QA,`${stem}-${process.env.DECK_REVISION||'initial'}.validation.json`)});
 await fs.copyFile(final,path.join(OUT,`${stem}.pptx`));
 console.log(JSON.stringify({stem,final,sha256:result.finalSha256,warnings:result.presentationLayout?.warnings}));
 for(const [i,slide] of presentation.slides.items.entries()){
  const blob=await presentation.export({slide,format:'png',scale:1});
  await fs.writeFile(path.join(stage,`slide-${String(i+1).padStart(2,'0')}.png`),new Uint8Array(await blob.arrayBuffer()));
  if((i+1)%5===0)console.log(`Renderizados ${stem}: ${i+1}`);
 }
 return final;
}
if(process.env.ONLY_SUPPORT!=='1') await exportDeck(main,'apresentacao_baseline',[5,6,7,8,9,10,11,12,13,15,16,18],[6,11,14]);
if(process.env.ONLY_MAIN!=='1') await exportDeck(support,'apoio_resultados_completos',Array.from({length:16},(_,i)=>i+1),[]);
console.log('Apresentação principal e apoio concluídos.');
