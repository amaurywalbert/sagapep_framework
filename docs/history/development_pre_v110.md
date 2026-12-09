# Histórico de desenvolvimento incorporado à 1.1.0

Registros anteriores à integração; restrições de publicação descrevem aquele período.

### Fixed — candidata 1.0.1 (não publicada)

- Corrige custo quadrático das buscas em caminhos históricos do manifesto e
  indexa funções/caminhos em memória; evita reler/gravar um índice grande por
  vetor. Publicação schema 2 passa a respeitar `files`, com commit atômico do
  lote e sem varrer/recalcular hashes de todo o cache em cada avaliação do AG.
- Preserva o layout e os vetores históricos; recupera vetores completos após
  interrupção anterior ao commit do índice. Checkpoints comuns mantêm a escrita
  imediata; cache reutilizado sem mudanças não regrava o manifesto.
- Conecta o callback existente de gerações e acrescenta monitor do terminal a
  cada 15 segundos, com modelo/execução/fase/tempo e flush, inclusive na avaliação
  inicial. Encerra o monitor em interrupções, sem alterar cálculos ou RNG.
- Validação: 333 testes locais (331 aprovados, duas omissões), onze regressões
  novas, duas bases/AGs consecutivos com ESM-2 real e 127 arquivos auditados;
  11 tabelas/previsões tradicionais e 15 previsões de cinco modelos operacionais
  exatamente iguais. Ensaio de indexação com cópia de manifesto de 264.012
  históricos: 21 gravações → uma, 16,292 s → 1,426 s (não é o AG integral).
- Nenhuma mudança de operadores, fitness, domínio, defaults, seleção ou contrato
  científico. Candidata PATCH, branch própria, sem merge/tag/release definitiva.
  [Diagnóstico, aplicação e limites](../ga_cache_progress.md).

### Changed — candidata 1.0.0 (não publicada)

- Novos artefatos físicos usam a infraestrutura central existente, com sete
  campos: base, algoritmo, representação, etapa, conteúdo, detalhes e execução.
  Um arquivo canônico por função, sem duplicata genérica de modelo/tabela/matriz.
  Leitores por função/manifestos mantêm os formatos históricos (com ou sem
  índice schema 1); não há migração automática de resultados existentes.
- Manifestos schema 2 identificados desde a primeira escrita, com repetição
  limitada de substituição atômica para locks transitórios no Windows; raízes
  canônicas normalizadas para aliases curtos 8.3 e caminhos relativos; checkpoints mantêm
  seus caminhos na retomada. Agregados registram listas exatas; embeddings usam
  cache COMPARTILHADA. Banco operacional tem caminho estável e aceita o histórico.
  Referências do pipeline evitam cópias de CSV; snapshots de proveniência têm
  finalidade própria. Links Markdown são resolvidos antes do cálculo de hashes.
- Consumidores de menu/CLI, datasets, modelos, tuning, AG, docking, validação
  externa, relatórios e utilitários ativos consultam funções centrais. Auditoria
  somente leitura via `artifacts --audit` e inventário estático reproduzível.
- MAJOR por substituir os nomes físicos contratuais nas novas execuções: scripts
  externos que acessam diretamente `model.joblib`/`metrics.csv` precisam usar
  `artifact_path` ou o manifesto. Não significa novo método científico.
- Algoritmos, defaults, operadores/fitness/domínio, descritores e seleção de
  modelos preservados. ESM-2 muda somente o caminho do cache e normaliza essa
  costura de I/O na assinatura científica; o SHA físico continua distinto.
  Validação local: 322 testes, 320 aprovados e duas omissões; integração real CPU
  aprovada separadamente, 11 tabelas/previsões tradicionais e embeddings brutos
  ESM-2 6×320 exatamente iguais ao código anterior.
  Evidências, exceções e limites em `docs/artifacts_and_preparation.md` e
  `docs/validation.md`. Branch própria, sem merge/tag/release definitiva.

### Added — candidata 0.11.0 (não publicada)

- Perfil opt-in `vinicius_random_search`: split único 90/10, CV repetida 10×10
  materializada no desenvolvimento, busca aleatória por menor RMSE médio e 300 s
  por base/representação/regressor com espaço da Tabela II de Duarte et al.
  Preset completo de cinco representações × cinco modelos e exemplo reduzido
  personalizado; UESB/LHS/Random continuam independentes (Random é extensão).
- Scaler para todos os regressores dentro de cada treino; BR sklearn sem L2
  histórico, busca not_applicable; MLP Adam/ReLU/lote 512/early stopping/paciência 3.
  Demais parâmetros seguem defaults sklearn registrados. Nenhum override
  histórico é herdado silenciosamente. Tipos, limites e dados incompatíveis são
  rejeitados/registrados sem clipping corretivo dos candidatos.
- Orçamento monotônico flexível entre folds, sem número fixo de tentativas:
  preserva vencedores com CV completa, exclui tentativas parciais e registra
  excedentes, falhas, invalidações, avisos, seeds e hardware/threads. Inteiros
  log-uniformes usam massa proporcional a 1/k; CV interna e timeout são decisões
  operacionais documentadas, sem código dos autores localizado na auditoria.
- Reajuste e bundle persistido somente no desenvolvimento; avaliação única no
  teste reservado. Sequências, alvos e AD correspondem ao ajuste efetivo. Não há
  refit implícito em 100%, seleção automática para o AG ou alteração de suas opções.
- CLI/JSON e menu 3 com perfil, prévia, orçamento/CV/seeds/threads e checkpoints
  atômicos; manifestos/nomes existentes e métricas compatíveis com o catálogo.
  Rankings CV e resultados de teste separados. Correções de JSON estrito para
  avisos ausentes no pandas 3 e retry limitado de arquivos bloqueados no Windows.
- Compatibilidade: protocolo histórico permanece padrão, incluindo seus defaults,
  normalização e ajuste integral. `ga.py`, `optimization.py`, `domain.py`,
  `registry.py`, descritores e extrator ESM-2 preservados. Sem regra obrigatória
  de dois ESM + referências, novos dados/docking, aprendizagem ativa ou fine-tuning.
- Versão MINOR 0.11.0 sobre candidata 0.10.1, branch própria e revisão sem merge
  ou release definitiva. Testes/evidências e limites em `docs/validation.md`;
  uso e distinção artigo/interpretação em `docs/hyperparameter_search.md`.

### Consolidation — candidata 0.10.1 (não publicada)

- Baseline computacional com ESM-2 para o desenvolvimento do framework da tese
  de doutorado, no PPG em Ciência da Computação da UFU, sob orientação do
  Prof. Dr. Murillo Guimarães Carneiro. README e contrato da baseline reorganizados;
  proveniência SAGAPEP/Duarte et al. e roadmap futuro separados do código disponível.
- Consolida a integração acumulada abaixo: ESM-2 opcional congelado, preparação
  pelo menu 2/CLI, cache por sequência/contrato, matriz e IDs, scaler por treino,
  bundles recarregáveis/AG e nomes/manifestos. Dados, modelos e defaults históricos
  preservados; nenhuma nova funcionalidade científica nesta consolidação.
- Versão runtime centralizada em `_version.py`, compartilhada por API, CLI e
  metadados; versão do pacote sincronizada em 0.10.1. Regra LF explícita somente
  para o extrator ESM-2 preserva sua assinatura entre checkouts Windows/Linux.
- CI comum Linux/Windows sem dependências ESM-2/pesos; workflow separado de
  integração real CPU com smoke reduzido. Restrições opcionais das bibliotecas
  testadas e instruções de instalação/reprodução documentadas.
- Produtos locais ignorados, fontes de análise e evidências históricas rastreadas
  preservadas. Materiais locais das candidatas documentais 0.8.3/0.9.1 abaixo
  não são automaticamente incluídos na distribuição nem novos resultados desta entrega.
- Compatibilidade: bundles exigem ambiente/contrato registrado; nenhuma conversão
  implícita de sklearn 1.8.0 para 1.9.1. Sem tuning do artigo, aprendizagem ativa,
  meta-aprendizado, adaptação, nova campanha extensa ou docking.
- PATCH da candidata efetiva 0.10.0, verificada na árvore local; última release
  publicada v0.8.2. Testes e alcance em `docs/validation.md`. PR em draft até os
  testes e confirmação explícita do responsável; sem tag/release definitiva.

### Added — candidata 0.10.0 (não publicada; aguardando testes do responsável)

- Menu principal → 2 oferece seleção explícita de representações e ESM-2 8M,
  com CPU/lote/cache configuráveis, prévia de quantidade/destinos e resumo de
  reaproveitamento. Geração independente de scores; NPZ bruto e associação
  posição/ID/sequência/rótulo preservam ordem e duplicatas, sem alvos fictícios.
- Preparações com scores suficientes reutilizam o preparo supervisionado existente
  e podem ser consumidas por `train --prepared`. O treino lê a matriz persistida,
  mantém scaler por fold/divisão e persiste o contrato usado também pelo AG.
  Conflitos de rótulos impedem o treino, mas não a extração não supervisionada.
- Política central `artifact_names.py`: exportações identificadas em `_artifacts/`,
  manifestos por execução com composição/configuração/origens/hashes e correlação
  de etapas. Avaliações, modelos, descritores, embeddings, AG, docking, snapshots
  e relatórios utilizam a política. Índices portáveis preservam caminhos contratuais;
  leitores centrais aceitam nomes históricos e resolução por manifesto.
- Cache ESM-2 compartilhado entre bases permanece único por sequência/contrato;
  exports identificados usam escopo `compartilhado`. Layout nativo dos pesos HF e
  do SQLite operacional preservado. Nenhuma migração/renomeação de resultados antigos.
- Comando `artifacts` simula publicação de nomes/manifestos; `--apply` é explícito
  e adiciona exportações sem mover os originais. Links relativos dos relatórios
  identificados ajustados; originais mantidos e hashes de ambos registrados.
- `.gitignore`: `/analises/` real, aliases `/análise/` e `/analise/`, overrides
  `.env.*` com exceções para exemplos. 28 fontes próprias preservadas em
  `scripts/analysis/`; nenhum arquivo retirado do índice. Evidências históricas
  rastreadas, dados, fixtures e resultados científicos existentes preservados.
- Validação: testes com mocks, smoke pequeno do menu até os cinco modelos/AG com
  pesos reais CPU e alvos explicitamente sintéticos; comparação determinística de
  11 tabelas e previsões dos cinco regressores. Detalhes em `docs/validation.md`.
  Encoder, pooling, algoritmos, defaults, fitness, operadores e AD não alterados.
- Pacote, CLI e metadados novos sincronizados em 0.10.0 após auditoria local.
  Branch de implementação; sem merge, auto-merge, nova submissão de docking,
  tag ou release. Alterações locais das candidatas anteriores preservadas.

### Documentation — candidata 0.9.1 (não publicada)

- Edição ampliada em `analises/comparativo_com_esm2/`: relatórios gerais e dos
  líderes, três documentos científicos LaTeX/PDF, tabelas completas e nove
  figuras vetoriais/PNG, além de 20 slides editáveis e 19 de apoio com roteiro.
- Acrescenta 15 modelos ESM-2 operacionais às 150 combinações tradicionais,
  sem duplicar o AAC LHS inicial ou contar a tentativa de AG incompleta.
  Compara 55 configurações por base, seis AGs completos e 1.640 observações
  do Top 10 original, mantendo as dez referências ausentes como indisponíveis.
- BR + ESM-2 lidera a CV das três bases; coincidência com a melhor média
  externa ocorre em duas delas, no ranking descritivo de Top 10 completo.
  Pré-processamento, seeds finais, domínio e orçamentos distintos são
  ressalvados; docking UNVERIFIED não recebe equivalência formal ao treino.
- Validação por recálculo independente, pareamento nas avaliações originais
  dos seis AGs, hashes dos arquivos e testes puros de métricas. PDFs e
  apresentações conferidos visualmente. Não se executa treino, inferência,
  extração de embeddings, AG ou docking nesta análise.
- Pacote, CLI e metadados identificam 0.9.1. Dados, modelos, resultados,
  alterações locais ESM-2 da candidata 0.9.0 e entregas anteriores são
  preservados. Suíte integral e CI de integração permanecem pendentes.
  Sem novas tags/releases ou reescrita de histórico.

### Added — candidata 0.9.0 (não publicada)

- Perfil opcional `esm2_vinicius`: checkpoint ESM-2 t6/8M congelado, última
  camada de 320 atributos, tokenizer correspondente, padding fixo de 50 tokens,
  sem truncamento e pooling pela máscara. Tokens especiais com máscara 1
  participam da média, interpretação operacional da ambiguidade do artigo.
- Encoder sob demanda/reutilizado, CPU padrão, lotes, ordem/duplicatas,
  validação de entradas e cache persistente bruto por sequência/contrato/revisão,
  com validação de integridade e substituição atômica. Dependências opcionais
  via extra `[esm2]`; baseline funciona sem torch/transformers.
- Pipeline `StandardScaler + regressor` para BR/RF/KNN/SVR/MLP, ajustada por
  fold/divisão, persistida com metadados completos e usada também pelo AG.
  BR histórico mantém sua normalização L2; não há escalonamento duplicado no BR ESM.
- CLI, menu, relatórios, exemplo reduzido, smoke CPU com alvos sintéticos e
  manual `docs/esm2.md`. Opção explícita `paired_representation_seeds` permite
  novas comparações com sementes pareadas; default histórico preservado.
- Testes offline com mocks, integração opt-in com pesos reais CPU e comparação
  determinística: 11 tabelas e previsões dos cinco algoritmos exatamente iguais
  à árvore local anterior. Evidências detalhadas em `docs/validation.md`.
- Escopo científico: representação nova autorizada, sem mudança dos dados,
  descritores, defaults dos regressores, operadores/fitness/AD ou validação externa.
  Random é extensão. Sem tuning de 5 minutos, campanhas extensas ou docking novo;
  não se declara reprodução experimental integral nem igualdade às métricas publicadas.
- Pacote, CLI e metadados sincronizados em 0.9.0 após auditoria e validação local.
  Candidata em revisão; nenhuma tag/release publicada ou histórico reescrito.
  As alterações locais da candidata documental 0.8.3 abaixo foram preservadas.

### Documentation — candidata 0.8.3 (não publicada)

- Relatório `analises/relatorio_baseline_experimental.md`: comparação retrospectiva
  dos quatro treinamentos operacionais (155 artefatos; 150 combinações distintas
  por base), três campanhas de AG e docking exploratório já registrados.
- Rankings separados por base/protocolo, parâmetros e fontes rastreáveis, tabelas
  completas, gráficos de RMSE e convergência. Dobras de CV não são tratadas como
  execuções independentes; docking UNVERIFIED não recebe validação formal.
- Apresentação técnica em português: 20 slides editáveis, PDF para leitura,
  roteiro de 26,5 minutos, rastreabilidade e 16 slides de apoio com os rankings
  completos. Arquivos em `analises/apresentacao_baseline/`, com arquitetura,
  protocolos, resultados e questões para decisão do grupo. PowerPoint e PDF
  conferidos sem novos experimentos ou mudanças nos módulos científicos.
- Reprodução das tabelas e figuras experimentais em LaTeX, PDF e PNG em
  `analises/figuras_tabelas_experimentos/`, com ausência de hold-out explícita,
  diagnóstico OOF e rastreabilidade dos scores observados.
- Análise dos líderes preditivos em `analises/predicao_vs_otimizacao/`: cinco
  tabelas, cinco figuras, relatórios e PDF. Ranking descritivo pela média externa
  do Top 10 originalmente selecionado por previsão, restrito a cobertura 10/10.
  Coortes completas, referências de treino e vencedores por execução ficam
  separados; cobertura parcial não representa dez buscas independentes.
  Docking UNVERIFIED mantém interpretação exploratória, sem nova execução
  científica ou alteração retrospectiva da seleção por CV.
- Validação por recálculo das métricas salvas, invariantes e SHA-256 dos arquivos
  protegidos; três testes existentes de métricas na análise inicial e nove na
  análise dos líderes, sem treino, inferência, AG ou docking novos. Na análise
  dos líderes, 205 verificações do gerador e 188 independentes aprovadas, com
  PDF de 12 páginas revisado visualmente. Evidências em
  `analises/evidencias_baseline/` e `analises/predicao_vs_otimizacao/evidencias/`.
- Sem impacto científico sobre o método ou resultados originais. Nesta entrega,
  pacote, CLI e metadados de novas operações identificam a candidata 0.8.3,
  sincronizados conforme AGENTS.md/CONTRIBUTING.md. Os artefatos históricos e
  seus metadados não são regravados. Sem novas tags/releases ou reescrita de
  histórico. Testes puros de métricas e auditoria de resultados salvos são
  registrados nas evidências. A suíte integral permanece pendente porque inclui
  treino/AG sintéticos, proibidos nesta tarefa; não se declara CI ou publicação.
