# Baseline computacional com ESM-2 para a tese

Pesquisa no Programa de Pós-graduação em Ciência da Computação da UFU,
sob orientação do professor Dr. Murillo Guimarães Carneiro.

## Identidade e estado de consolidação

| Campo | Referência |
| --- | --- |
| Designação | Baseline computacional com ESM-2 para o desenvolvimento do framework da tese de doutorado |
| Versão candidata | 1.0.0; ainda não consolidada |
| Branch | `codex/canonical-artifact-names`, derivada da candidata 0.11.0 / PR #14 |
| Última release estável | [v0.8.2](https://github.com/amaurywalbert/sagapep_framework/releases/tag/v0.8.2), commit `7b9e6cb7421850333c6352e92a6bff6ea61c7d22` |
| Identidade da candidata | Commit e checks registrados no PR; não há tag definitiva |
| Condição para integração | Testes do responsável e confirmação explícita de funcionamento do ESM-2, além do CI |
| Preservação | Sem reescrita de histórico, migração de modelos ou alteração de tags/releases publicadas |

A candidata 0.10.1 está no commit `18a436fea8c462451be581e923922b72e5440f8d`,
PR #13 em draft, ainda sem merge. A 0.11.0 é um incremento MINOR por acrescentar
o perfil compatível e opt-in de busca de hiperparâmetros e avaliação; o protocolo
histórico continua padrão. Nenhuma candidata intermediária é release estável.
O changelog conserva seus registros de trabalho.
A candidata 1.0.0 substitui os nomes físicos das saídas novas por arquivos
canônicos, preservando os leitores históricos e os protocolos científicos.
O incremento MAJOR sinaliza a mudança para consumidores externos de nomes curtos.

A reprodução do SAGAPEP estabelece a referência científica inicial. Embeddings
ESM-2 congelados ampliam as representações. A candidata passa a ser o ponto
de partida de engenharia e experimentação das próximas contribuições da tese,
após validação e integração pelo fluxo normal do repositório.

## Contratos disponíveis

A [arquitetura](architecture.md) separa preparação, treino, catálogo, AG e
validação externa. O [README](../README.md) contém a instalação e os comandos
iniciais; os manuais existentes detalham os contratos:

- [ESM-2](esm2.md): checkpoint t6/8M, seis blocos, 320 atributos, última camada,
  50 tokens, sem truncamento, média pela máscara incluindo especiais ativos,
  float32, pesos congelados e revisão efetiva; escolhas operacionais distinguidas
  da evidência do manuscrito de Duarte et al.
- [Preparação e artefatos](artifacts_and_preparation.md): menu 2, CSV sem labels,
  NPZ bruto e tabela de associação por posição/ID/sequência/rótulo, cache entre
  bases, treino com matriz persistida, nomes identificados e manifestos.
- [Baseline estática](static_baseline.md): descritores tradicionais, cinco
  regressores, operadores, fitness, domínio e seleção histórica.
- [Validação externa](external_validation.md): scores observados e previstos,
  fitness e docking separados; strict/exploratory, cobertura e comparabilidade.
- [Dataset Builder](dataset_builder.md), [monômeros](singleton_policy.md) e
  [compatibilidade de modelos](model_selection.md).

Scaler e regressor são ajustados dentro de cada treino de CV ou desenvolvimento
do hold-out. O modelo operacional final usa a base completa, seguindo o contrato
histórico, e não produz uma nova estimativa de generalização. O AG recarrega esse
bundle e usa a mesma representação/pré-processamento. Importação externa não
retroalimenta modelos. Meta-aprendizado, aprendizagem ativa e adaptação não estão
implementados.

## Reproduzir sem alterar o histórico

1. Recupere o commit exato do PR; após publicação, use a tag imutável.
2. Instale o ambiente e registre as versões efetivas. Para bundles existentes,
   respeite as versões persistidas, inclusive scikit-learn e extrator ESM-2.
3. Preserve CSV de entrada e seu hash, protocolo de docking, configuração,
   seeds, divisões e orçamento. Gere saídas em pasta nova.
4. Execute preparação, treinamento/avaliação e AG conforme os manuais. Preserve
   modelos, manifestos, revisão dos pesos e caches necessários.
5. Exporte candidatos para docking externo; importe os retornos reais com
   proveniência e modo de análise explícitos.
6. Para comparar representações, mantenha a mesma base/divisões e orçamento;
   documente diferenças de pré-processamento, sem atribuir toda variação ao encoder.

UESB e fixtures de referência já rastreadas são preservadas. Bases operacionais
LHS/Random, pesos, caches, SQLite e modelos treinados não acompanham esta entrega.
O Dataset Builder gera sequências sem scores; docking e finalização são etapas
distintas. Nenhum score sintético dos smoke tests representa docking real.

A [validação](validation.md) separa suíte comum com mocks, integração real CPU,
smoke reduzido e comparações determinísticas. O CI comum não instala o extra ESM-2
nem baixa pesos; um workflow específico valida o encoder real em CPU.
A [nota de release 0.10.1 em rascunho](release_notes.md) preserva a preparação
anterior. A candidata 0.11.0 está descrita no [changelog](../CHANGELOG.md) e no
manual de tuning; nenhuma das duas foi consolidada.

## Limites e evolução

A candidata 0.11.0 oferece [tuning conforme Tabela II, CV e teste](hyperparameter_search.md),
com ambiguidades e política temporal flexível explicitadas. Não reproduz
splits/seeds não informados pelos autores ou todas as métricas do artigo.
BOS/EOS, biblioteca, precisão e
revisão são escolhas documentadas. Os defaults tradicionais não mudam. Não houve
campanha extensa, novo docking ou validação biológica nesta consolidação.

Futuras contribuições devem avaliar representações, meta-aprendizado, aquisição
ativa e coordenação adaptativa sob protocolo explícito e orçamento comparável,
com versões próprias. Essas etapas exigem evidências novas; não são capacidades
desta baseline.

## Referências históricas preservadas

A referência inicial `v0.3.0` e todas as tags posteriores permanecem imutáveis.
A [baseline v0.8.2](baseline_v082.md) documenta o estado anterior ao ESM-2.
O antigo conteúdo deste documento está preservado no
[registro v0.7.0](history/thesis_baseline_v070.md), com os links relativos
ajustados à localização histórica. `v0.7.0` continua recuperável no commit
`b925d3a50b2c10c149372f54c04756aafaf62ec3`.
