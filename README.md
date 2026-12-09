# SAGAPEP Framework

**Baseline computacional com ESM-2 para o desenvolvimento do framework da tese de doutorado.**

Pesquisa desenvolvida no Programa de Pós-graduação em Ciência da Computação da
Universidade Federal de Uberlândia (UFU), sob orientação do professor
Dr. Murillo Guimarães Carneiro.

**Baseline computacional v1.1.0.** A consolidação reúne ESM-2, tuning opt-in,
artefatos canônicos, cache/progresso do AG e a nova base auditada.
A tag imutável [v1.1.0](https://github.com/amaurywalbert/sagapep_framework/releases/tag/v1.1.0)
identifica a entrega integrada à `main` pelo [PR #16](https://github.com/amaurywalbert/sagapep_framework/pull/16).
Veja o [contrato da baseline](docs/thesis_baseline.md) e as
[evidências de validação](docs/validation.md).

A reprodução do SAGAPEP estabelece a referência inicial: regressores estimam
scores de docking e orientam um Algoritmo Genético (AG). ESM-2 acrescenta
embeddings pré-treinados congelados. Esta entrega organiza a base de engenharia
e experimentação para as próximas contribuições da tese. Surrogates e Domínio
de Aplicabilidade (AD) permanecem estáticos durante a busca; aprendizagem ativa,
meta-aprendizado e coordenação adaptativa são etapas futuras.

## Funcionalidades disponíveis

| Componente | Implementação atual |
| --- | --- |
| Dados | Auditoria de CSV, limpeza, duplicatas/conflitos, cache verificável; Dataset Builder Random/LHS e estados PENDING/PARTIAL/READY. |
| Representações | AAC, AAL, CKSNAP, CKSAAGP e combinações tradicionais; ESM-2 isolado, opcional, 320 atributos. |
| Preparação ESM-2 | Menu **2 — Preparar dados e descritores**, modo **3 — ESM-2**; aceita sequências sem scores e preserva IDs, ordem e duplicatas. |
| Treinamento | BR, RF, KNN, SVM/SVR e MLP, CV repetida, hold-out opcional, previsões fora da dobra, scaler por treino e persistência. |
| Tuning opt-in | Perfil vinicius_random_search: split 90/10, CV 10×10, busca aleatória de 300 s flexíveis por combinação, scaler para todos e bundle ajustado somente no desenvolvimento. |
| Otimização | AG com bundle persistido, representação e pré-processamento correspondentes; AD e rankings auditáveis. |
| Validação externa | Exportação de candidatos, importação HPEPDOCK/CSV ou SQLite e comparação strict/exploratory; sem retreino automático. |
| Rastreabilidade | Catálogo, configurações, seeds, contratos, nomes identificados, manifestos e SHA-256. |

Previsão, fitness e score observado são grandezas distintas. Resultados
computacionais e docking não comprovam atividade biológica.

## Instalação e primeiro uso

Python **3.11** é o ambiente coberto pelo CI. Enquanto o repositório for privado,
o clone exige acesso autorizado. Para instalar a baseline:

```powershell
git clone --branch v1.1.0 https://github.com/amaurywalbert/sagapep_framework.git
cd sagapep_framework
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[esm2]"
.\.venv\Scripts\python.exe -m sagapep --version
.\.venv\Scripts\python.exe -m sagapep interactive
```

No Linux use `.venv/bin/python`. Nos comandos seguintes, `python` representa
esse ambiente. Para usar somente descritores tradicionais, instale `-e .`;
PyTorch/Transformers são opcionais e carregados apenas ao solicitar ESM-2.

ESM-2 usa **CPU por padrão**, sem exigir GPU. O primeiro uso baixa
tokenizer/pesos de `facebook/esm2_t6_8M_UR50D` e registra a revisão efetiva.
Pesos ficam em `storage/esm2_weights/` e vetores brutos no cache compartilhado
`storage/esm2_embeddings/`. Após o primeiro download,
`--esm-local-files-only` permite uso sem rede. Pesos não acompanham a release.

O ambiente local validado usa Python 3.11.9, NumPy 2.4.6, pandas 3.0.5,
scikit-learn 1.9.1, SciPy 1.17.1, torch 2.15.0 e transformers 4.57.6.
As [restrições opcionais do ambiente testado](requirements/constraints-tested.txt)
podem ser aplicadas com
`python -m pip install -c requirements/constraints-tested.txt -e ".[esm2]"`.
As faixas suportadas estão em `pyproject.toml`; o CI também verifica resolução
limpa. Para recarregar um bundle, preserve as versões registradas nele.

## Nova base versionada

`data/base_uesb_296.csv` contém 296 registros e scores numéricos na coluna
`best_docking_score`; a sequência está em `peptide_fasta_sequence`. Há uma duplicata
idêntica: o CSV original permanece intacto, a preparação supervisionada existente
registra a exclusão e usa 295 sequências. O menu 2/3 mostra a base e o aviso;
`dataset-list --include-duplicates` exibe a auditoria. A base padrão continua
`data/base_uesb.csv`. [Hash, proveniência não informada e reprodução](docs/datasets/base_uesb_296.md).

```powershell
python -m sagapep prepare --config examples/base_uesb_296_smoke.json --representations AAC --output results/uesb296_preparacao
python -m sagapep train --config examples/base_uesb_296_smoke.json --output results/uesb296_treino
```

Esses comandos são ensaios reduzidos de engenharia, sem otimização ou docking.

## Preparar, treinar e executar o AG

Se o AG ficar muito tempo sem saída no terminal, consulte
[o diagnóstico e a correção de cache/progresso](docs/ga_cache_progress.md).
A sessão antiga precisa ser encerrada para carregar a atualização.

No menu 2, selecione a base, as colunas e o modo 3; confira a prévia e confirme.
Pode-se gerar embeddings antes de obter scores. O treinamento exige rótulos
observados válidos; nenhuma pontuação fictícia é criada.

A CLI oferece o mesmo fluxo com o CSV UESB já versionado:

```powershell
python -m sagapep prepare --data data/base_uesb.csv --representations esm2_vinicius --esm-device cpu --output results/teste_esm2
# Copie a pasta preparations/preparation_* exibida pelo comando:
$prep = Read-Host "Pasta da preparação ESM-2"
python -m sagapep train --prepared "$prep" --algorithms BR --cv-splits 2 --cv-repeats 1 --test-fraction 0.2 --output results/teste_esm2
python -m sagapep models --catalog results/teste_esm2/models
python -m sagapep ga --prepared "$prep" --catalog results/teste_esm2/models --output results/teste_esm2 --all-trained --runs 1 --generations 1 --population-size 4 --tournament-size 2
```

É um ensaio reduzido de software. `train --prepared` reconhece a preparação
ESM-2 tipada quando não há configuração/representação explícita. O treino lê
o NPZ persistido; novos candidatos do AG consultam o cache antes do encoder.
Para os cinco regressores e o pipeline completo:

```powershell
python -m sagapep pipeline --config examples/esm2_quick.json
# Referência tradicional, sem ESM-2:
python -m sagapep pipeline --config examples/quick.json --output results/teste_tradicional
```

Cada execução recebe uma pasta própria. Os exemplos reduzem CV/RF/MLP/AG;
não reproduzem a grade científica integral.

Para testar somente o novo treinamento com busca, sem iniciar o AG:

```powershell
python -m sagapep train --config examples/vinicius_random_search_smoke.json
```

O [manual de tuning](docs/hyperparameter_search.md) reúne o preset completo,
o roteiro do menu 3, os espaços de busca, seeds e a política temporal flexível.

O [perfil ESM-2](docs/esm2.md) fixa seis blocos/8M, última camada, float32,
50 tokens sem truncamento e média ponderada pela máscara. BOS/EOS com máscara
1 participam da média, interpretação operacional documentada da ambiguidade
do artigo. `StandardScaler` vê somente o treino de cada fold/divisão.
O bundle operacional final é reajustado na base completa, conforme o contrato
histórico; essa diferença em relação ao modelo de avaliação é explícita.

## Fluxo e organização dos artefatos

```mermaid
flowchart LR
  CSV[CSV e proveniência] --> P[Preparação]
  P --> D[Descritores ou embeddings brutos]
  D --> T[CV e hold-out]
  T --> B[Bundle final: scaler, regressor e AD]
  B --> G[AG com modelo congelado]
  G --> E[Rankings e exportação]
  E --> O[Docking externo]
  O --> V[Importação e validação]
```

```text
results/<estudo>/
  datasets/                       # limpeza e cache supervisionado
  preparations/preparation_*/     # NPZ, associação de linhas e metadados identificados
  training_*/                    # CV, teste, previsões e relatório
  models/<model_id>/              # bundle e metadados identificados
  optimization_*/                # AG, candidatos e relatórios
  .../*__manifesto__*.json        # índice dos arquivos canônicos por função
storage/                         # caches/pesos/SQLite operacionais locais
```

Arquivos novos usam um único nome canônico de sete campos: base, algoritmo,
representação, etapa, conteúdo, detalhes e execução. Leitores consultam a função
no manifesto; os formatos históricos continuam legíveis. `python -m sagapep
artifacts --directory PASTA --dataset BASE --audit` verifica nomes e hashes sem
gravar. O modo `--apply` mantém a exportação adicional explícita de legados.
Veja [preparação, nomes e consumidores](docs/artifacts_and_preparation.md).

`results/`, `storage/`, produtos locais de `analises/` (e aliases
`análise/`, `analise/`), caches e bases operacionais geradas são ignorados.
Código de análise fica em `scripts/analysis/`. Arquivos históricos já
rastreados, CSVs de referência e fixtures são preservados. LHS/Random
operacionais não acompanham a release: use suas fontes próprias ou o
[Dataset Builder](docs/dataset_builder.md), obtenha docking externo e finalize
os dados antes de treinar. Bases recém-geradas não possuem rótulos.

## Docking e validação externa

O AG exporta candidatos e relatórios; o docking é realizado externamente.
Menu 6 e CLI importam os retornos sem ajustar os modelos. Exemplo:

```powershell
$experiment = Read-Host "Pasta optimization_*"
$return = Read-Host "Arquivo de retorno HPEPDOCK/CSV"
python -m sagapep validate-external --experiment "$experiment" --files "$return" --analysis-mode exploratory --output results/validacao_externa
```

O padrão da CLI é `strict`: métricas formais exigem comparabilidade de
protocolo documentada. `exploratory` calcula diferenças numéricas sem certificar
equivalência; mantém colunas e interpretação separadas. O
[manual externo](docs/external_validation.md) explica mapeamento, protocolos,
rank 1, cobertura e métricas. O [repositório de docking](docs/docking_repository.md)
descreve SQLite, importação incremental, planejamento e backups.

## Reprodução e verificação

Registre commit/tag exatos, hash do CSV, configuração completa, seeds,
folds/hold-out, versões das bibliotecas, revisão do checkpoint e manifestos.
Preserve originais e use uma nova saída. Para comparar representações,
mantenha dados, divisões, orçamento e protocolo iguais; seeds pareadas são
opt-in, conforme o [contrato ESM-2](docs/esm2.md).

```powershell
python -m unittest discover -s tests -v
python -m pip check
# Pesos reais CPU, menu, cache, cinco modelos e AG:
python scripts/smoke_menu_preparation.py --download-weights
```

A suíte comum usa mocks para o backend ESM-2 e não baixa pesos. A integração
real é opt-in e tem workflow separado. O smoke usa alvos **sintéticos**,
não executa docking e grava sua evidência em pasta nova. Contagens, comparação
tradicional e limites estão no [registro de validação](docs/validation.md).

## Compatibilidade, limites e roadmap

Bundles antigos mantêm seus contratos. A carga exige a versão exata de
scikit-learn usada na persistência; modelos operacionais 1.8.0 não são convertidos
para 1.9.1. Preserve o ambiente original e consulte
[o diagnóstico de modelos](docs/model_selection.md). ESM-2 verifica ainda
revisão, código do extrator e dependências. Joblib exige arquivos confiáveis.
Resultados antigos não são renomeados ou migrados implicitamente.

O [perfil opt-in de tuning](docs/hyperparameter_search.md) implementa a Tabela II,
CV e teste reservado, com interpretações operacionais documentadas. O protocolo
histórico continua padrão; não houve reprodução experimental integral nem
controle de homologia entre folds. O AD não é incerteza
calibrada; cobertura parcial e seleção de candidatos limitam inferências externas.
O default tradicional permanece preservado. As diferenças do protocolo do artigo
estão explicitadas em `docs/esm2.md`.

Próximas etapas da tese, ainda **não implementadas**:

- Comparações controladas de representações e protocolo experimental autorizado.
- Meta-aprendizado entre tarefas/alvos.
- Aprendizagem ativa com aquisição e incorporação auditável de observações.
- Atualização/coordenação adaptativa de surrogates e avaliação sob orçamento equivalente.

## Proveniência e documentação

Silva, E. A. D.; Palmeira, L. S.; Garcia-Júnior, M. A.; Martins, L. G. A.;
Jin, Y.; Andrade, B. S.; Sabino-Silva, R.; Carneiro, M. G.
**A surrogate-assisted genetic algorithm framework to discover peptides against
COVID-19 virus**. IEEE CEC, 2024.
[PDF de referência existente](docs/references/sagapep_cec2024.pdf).

Duarte, V. P.; Andrade, B. S.; Sabino-Silva, R.; Carneiro, M. G.
**Improving Surrogate-Assisted Genetic Algorithm Peptide Discovery with ESM-2
Embeddings**. [Manuscrito de referência fornecido](docs/references/Vinicius_cec_pap458s2.pdf).
A identificação do arquivo não comprova publicação definitiva; DOI e permissões
de redistribuição não foram estabelecidos nesta auditoria. A implementação local
distingue escolhas operacionais e diferenças do artigo.

[Arquitetura](docs/architecture.md) · [Baseline estática](docs/static_baseline.md) ·
[Menu](docs/interactive.md) · [Política de monômeros](docs/singleton_policy.md) ·
[Baseline atual](docs/thesis_baseline.md) · [Baseline histórica v0.8.2](docs/baseline_v082.md) ·
[Registro histórico v0.7.0](docs/history/thesis_baseline_v070.md) ·
[Análises históricas](analises/resultados_discussao/README.md) ·
[Changelog](CHANGELOG.md) · [Contribuição](CONTRIBUTING.md).
