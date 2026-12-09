# Histórico de versões

Cada versão publicada corresponde a uma tag Git imutável e uma release no GitHub.

## Unreleased

## [1.1.0] — 2026-12-09

- Consolida a baseline computacional da tese: ESM-2 congelado pelo menu/CLI,
  cinco regressores selecionáveis, CV/hold-out e busca opt-in, artefatos canônicos
  com leitores históricos, cache incremental e progresso do AG.
- Inclui `data/base_uesb_296.csv` original (296 registros, 295 sequências únicas),
  metadados e exemplo reduzido. Catálogo/menu mostram duplicata idêntica com aviso;
  a auditoria supervisionada existente mantém 295 sequências sem modificar o CSV.
  Colunas de sequência/score, SHA-256 e ausência de proveniência científica documentados.
- Versão MINOR sobre 1.0.1 pela descoberta auditada compatível. Desde a última
  release publicada 0.8.2, novos nomes físicos constituem mudança incompatível
  para scripts externos: consulte manifestos/`artifact_path`, não nomes genéricos.
- Pacote, CLI e metadados compartilham 1.1.0; instalação, reprodução, compatibilidade
  e limites consolidados. Sem mudança de algoritmo, default, operador, fitness,
  domínio, representação, seed ou protocolo científico nesta consolidação.
- Validação de engenharia e checks finais: [registro](docs/validation.md).
  Comparações científicas anteriores reaproveitadas; sem campanha extensa ou docking novo.
- [Histórico intermediário preservado](docs/history/development_pre_v110.md).

## 0.8.2 — 2026-11-08

**SAGAPEP v0.8.2 — Dataset Builder and Scientific Baseline Consolidation**.
Consolidação da cadeia de PRs #9 → #10 → #11, preservando commits/autoria por
merge commits. Tag, commit exato, publicação efetiva, checks e hashes dos assets
são registrados no manifesto externo da release. As candidatas 0.7.1, 0.8.0 e
0.8.1 abaixo não foram publicações separadas.

### Added

- Dataset Builder independente: Random uniforme sem reposição e LHS tradicional
  de força 1, preset article-296, cotas de comprimento, seed, manifestos e hashes.
- Ciclo PENDING/PARTIAL/READY, importação incremental e finalização explícita de
  datasets com referências rank 1 e snapshots pelo SQLite; menu 8 e CLI dataset-*.
- SQLite v2 para monômeros, com backup obrigatório na migração de banco populado.

### Changed

- Monômeros explicitamente admitidos mantêm AAC normal e vetores zerados para
  AAL/CKSNAP/CKSAAGP e híbridos, sob contrato zero_vector versionado/assinado.
  Regra comunicada diretamente pelo autor e fornecida pelo responsável.
- Datasets READY integram preparo, treinamento e AG com proveniência própria.

### Fixed

- Diagnóstico de catálogo informa ambiente, exclusões específicas e contratos,
  substituindo a orientação genérica de retreinar quando a versão é incompatível.
- Menu 4 mostra IDs aptos e treinamentos; escolha de coorte equivalente pela CLI
  com --training-id. Seleção automática 2+2, IDs e todos preserva suas regras.

### Compatibility

- Descritores históricos para comprimento >=2, dados/modelos/identidades legadas,
  fitness, operadores e domínio de aplicabilidade preservados.
- Hashes, assinaturas e versão exata de scikit-learn continuam obrigatórios;
  bundles operacionais 1.8.0 não são carregados em 1.9.1 nem regravados.
- Validação externa mantém separação strict/exploratory e protocolos UNVERIFIED.

### Documentation

- Baseline 0.8.2, README, manuais e registro de validação consolidados; versões
  do pacote, CLI e metadados em 0.8.2. Sem mudança funcional posterior à candidata.
- Documentação interna anterior preservada. A revisão local de três campanhas
  permanece em andamento, fora dos assets; nenhum artigo é publicado pela release.
- Três logs locais da análise anterior deixam o índice de distribuição; as cópias
  locais e os commits históricos permanecem intactos. Nenhum resultado é excluído.
- Suíte de 259 testes, fixtures reduzidas, pip check e CI Linux/Windows Python
  3.11 conferidos antes de publicar. Contagens finais constam no manifesto.

### Known Limitations

- Sem ESM-2, tuning automatizado no protocolo de Duarte et al., aprendizagem
  ativa ou meta-aprendizado; essas extensões permanecem futuras.
- Comparação formal de docking exige documentação de comparabilidade; CV não
  substitui teste independente e métricas exploratórias não demonstram eficácia.
- Restauração de modelos depende das bibliotecas e dos arquivos assinados do
  treinamento. A release preserva tags/releases anteriores e mantém o repo privado.

## Histórico de desenvolvimento incorporado à 0.8.2

As subseções a seguir registram o estado de cada candidata antes da integração,
incluindo PRs então abertos e proibição de publicação automática nas auditorias.
A autorização posterior de consolidação não altera essas evidências históricas.

### 0.8.2 candidata — diagnóstico e seleção de modelos por ambiente/treinamento

- Confirma a causa da recusa local: 105 bundles com scikit-learn 1.8.0 eram
  consultados pela .venv 1.9.1. No Python global 1.8.0, os 50 modelos recentes
  de base_lhs carregam sem retreinamento; fingerprint, extrator e zero_vector
  conferem. A sessão com .venv ativa foi confirmada pelo responsável.
- Centraliza diagnóstico e seleção no ModelCatalog; informa contagens, critérios
  de exclusão, valores registrados/esperados e Python ativo. models --diagnose
  exporta relatório; --verify-models confere hashes e inferência, recusando
  desserializar bundles de runtime incompatível. Guardas originais preservadas.
- Menu 4 lista modelos aptos à base, distingue incompatíveis e permite escolher
  o treinamento quando houver mais de um compatível. ga --training-id permite
  a mesma escolha na CLI. Seleção 2+2 e seleção automática de um único treino
  mantêm as regras anteriores; IDs explícitos não exigem quatro modelos.
- Nenhuma alteração de fingerprints, caches, modelos, CSVs, scores, contratos
  científicos ou versões das bibliotecas para forçar compatibilidade. Validação
  real: AG com BR/AAC persistido, população 12, duas gerações e seed 42; 32
  avaliações finitas/elegíveis. Sem novo treinamento operacional ou docking.
- Oito regressões novas e suíte integral: 259 testes (258 aprovados, um ignorado
  localmente por privilégio Windows). Relatório em docs/model_selection.md e
  docs/validation.md. Pacote/CLI/metadados em 0.8.2 candidata, sem tag/release;
  branch dependente dos PRs #9 e #10, sem merge automático.

### 0.8.1 candidata — monômeros com pares zerados

- Corrige a preparação de monômeros explicitamente admitidos: AAC permanece
  normal e AAL (400), CKSNAP (400, k=1–5) e CKSAAGP (25, k=1–5) usam vetores
  nulos, inclusive em híbridos. A regra foi confirmada diretamente por Vinícius
  P. Duarte e fornecida pelo responsável pelo projeto; não é atribuída como
  detalhe explicitamente publicado no artigo.
- Adiciona descriptor_policy.py com contrato zero_vector versionado e assinado.
  Preparação, treinamento, ModelBundle e inferência usada pelo AG compartilham
  a transformação. Mensagens/resumo do menu 2 apresentam a política.
- Preserva descriptors.py, sua assinatura, nomes/dimensões e cálculos para
  comprimento >=2. Bases históricas sem monômeros mantêm fingerprints/caches;
  novos artefatos com monômeros têm identidade distinta e metadados de política.
  Artefatos antigos permanecem no contrato original e não são regravados.
- Sem mudanças em LHS/Random, docking/SQLite, scores, parâmetros científicos,
  seleção de modelos ou operadores/limites do AG. Regra de representação
  autorizada é a única diferença científica esperada; pares nulos não indicam
  scores de docking ausentes nem comprovam reprodução integral do artigo.
- Validação e limites em docs/singleton_policy.md e docs/validation.md.
  Pacote, CLI e metadados em 0.8.1 candidata; depende do PR #9 ainda aberto.
  Sem merge, tag ou release automática.

### 0.8.0 candidata — construção e gerenciamento de datasets

- Acrescenta Random uniforme sem reposição e LHS tradicional de força 1,
  discretização floor(20*u), preset article-296 e distribuição customizável;
  tentativas/colisões e versões registradas, sem ESM-2 ou novas dependências.
- Gera PENDING sem scores, CSV/FASTA/TXT, relatório e manifestos com hashes;
  importação incremental/idempotente, cobertura PARTIAL e finalização explícita
  READY somente com todas as referências rank 1 pelo SQLite existente.
- Reutiliza protocolos/campanhas, auditoria, réplicas e seleção explícita;
  preserva fontes e snapshot, sem docking automático ou envios fictícios.
- Acrescenta dataset-* e menu 8, catálogo de CSVs externos/READY e documentação.
  Descritores de pares conservam incompatibilidade explícita com monômeros;
  AAC os suporta. Defaults, extrator, modelos, AG e dados históricos preservados.
- SQLite v2 aceita monômeros com backup obrigatório antes da migração populada;
  v1 não é editada. Novas identidades incluem proveniência; fingerprints antigos
  permanecem iguais com o novo opt-in desativado.
- Validação: regressões de amostragem, manifestos, CLI/menu, docking e migração;
  demonstração sintética em dois lotes e comparação exata de 11 tabelas/previsões
  dos cinco algoritmos contra v0.7.0. Contagens e limites em docs/validation.md.
- Pacote, CLI e metadados sincronizados em 0.8.0 candidata; sem merge automático,
  tag ou release definitiva. Os commits documentais locais 0.7.1 são preservados.

### 0.7.1 candidata — análise científica e documentação

- Acrescenta `analises/resultados_discussao/`: inventário experimental,
  reconstrução das Tabelas I–II do SAGAPEP/CEC 2024, comparação metodológica,
  seção acadêmica completa, sete figuras, tabelas reproduzíveis, rastreabilidade
  quantitativa, lacunas experimentais e revisão crítica.
- Recalcula somente resultados preservados: CV de 50 configurações, dez
  execuções do AG por configuração e scores externos exploratórios de 483
  sequências. Distingue predição, fitness, docking, consultas, poses e réplicas;
  não declara superioridade entre protocolos não equivalentes nem resultados
  adaptativos ausentes. Corrige a interpretação dos sinais das médias publicadas
  por recálculo dos pares, sem modificar o artigo ou os resultados originais.
- Inclui os PDFs de referência fornecidos em `docs/references/`, conforme
  solicitação do usuário. Documenta as dependências dos artefatos operacionais
  locais, sem duplicar o acervo científico em `results/`.
- Validação: recálculo de métricas contra os CSVs persistidos, verificação das
  partições/associações e hashes, conferência visual das referências e figuras,
  212 testes executados na repetição fora da sandbox (211 aprovados, um ignorado
  por privilégio de links no Windows, zero falhas) e
  verificador de consistência da entrega; logs e
  resultados em `analises/resultados_discussao/evidencias/`.
- Impacto científico: nenhum novo treinamento, busca ou docking; dados, modelos,
  descritores, hiperparâmetros, AG, fitness e protocolo permanecem preservados.
  Pacote/CLI/metadados passam conjuntamente à candidata PATCH 0.7.1 após a
  validação. A troca dos literais de versão é conferida por AST normalizada;
  nenhuma tag/release anterior é movida e nenhuma publicação é antecipada.

## 0.7.0 — 2026-10-26

**SAGAPEP v0.7.0 — Complete Thesis Baseline**. PR #8 integrado na `main` em
`b925d3a50b2c10c149372f54c04756aafaf62ec3`; tag anotada e
[release estável](https://github.com/amaurywalbert/sagapep_framework/releases/tag/v0.7.0)
confirmadas no GitHub, publicação em `2026-10-26T19:04:32Z` (16:04:32 em Brasília).
Este fechamento documental posterior integra a mesma entrega; preserva a tag no
commit de integração. Identidade, CI e hashes ficam no manifesto externo da release.

- Consolida os módulos de preparação, descritores, treinamento/CV/catálogo, AG,
  domínio, docking/SQLite, planejamento/submissões, exportações FASTA/TXT,
  validação externa por HPEPDOCK/CSV/SQLite e interfaces existentes como
  **SAGAPEP v0.7.0 — Complete Thesis Baseline**. Pacote, CLI e metadados em 0.7.0.
- Atualiza a documentação da baseline completa, recuperação por tag, dependências,
  modelos persistidos e evolução futura. A v0.6.0 permanece como baseline estática
  histórica; todas as tags/releases anteriores e os contratos científicos são
  preservados. Nenhum novo componente adaptativo é implementado.
- Corrige referências documentais à candidata e esclarece no README que métricas
  exploratórias são separadas das métricas formais. Mantém pandas>=2.1,<3.1 e
  exige o ambiente de scikit-learn original dos bundles para sua reutilização.
- Auditoria final: 212 testes locais (211 aprovados, um ignorado por privilégio
  de links Windows, zero falhas); CI do head final do PR e do merge com 212
  aprovados por sistema, Linux/Windows Python 3.11, zero falhas/ignorados.
  Instalação, versão/ajuda/menu, 85 links e diff conferidos. Os 3.258 arquivos
  preexistentes auditados mantêm SHA-256; 14 módulos científicos e a AST das
  métricas formais permanecem idênticos à v0.6.0. Detalhes em `docs/validation.md`.

- Acrescenta `figures/top10_exploratory_models_rmse.png` e o CSV auditável
  `external_validation_top10_models_rmse.csv`: até dez modelos com menor RMSE
  exploratório finito e n>0 do conjunto A, com desempate por config e model_id.
  Esse ranking não é o Top 10 de peptídeos do conjunto B e não altera métricas.
- Padroniza algoritmo/atributos nos gráficos e tabelas de validação, inclusive
  strict, com identificador distintivo para configurações repetidas. Preserva
  model_id/config, registra hiperparâmetros persistidos e associações por fonte.
  Desenvolvimento e auditorias anteriores ocorreram na candidata 0.7.0 do PR #8.
- Auditoria histórica da apresentação em 23/10/2026: 212 testes (211 aprovados e um ignorado localmente
  por privilégio de links Windows), ranking real de dez modelos entre 50,
  igualdade exata das colunas anteriores em seis CSVs e 582 arquivos protegidos
  com hashes idênticos. Nenhum cálculo científico, treinamento ou docking novo.

- Acrescenta `validate-external --analysis-mode strict|exploratory`. A CLI conserva
  `strict` como padrão; os três caminhos do menu 6 oferecem exploração por padrão.
- Separa cálculos numéricos da comprovação de comparabilidade. Protocolos
  UNVERIFIED permitem métricas `exploratory_*`, sem alterar evidências, protocolo,
  referências, previsões congeladas, banco ou as métricas oficiais da baseline.
- Avalia separadamente todos os pares modelo/sequência e o Top 10 final salvo;
  registra cobertura, domínio, elegibilidade, MSE, distribuições, erros por
  candidato, ranking e concordância Top-K com empates determinísticos. Precision@K
  continua exigindo limiar explícito; indefinições têm motivos por métrica.
- Gera diagnósticos por modelo (inclusive previsão constante), gráficos agregados,
  auditoria de figuras omitidas e relatório com resultados exploratórios antes
  da situação formal. Snapshots registram modo, K, limiar e poses esperadas.
- Evita cópias profundas repetidas do snapshot de auditoria pelo pandas, sem
  perder proveniência. Validação local: 199 testes (198 aprovados, um ignorado
  por privilégio Windows), igualdade estrita com a v0.6.0 e integração real de
  50 modelos, 570 pares e 407 gráficos; dados operacionais não versionados.
- Limita pandas a `>=2.1,<3.1`: o CI identificou regressões em duas rotinas
  históricas de leitura de sequências com pandas 3.1.0. Mantém os testes e o
  código de preparação/treinamento preservados, usando a faixa compatível.
- Publicação MINOR 0.7.0, sincronizada em pacote/CLI/metadados.
  A tag v0.6.0 e o método científico estático permanecem preservados. Não há
  retreinamento, nova inferência, docking, calibração ou estratégias adaptativas.

## 0.6.0 — 2026-10-21

**SAGAPEP v0.6.0 — Thesis Static Baseline**. Consolidação pelo PR #7 dos oito
commits de desenvolvimento posteriores à v0.5.0, mais versionamento e
documentação de estabilização. Pacote, CLI e metadados passam a 0.6.0.
Durante a revisão, esta entrada é candidata; o commit e a data efetiva de
publicação são confirmados pela tag anotada e pelas notas da release.

- Estabelece a baseline estática oficial da tese em `docs/thesis_baseline.md`:
  contratos implementados, reprodução, dados/fixtures, evidências e limitações.
- Integra os componentes de docking e interface descritos abaixo, preservando
  dados, descritores, modelos, hiperparâmetros, CV, seeds, fitness, operadores do
  AG, domínio, seleção e fórmulas das métricas da v0.5.0. Não implementa componentes
  de meta-aprendizado, aprendizagem ativa ou atualização adaptativa.
- Preserva as tags/releases anteriores; v0.5.0 continua identificando
  `621fdf86ac2e0f56ff666e9dd9b8221c5be02430`. A identidade da v0.6.0 é publicada
  nas notas e no manifesto externo, sem modificar a tag após a publicação.
- Auditoria da candidata: 179 testes (178 aprovados, um ignorado localmente por
  permissão de links, zero falhas), comparação exata de 11 tabelas/previsões com
  v0.5.0 e smoke tests quick, alternativo e docking/SQLite. Auditoria de 316
  arquivos preexistentes e pacote real de 10 sequências/1.000 poses. Não repete
  a grade científica integral ou novo docking; detalhes em `docs/validation.md`.

- Corrige a exportação por modelo para gerar TXT somente quando houver peptídeos
  realmente pendentes. Omite arquivos vazios e a pasta quando não houver TXT;
  manifesto, relatório e terminal refletem apenas as exportações efetivas.
  Cada execução preserva os planejamentos anteriores. FASTA, CSVs, classificação
  e SQLite permanecem preservados.
  Validação: 179 testes (178 aprovados e um ignorado por permissão de links no
  Windows), incluindo ausência de TXT/pasta sem pendências, um único modelo e
  preservação de execuções anteriores. CSVs e FASTA idênticos ao commit anterior.
  Log local: `results/pending-models-only-full-tests.log`.

- Acrescenta TXT de peptídeos pendentes por modelo em `docking_pending_by_model/`
  no planejamento existente (menu 7 → 3 e `docking-plan`), sem nova pergunta ou
  opção. Conserva ranks do Top 10, associações compartilhadas e
  seleção global existente; mantém CSVs, FASTA deduplicado e SQLite. Acrescenta
  nomes seguros sem colisões, contagens, hashes no manifesto e tabela no relatório.
  Validação: 176 testes (175 aprovados e um ignorado por permissão de links no
  Windows); três CSVs e FASTA idênticos byte a byte à implementação anterior,
  SQLite intacto. Log local: `results/pending-by-model-full-tests.log`.

- Apresenta etapas, contagens periódicas e tempo decorrido na validação externa,
  inclusive carregamento dos modelos, associação das previsões, hashes, figuras
  e snapshot SQLite. Limita contagens dos modelos a cada 15 segundos e à conclusão;
  mantém operações, ordem, protocolo padrão e resultados científicos.

- Oferece protocolo inicial HPEPDOCK/ITScore não verificado no menu, lista os
  cadastrados com ID/alvo/pontuação/verificação/escopo e permite confirmar um
  padrão por banco. Salva somente ID/fingerprint/escopo em preferência separada;
  preserva as definições, campanha e regras científicas do SQLite. Corrige o
  diagnóstico de IDs inexistentes e mantém Enter sem protocolo em campos opcionais.

- Aceita diretórios na importação SQLite pelo menu 7 → 2 e por `docking-import
  --files`: descobre formatos compatíveis nas subpastas, mostra a lista antes de
  confirmar e evita caminhos repetidos; mantém parser, SHA-256 e transações por arquivo.

- Revisa a experiência interativa integral: menu principal persistente, sete opções
  preservadas, saída explícita, ajuda contextual, cancelamento e correção de campos.
- Centraliza validação no menu 6 e separa oito operações de gerenciamento no menu 7;
  apresenta estatísticas, experimentos, protocolos, submissões e avaliações antes
  das decisões, com confirmações negativas por padrão e parâmetros avançados opcionais.
- Acrescenta prévia de modelos sem cache persistente e de cobertura SQLite, resumo
  legível de importação/planejamento e acesso explícito a init/verificação/backup.
  Não modifica os serviços científicos, regras de reuso, esquema ou transações.
- Registra diagnóstico, matriz de cobertura e navegação em [interactive.md](docs/interactive.md).

- Acrescenta repositório SQLite de peptídeos, protocolos, jobs, avaliações, poses,
  proveniência e histórico de importações; schema versionado, transações, integridade
  e idempotência por SHA-256 e conteúdo do job, sem ORM ou novas dependências.
- Introduz planejamento somente leitura após o AG, deduplicação por sequência exata,
  controle explícito de submissões e referências auditáveis para réplicas.
- Integra consulta SQLite à validação externa existente, com cobertura parcial e
  snapshots imutáveis; conserva importação por arquivos e os cálculos científicos.
- Adiciona comandos docking-*, opção 7 do menu, backup online, exportação e manual.
- Preserva treinamento, modelos, descritores, AD, operadores, defaults, seeds e dados
  científicos. Os registros de desenvolvimento usaram 0.5.0; a publicação
  consolidada passa a 0.6.0 após auditoria e validação.
- Evidências e limitações: [validação do repositório](docs/docking_registry_validation.md).

## 0.5.0 — 2026-10-21

Consolidação da SAGAPEP Static Baseline, a partir de v0.4.0, pelo PR #6.
A versão do pacote, da CLI e dos novos metadados é 0.5.0.
As tags e releases anteriores são preservadas.

- Integra validação externa ao menu (opção 6), com modo simples por retorno
  HPEPDOCK, descoberta por sequências/IDs exatos e escolha explícita em ambiguidades.
  CLI aceita `--files` sem experimento e `--search-root`; mantém modo avançado,
  múltiplos arquivos, protocolo, resumo, confirmação e correção de erros.
- Amplia AG com catálogo (opção 4): seleção 2+2, IDs normalizados ou todos do
  treinamento compatível mais recente via `--all-trained`, com preview e confirmação.
- Relatórios externos mostram scores, previsões congeladas, domínio, fontes,
  sobreposição com Top 10, associações múltiplas e gráficos descritivos sem protocolo.
  Métricas comparativas continuam condicionadas à comprovação de comparabilidade.
- Identifica métricas pendentes por status e Top 10 ausente como indisponível;
  aplica escopo e contagem declarados no mapeamento CSV, rejeitando conflitos.
- Corrige índices inválidos, aspas de caminhos, navegação/mensagens e diagnóstico
  de JSON não-objeto; reutiliza constantes existentes em vez de duplicar definições.
- Preserva literais canônicos NA/NaN nos dados/cache. Somente fontes afetadas
  recebem revisão 2 de limpeza; a base UESB conserva sua identidade anterior.
- Explicita previsão bruta, fitness e domínio na população final com colunas
  adicionais, mantendo os valores e nomes históricos para compatibilidade.
- Corrige sobreposição de cabeçalhos nas figuras com vários modelos, sem mudar
  os dados plotados ou resultados numéricos.
- Vetoriza a conferência entre execuções, restringe agrupamentos aos pares
  associados e calcula hashes em blocos, preservando os valores científicos.
- Reorganiza README e documentos por finalidade; preserva registros anteriores
  em docs/history e diferencia testes, smoke tests e evidências científicas.
- Acrescenta comparação reproduzível com v0.4.0 e CI em Linux/Windows Python 3.11.
  Dados versionados, descritores, modelos, defaults, operadores, AD, seeds,
  rankings por sequência exata e fórmulas das métricas permanecem preservados.

Evidências e limites: [relatório de consolidação](docs/consolidation.md) e
[registro de validação](docs/validation.md). A grade experimental integral e novo
docking não foram executados nesta revisão. A auditoria anterior dos sete retornos
permanece identificada como registro histórico, sem declarar repetição nesta etapa.
Validação local: 85 testes aprovados, 11 tabelas/previsões equivalentes à v0.4.0
no ensaio reduzido, smoke quick/alternativo e CLI concluídos, links/diff conferidos.

## 0.4.0 — 2026-10-20

Suporte nativo aos pacotes de resultados do HPEPDOCK, mantendo os cálculos e
contratos científicos da Static Baseline v0.3.0.

- Reconhece `.out` de cinco colunas sem cabeçalho, com múltiplos peptídeos/poses e
  sequências explícitas; importa `.tar.gz` e nomes de download `.tar(1).gz` diretamente.
- Prioriza `hpepdock_all.out`, compara cópias redundantes e rejeita divergências;
  PDBs e FASTA ficam identificados na proveniência sem duplicar avaliações.
- Valida IDs, ligantes, sequências, ranks, contagem de poses e conflitos entre jobs;
  mantém limites de leitura e proteção contra pacotes inseguros/malformados.
- Registra `HPEPDOCK`/`ITScore`, jobs e auditoria de importação no manifesto. A
  comparabilidade com o treinamento continua exigindo protocolo documentado.
- Inclui o pacote de referência fornecido e fixtures sintéticas para regressão,
  equivalência com CSV auditado e produção das mesmas métricas/figuras.
- 51 testes aprovados, incluindo os 41 anteriores. Pacote real: 10 sequências,
  1.000 poses, ranks 1–100 e scores de referência confirmados; métricas idênticas
  às da conversão auditada, com previsões congeladas de teste.
- Não modifica treinamento, surrogates, descritores, AG, domínio, previsões ou
  fórmulas das métricas. A tag `v0.3.0` permanece preservada.

## 0.3.0 — 2026-10-20

SAGAPEP Static Baseline: consolidação da arquitetura modular e infraestrutura de
validação externa, preservando a metodologia experimental.

- Preparação e extração independentes, treinamento/persistência e catálogo de
  modelos, AG independente e pipeline integrado.
- `trained_models.csv` com 12 campos dos metadados persistidos, na ordem do
  treinamento, com checkpoints para modelos concluídos.
- Rankings com unicidade por sequência exata, preservando sequências distintas
  com descritores ou previsões iguais e mantendo o filtro de domínio.
- CLI `validate-external`, importação auditada de poses, métricas, relatórios,
  figuras e proveniência em pasta independente, sem treinamento ou docking.
- Remoção da condensação de aliases por descritores e seus campos/imports obsoletos.
- Documentação dos contratos científicos e limites de interpretação.
- 41 testes aprovados; comparação determinística preserva CV, previsões, fitness,
  trajetória do AG e populações finais. Testes externos usam dados artificiais.

O protocolo integral padrão não foi repetido nesta consolidação. Não foram
disponibilizados arquivos reais do HPEPDOCK2 para verificar outros layouts.

Código anterior de referência: `266e426d19bff676216bca4f16cbbc7272d0a309`.
