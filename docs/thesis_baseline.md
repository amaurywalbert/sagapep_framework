# Baseline computacional com ESM-2 para a tese

Pesquisa no Programa de Pós-graduação em Ciência da Computação da UFU,
sob orientação do professor Dr. Murillo Guimarães Carneiro.

## Identidade e estado de consolidação

| Campo | Referência |
| --- | --- |
| Designação | Baseline computacional com ESM-2 para o desenvolvimento do framework da tese de doutorado |
| Versão | 1.1.0 — baseline computacional estável |
| Branch principal | `main` |
| Identidade | Tag imutável `v1.1.0`, criada no commit de merge do PR #16 |
| Integração | Autorização expressa do responsável em 09/12/2026; checks do repositório preservados |
| Preservação | Sem reescrita de histórico, migração de modelos ou alteração de tags/releases anteriores |

A entrega integra o trabalho dos PRs #13–#16: ESM-2/menu, tuning opt-in,
nomes canônicos, cache/progresso do AG e a nova base auditada. Os registros
intermediários estão em [histórico de desenvolvimento](history/development_pre_v110.md).
Os novos nomes físicos requerem adaptação de scripts que acessam nomes genéricos;
os leitores de resultados e bundles históricos permanecem disponíveis.

A reprodução do SAGAPEP estabelece a referência científica inicial. Embeddings
ESM-2 congelados ampliam as representações. Esta baseline é o ponto de partida
de engenharia e experimentação das próximas contribuições da tese.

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
do hold-out. No perfil histórico, o modelo operacional final usa a base completa e não produz
uma nova estimativa de generalização. No tuning opt-in, o bundle usa somente
o desenvolvimento e o teste fica reservado, conforme o manual de tuning. O AG recarrega esse
bundle e usa a mesma representação/pré-processamento. Importação externa não
retroalimenta modelos. Meta-aprendizado, aprendizagem ativa e adaptação não estão
implementados.

## Reproduzir sem alterar o histórico

1. Recupere a tag imutável `v1.1.0` e registre seu commit.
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

UESB e fixtures de referência já rastreadas são preservadas. A nova
[base UESB 296](datasets/base_uesb_296.md) acompanha esta entrega, com original e auditoria. Bases operacionais
LHS/Random, pesos, caches, SQLite e modelos treinados não acompanham esta entrega.
O Dataset Builder gera sequências sem scores; docking e finalização são etapas
distintas. Nenhum score sintético dos smoke tests representa docking real.

A [validação](validation.md) separa suíte comum com mocks, integração real CPU,
smoke reduzido e comparações determinísticas. O CI comum não instala o extra ESM-2
nem baixa pesos; um workflow específico valida o encoder real em CPU.
As [notas da versão](release_notes.md) descrevem a entrega; os rascunhos
anteriores permanecem no [histórico](history/release_notes_pre_v110.md).

## Limites e evolução

A baseline oferece [tuning conforme Tabela II, CV e teste](hyperparameter_search.md),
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
