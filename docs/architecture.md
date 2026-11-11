# Arquitetura do SAGAPEP

## Perfil de treinamento opt-in — candidata 0.11.0

`training.py` mantém o caminho histórico e despacha `vinicius_random_search`
para `tuned_training.py`. Este materializa split/folds, prepara todas as matrizes
brutas, chama a busca de `tuning.py` e persiste somente o ajuste de desenvolvimento.
`repeated_cv()` é compartilhada pelos dois perfis, com extensões opcionais para
splits persistidos, seeds e parada entre folds. Pipeline/scaler são criados por
fold; o teste permanece fora da seleção. Catálogo, AG, domínio e seleção do menu
4 não recebem alterações. [Contrato e ambiguidades](hyperparameter_search.md).

## Preparação e identidade de artefatos — candidata 0.10.0

`embedding_preparation.py` adapta a extração ESM-2 existente para CSVs com ou sem
rótulos. `sequence_input` preserva IDs/posições/duplicatas; `EmbeddingPreparation`
valida NPZ/tabela/contrato/hashes. O preparo supervisionado continua em `data.py`;
`PreparedDataset.load` reconhece a preparação tipada, valida seu vínculo e fornece
os vetores persistidos ao treinamento. O scaler continua dentro da pipeline de
cada fold/divisão. `esm2.py` e sua assinatura científica permanecem intactos.

`artifact_names.py` centraliza componentes portáveis, formatação, publicação,
simulação e resolução por papel. Os produtores publicam views `_artifacts/` e
`artifact_manifest.json` ao concluir a etapa. Modelos e matrizes são imutáveis;
relatórios têm cópias identificadas com links ajustados, mantendo originais.
O cache compartilhado usa escopo `compartilhado`, sem um cache por base. Leitura
idempotente não regrava índices. Pipeline, treino e modelos correlacionam o run;
operações independentes registram inputs, fingerprints e IDs de origem.

Nomes curtos continuam sendo os caminhos contratuais de compatibilidade.
`artifact_path` também resolve os nomes identificados quando esses caminhos não
existem. Catálogo, datasets, descoberta, menus e validação usam o resolvedor;
os adaptadores históricos continuam funcionando. Não há migração automática dos
resultados existentes. O comando `artifacts` simula por padrão e só adiciona
exportações quando se informa `--apply`. [Contrato e inventário](artifacts_and_preparation.md).

## Representação opcional — candidata 0.9.0

`representations.py` acrescenta despacho mínimo para `esm2_vinicius` sem alterar
`descriptors.py`, sua assinatura ou `descriptor_policy.py`. `esm2.py` mantém
perfil fixo, dependências opcionais tardias, revisão efetiva do checkpoint,
tokenizer, encoder reutilizado e cache bruto atômico validado. A configuração
operacional fica em `TrainingConfig.esm2_options`; `PreparedDataset.features`
e `ModelBundle.transform` usam o mesmo extrator/contrato. O AG continua usando
`PersistedPredictor`, com a pipeline e AD persistidos, sem novos operadores.

Para ESM-2, `fit_surrogate` constrói `StandardScaler + regressor`, sem normalização
L2 adicional no BR. Cada fold/divisão tem um scaler próprio. Os bundles novos
guardam `representation_contract` e `representation_runtime`; os históricos
mantêm a semântica anterior. Validação do contrato não importa torch/transformers.
Inferência verifica ambiente, revisão e código; o encoder só executa em faltas
do cache. Dispositivo efetivo aparece nos metadados de treino e otimização.

`paired_representation_seeds` é opt-in para novas comparações controladas;
default falso preserva a derivação histórica de seeds. O perfil ESM-2 tem
categoria custom: não altera seleção padrão 2+2. Relatórios apresentam o contrato
e os limites da reprodução. [Contrato, comandos e decisões](esm2.md).

## Consolidação 0.8.2

Dataset Builder, política zero_vector e diagnóstico de seleção integram a
[baseline 0.8.2](baseline_v082.md). As seções de candidatas abaixo conservam a
evolução dos contratos; a v0.7.0 é a referência histórica anterior. A consolidação
documental não modifica módulos científicos, dados, modelos ou resultados.

## Diagnóstico de compatibilidade — candidata 0.8.2

ModelCatalog.diagnose compartilha os critérios de select e informa o ambiente
ativo, exclusões por modelo e treinamentos compatíveis. A verificação opcional
confere hashes, carga e inferência; runtimes com versão de scikit-learn diferente
não desserializam os bundles. Não se altera identidade ou metadado para obter
compatibilidade. ga --training-id restringe um treinamento, mantendo as regras
2+2/IDs/todos; menu e CLI usam o mesmo serviço com o contrato do dataset.
Diagnóstico real, correção de ambiente e instruções: [model_selection.md](model_selection.md).

## Extensão independente — candidata 0.8.0

O [Dataset Builder](dataset_builder.md) acrescenta amostragem Random/LHS e gestão
por manifestos, sem modificar os quatro módulos científicos. `dataset_sampling.py`
gera sequências; `dataset_builder.py` verifica arquivos e catálogo;
`dataset_finalize.py` reutiliza parser, protocolos/campanhas, referências rank 1
e snapshots do SQLite. `dataset_cli.py` e `interactive_datasets.py` são adaptadores.
O CSV READY tem somente sequência/score; proveniência e protocolo ficam fora dele
e participam do fingerprint da preparação. Sequências PENDING/PARTIAL são recusadas.

DataConfig.allow_singletons é opt-in para CSVs externos e automático para READY.
Quando desativado, o campo é omitido da identidade histórica. Na candidata 0.8.1,
descriptor_policy.py acrescenta zero_vector para monômeros admitidos em pares;
AAC continua normal. O contrato assinado entra no fingerprint/cache e nos
metadados dos modelos novos; ModelBundle.transform atende predição e inferência
do AG. Artefatos sem esse campo retêm a transformação antiga. descriptors.py
permanece intacto, preservando sua assinatura e os bundles históricos. Para
comprimento >=2 a transformação delega ao código histórico sem alterar valores.
Detalhes em [singleton_policy.md](singleton_policy.md). O AG conserva seus limites.
SQLite v2 aceita monômeros sem editar a migração v1; bancos existentes exigem
backup consistente antes da transação, preservando IDs e relações. Não se deve
usar a cópia migrada para executar código antigo: preserve o backup v1.

## Contratos da baseline publicada

Contrato arquitetural da **SAGAPEP v0.7.0 — Complete Thesis Baseline**, referência
completa da tese. A v0.6.0 permanece como baseline histórica.
Identidade de publicação, reprodução e limites em
[thesis_baseline.md](thesis_baseline.md). Os quatro módulos científicos permanecem
estáticos; o repositório de docking é um serviço transversal, sem retreinamento.

O framework organiza a baseline estática em quatro módulos independentes. O
pipeline compõe os três primeiros; o docking é realizado externamente e o quarto
módulo avalia retornos já disponíveis. CLI e menu são interfaces para esses contratos.

## Responsabilidades e dependências

| Módulo | Implementação | Entrada | Saída |
| --- | --- | --- | --- |
| 1 — Preparação e descritores | `data.py`, `descriptors.py` | CSV e `DataConfig` | Dataset auditado, manifestos e cache de atributos. |
| 2 — Treinamento e catálogo | `surrogates.py`, `training.py`, `registry.py` | `PreparedDataset`, `TrainingConfig` | CV, histórico, relatório e bundles finais. |
| 3 — Otimização genética | `ga.py`, `domain.py`, `optimization.py` | Dataset, catálogo e `GAConfig` | Avaliações, populações, rankings e relatório. |
| 4 — Validação externa | `external_import.py`, `external_discovery.py`, `external_validation.py` | Docking e experimento congelado | Scores associados, métricas, figuras e proveniência. |

`config.py` define configurações, grade e categorias. `artifacts.py` fornece IDs,
hashes, versões e JSON. `workflow.py` compõe preparação, treinamento e otimização.
`reporting.py` e `figures.py` geram saídas a partir dos registros, sem alterar os
estimadores. `cli.py` e `interactive.py` encaminham parâmetros aos mesmos módulos.

`experiment.py` preserva APIs de reprodução, auditoria e rankings, incluindo
reexports históricos de domínio. `legacy.py` mantém o caminho explícito
`--skip-cv`. `scripts/run_interactive_experiments.py` é um ponto de entrada sem
instalação prévia. Esses mecanismos têm consumidores/testes e não são código morto.

## Módulo 1 — dados auditados

`prepare_data(DataConfig, root, descriptor_sets)` retorna `PreparedDataset`.
O fingerprint inclui hash da fonte, colunas, objetivo, políticas de limpeza e
assinatura do extrator. A representação ordenada e os nomes dos atributos entram
na identidade do cache de features. A implementação única dos descritores atende
preparação, treinamento e inferência.

`PreparedDataset.load(path)` verifica o manifesto e o hash dos dados limpos sem
exigir a fonte original. `.features(descriptors)` valida cache, sequência e ordem
de colunas; inconsistências produzem erro explícito. O objetivo e o alvo são parte
da identidade: não é possível selecionar silenciosamente modelos de outro contrato.

Literais canônicos como `NA` não podem virar valores ausentes do leitor CSV.
Fontes afetadas por essa colisão utilizam `cleaning_version=2`; fontes não afetadas,
incluindo a base UESB, conservam a identidade da revisão 1. Caches antigos permanecem
intactos e podem ser carregados explicitamente. Não há migração destrutiva.

## Módulo 2 — avaliação e persistência

`train_models(dataset, config, catalog, output_root)` separa teste opcional antes
da CV. A normalização do BR é ajustada dentro de cada dobra. O estimador de teste
usa apenas desenvolvimento; o estimador final persistido é ajustado novamente
em toda a base e não fornece as métricas de avaliação.

Cada `ModelBundle` reúne estimador, representação ordenada, AD, dados de referência
e metadados. O catálogo verifica hash, correspondência dos metadados, nomes e
quantidade de atributos, extrator e versão de scikit-learn. Hashes não autenticam
arquivos externos: joblib/pickle requer artefatos confiáveis.

`trained_models.csv` projeta exatamente os 12 campos de `MODEL_TABLE_COLUMNS`,
na ordem dos saves concluídos. Checkpoints usam arquivo temporário e substituição
atômica; o pipeline copia o histórico mesmo ao propagar uma interrupção. Não é
uma transação contra queda de energia entre salvar o bundle e atualizar o CSV.

A seleção 2+2 usa RMSE médio de CV, STD e nome. O catálogo escolhe um único
treinamento compatível que atenda ao critério. `--all-trained` escolhe todo o
treinamento compatível mais recente, sem exigir 2+2. IDs permitem escolha explícita.
O pipeline limita sua seleção aos modelos recém-treinados, evitando misturar uma
execução concorrente. Métricas de teste não participam da seleção.

## Módulo 3 — inferência congelada e AG

`optimize(dataset, catalog, root, ...)` carrega os modelos existentes. Não ajusta
estimadores nem o AD. `PersistedPredictor` mantém previsão bruta, distância,
percentil, aceitação e fitness; `GeneticAlgorithm` avalia sequências em lote e
mantém cache por execução. A seed deriva da configuração e da finalidade, sem
depender da ordem de seleção do menu.

O objetivo do dataset/modelo governa busca, penalização e ranking. O AD é consultado
no espaço padronizado com o limiar persistido. Os critérios e operadores estão
descritos na [baseline estática](static_baseline.md).

`ga_evaluations.csv` conserva todas as avaliações, inclusive rejeitadas.
`ga_candidates_by_model.csv` remove repetições literais apenas após o filtro de AD.
O Top 10 usa todo o histórico; o ranking geral mantém a melhor previsão elegível
por sequência entre modelos, sem média ou consenso. Candidatos com descritores
iguais continuam distintos. Ausência de elegíveis gera tabelas vazias auditáveis.

Na população final, `predicted_score` é o nome histórico do fitness retornado pelo
AG e permanece compatível. `fitness_used`, `surrogate_predicted_score` e
`within_applicability_domain` tornam os papéis explícitos sem mudar esse valor.
Isso difere de `ga_evaluations.csv`, onde `predicted_score` é a previsão bruta.

## Módulo 4 — docking e validação externa

O importador valida sequências, poses, fontes e duplicatas, sem executar docking
ou extrair arquivos no disco. A descoberta procura experimentos completos por
sequências/IDs exatos; não usa o nome do pacote nem escolhe o mais recente em
caso de ambiguidade. A validação usa previsões registradas e verifica os bundles,
sem recalcular previsões ou ajustar modelos/AD.

Métricas comparativas exigem protocolo documentado e domínio elegível. Sem essa
evidência, scores, associações e gráficos descritivos continuam disponíveis.
As saídas ficam em uma pasta nova, fora dos artefatos originais. Formatos, métricas,
condições de indefinição e limites estão em [external_validation.md](external_validation.md).

## Serviço transversal de dados de docking

`docking_repository.py` acrescenta persistência SQLite independente dos módulos
1–3 e do catálogo de surrogates. `docking_schema.py` define migrações incrementais,
constraints e índices; `docking_services.py` planeja candidatos, exporta e faz
backup; `docking_cli.py` adapta os serviços à CLI, reutilizada pelo menu.

O serviço consome poses do parser existente com isolamento explícito por job,
armazena todas as avaliações e fornece referências por sequência/protocolo.
O módulo 4 recebe o mesmo DataFrame de arquivos ou do banco; estatísticas, métricas,
previsões registradas e figuras usam uma implementação única. Snapshots preservam
as consultas independentemente de alterações futuras do SQLite.

O Top 10 alimenta somente planejamento posterior ao AG. O banco não participa
da busca nem atualiza modelos/AD. Fingerprints e campanhas limitam reutilização;
comparabilidade com treinamento continua exigindo evidência documentada.
Esquema e operações: [docking_repository.md](docking_repository.md).

### Camada de interação

`interactive.py` preserva os adaptadores e seletores históricos. A navegação,
ajuda e formulários reutilizáveis ficam em `interactive_context.py`; os fluxos
de módulos/validação em `interactive_workflows.py` e os de gerenciamento SQLite
em `interactive_docking.py`. Consultas auxiliares são somente leitura; escritas
e processamento continuam encaminhados à CLI existente. Protocolos cadastrados
são materializados integralmente em JSON temporário somente durante a chamada
confirmada. A prévia de modelos usa o preparador existente em pasta temporária,
sem criar cache persistente em cancelamentos. Identidade e seleção continuam no
preparador e no catálogo, sem duplicar suas regras no menu.

Seletores exibem experimentos, protocolos, submissões e avaliações antes de IDs;
nenhuma ambiguidade científica é resolvida por data ou score. A prévia de cobertura
SQLite consulta `reference`; a validação definitiva continua no módulo 4. Navegação
e matriz de cobertura: [interactive.md](interactive.md).

`interactive_protocols.py` oferece HPEPDOCK/ITScore não verificado, lista os
protocolos e permite salvar explicitamente uma preferência por banco em
`<banco>.protocol-default.json`. Persiste apenas ID/fingerprint/escopo por troca
atômica de arquivo; valida a identidade antes de reaplicar o padrão. Não modifica
o esquema SQLite nem completa campos científicos. Usa `protocol_document` e os
serviços existentes; sem campanha, conserva REVIEW_REQUIRED para reuso. Campos
opcionais mantêm a ausência de protocolo com Enter. A camada compartilhada mantém
o adaptador `choose_protocol` para os consumidores anteriores.

`external_progress.py` apresenta etapas e contagens dos modelos limitadas a
intervalos de 15 segundos entre itens concluídos, além do fim de cada lote. A validação externa
mantém o callback `status`, a ordem de processamento e as operações científicas;
progresso e tempo decorrido são apenas mensagens de terminal. As leituras,
associações, hashes, figuras e snapshot passam pelas mesmas funções existentes.

`docking_inputs.py` compartilha a descoberta de arquivos/diretórios entre CLI e
menu de importação. A expansão é somente leitura, recursiva, ordenada e sem seguir
links internos; precede a abertura do banco na CLI e a confirmação no menu.
Não interpreta scores: os arquivos selecionados seguem pelo importador e pelas
transações existentes, mantendo idempotência e identificação de jobs/avaliações.

## Configuração, execução e compatibilidade

JSON fornece a configuração base; flags explícitas da CLI a sobrescrevem. Comandos
independentes podem reutilizar `--prepared` e `--catalog`; o pipeline prepara dados
e usa `OUTPUT/models`. Novas execuções recebem IDs únicos. Uma pasta explicitamente
registrada não deve ser reutilizada para outra execução.

As flags legadas continuam acessíveis por `legacy_main`; opções compartilhadas
aceitas em comandos que não as utilizam foram mantidas por compatibilidade. Por
exemplo, `models` apenas lista o catálogo e não prepara dados; o sentido declarado
em `ga.objective` é substituído pelo contrato do dataset/modelo. Os exemplos de
uso apresentam somente parâmetros efetivos em cada fluxo.

Não foram criadas interfaces especulativas para pesquisa adaptativa. Extensões
futuras podem consumir `PreparedDataset`, `ModelBundle` e os artefatos auditados,
preservando a baseline e adicionando versões/protocolos explicitamente distintos.

## Análise externa consolidada — 0.7.0

`external_analysis.py` calcula campos exploratórios adicionais sobre as previsões
e referências já associadas por `external_validation.py`. Não carrega, ajusta ou
invoca estimadores, não escolhe réplicas e não altera protocolos. As colunas formais
continuam sob o contrato estrito anterior. CLI mantém strict como padrão; o menu
oferece exploratory. Conjuntos completo/Top 10, gráficos e motivos auditáveis são
descritos no [contrato de validação](external_validation.md).
