# SAGAPEP Framework - descoberta de peptídeos assistida por surrogates

O SAGAPEP Framework é um produto de triagem computacional para descoberta de
peptídeos. Ele extrai atributos de sequência, avalia modelos surrogate com
validação cruzada e usa os modelos de menor erro para orientar um algoritmo
genético. Cada execução registra parâmetros, sementes, métricas, candidatos e
figuras para auditoria e reprodutibilidade.

## Capacidades

- Base de pares `sequência -> best_docking_score` em `data/base_uesb.csv`.
- Descritores AAC, AAL, CKSNAP (`k=1` a `5`) e CKSAAGP (`k=1` a `5`), incluindo
  pares híbridos.
- Surrogates BR, RF, KNN, SVM/SVR e MLP.
- Validação cruzada repetida para medir RMSE, MAE e R² fora da dobra.
- Na execução integral, seleção automática dos **dois melhores modelos com
  atributos simples** e dos **dois melhores com atributos híbridos**, por menor
  RMSE médio. Somente esses quatro modelos guiam o AG.
- AG minimizador com população 50, torneio 3, cruzamento de dois pontos, os dois
  operadores independentes de mutação e reinserção ordenada.
- Figuras por execução: distribuição da base, convergência do AG, comparação de
  scores e ranking de candidatos.

Os descritores recalculados também são comparados aos CSVs de `data/processed/`.
Esses arquivos de entrada nunca são alterados pelo framework.

## Requisitos

- Windows com PowerShell.
- Python **3.11 de 64 bits** disponível pelo Python Launcher (`py -3.11`).
- Internet somente na primeira instalação das dependências.

Confirme o Python antes de criar o ambiente:

```powershell
py -3.11 -VV
```

## Preparar o ambiente

Na raiz do repositório, crie um ambiente virtual exclusivamente com Python 3.11 e
instale o pacote local:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e .
python -c "import sys, numpy, pandas, sklearn; print(sys.version); print('numpy', numpy.__version__); print('scikit-learn', sklearn.__version__)"
python -m unittest discover -s tests -v
```

O comando de verificação deve mostrar Python 3.11. Para evitar incompatibilidade de
binários, não reutilize uma `.venv` criada com Python 3.12 ou outra versão.

### Reparar uma `.venv` incompatível

Um erro como `numpy._core._multiarray_umath` acompanhado por arquivos `cp312` em
uma `.venv` Python 3.11 indica que os binários foram instalados para outra versão do
Python. Feche processos que usem o ambiente e recrie **somente** a pasta `.venv`:

```powershell
deactivate
Remove-Item -LiteralPath .venv -Recurse -Force
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e .
python -m unittest discover -s tests -v
```

## Executar o experimento integral

A execução integral avalia a grade de surrogates por CV repetida e seleciona os
quatro guias do AG a partir do RMSE observado nessa mesma execução. Ela pode
demorar:

A grade integral utiliza BR, RF, KNN e SVM. O MLP permanece disponível no modo
interativo para experimentos selecionados.

```powershell
python -m sagapep --data data/base_uesb.csv --output results/reproduction
```

Para verificar somente a integração, sem CV nem seleção por RMSE, use uma execução
curta em uma pasta separada. Este modo não representa o protocolo integral:

```powershell
python -m sagapep --runs 1 --generations 5 --skip-cv --output results/smoke
```

## Executor interativo

Para escolher as experiências sem editar código, execute:

```powershell
python scripts/run_interactive_experiments.py
```

O menu permite escolher:

- os surrogates BR, RF, SVR (SVM polinomial) e MLP, individualmente ou todos;
- uma representação, uma combinação manual de até dois descritores ou todas as
  combinações da grade principal;
- a configuração padrão do AG, uma demonstração curta ou uma configuração
  personalizada (população, torneio, gerações, tamanho dos peptídeos e taxas);
- número de execuções e semente aleatória.

A opção **todas as combinações** usa AAC, AAL, CKSNAP `k=5` e CKSAAGP `k=1`, mais
seus seis pares: dez conjuntos de atributos para cada surrogate selecionado.
Valores alternativos de `k` continuam disponíveis na seleção manual.

No modo **representações individuais**, você pode informar vários números, por
exemplo `1,2,7,8`; isso cria quatro configurações individuais (AAC, AAL,
CKSNAP `k=5` e CKSAAGP `k=1`). No modo de pares, use `;` para separar as
combinações, por exemplo `1,2; 7,8`.

O terminal informa o avanço da CV por configuração e o avanço de cada execução do
AG. No final, mostra as configurações em ordem crescente de **RMSE** e os melhores
resultados do AG. Uma nova pasta em `results/interactive/` é criada para cada
experimento, evitando sobrescrever uma auditoria anterior.

Com a mesma base, parâmetros e semente base, uma configuração em comum entre os
dois modos — por exemplo BR/AAL — recebe a mesma semente de ajuste e de AG, mesmo
que tenha sido selecionada sozinha no modo interativo. Isso torna os
`predicted_score` comparáveis entre o executor interativo e a execução integral.

## Resultados e auditoria

As saídas de execução em `results/` são locais e estão no `.gitignore`: incluem
previsões, históricos e relatórios derivados que podem ser recriados pelos
comandos acima. A base e os descritores de referência em `data/` permanecem
versionados, pois são entradas necessárias para reproduzir o protocolo.

| Arquivo | Conteúdo |
| --- | --- |
| `configuration_manifest.csv` | Dados de entrada, semente, CV, configuração do AG e carimbo de execução. |
| `configuration_details.csv` | Configuração, descritores e sementes derivadas de cada modelo/execução. |
| `descriptor_validation.csv` | Comparação dos atributos recalculados com os dados pré-processados. |
| `surrogate_cv_summary.csv` | Métricas agregadas e ordenação por RMSE. |
| `surrogate_cv_folds.csv` | Métricas por dobra, incluindo o status de ajuste do MLP. |
| `surrogate_cv_predictions.csv` | Previsões fora da dobra para reanálise. |
| `selected_surrogates.csv` | Os quatro modelos escolhidos pela menor média de RMSE na execução integral. |
| `experiment_ranking.csv` | Ranking consolidado das configurações, com RMSE e agregados do AG. |
| `applicability_domain.csv` | Limiar de domínio por surrogate e quantidade de avaliações do AG aceitas/rejeitadas. |
| `ga_runs.csv`, `ga_history.csv`, `ga_candidates.csv` | Sementes, evolução e candidatos sem repetição de sequência nem de vetor de descritores equivalente. |
| `figures/` | Figuras 08, 15, 16 e 17 e `figure_manifest.csv` de cada execução. |
| `experiment_report.md` ou `scientific_interpretation.md` | Relatório legível da execução. |

### Limite do MLP

O framework limita o MLP a 300 épocas. Por isso, `ConvergenceWarning: Maximum
iterations (300) reached` significa que o otimizador não atingiu seu critério interno
antes desse teto; não é uma exceção nem invalida as previsões. O framework preserva o
parâmetro, não imprime o aviso bruto repetidamente e registra:

- `fit_status` e `convergence_warning` em cada dobra;
- `mlp_max_iter_reached_folds` nos resumos e no relatório final.

Para investigar outro orçamento de treinamento, registre explicitamente a alteração
de `max_iter` como uma nova configuração experimental.

## Interpretação científica

Scores mais negativos são melhores apenas no sentido do docking que gerou a base. Um
ganho previsto pelo surrogate não equivale a ligação física, bloqueio de Spike ou
atividade antiviral. A busca pode explorar erro/extrapolação do modelo. Por isso, o AG
só usa como aptidão uma previsão cujo vetor de atributos esteja até o percentil 95 das
distâncias entre vizinhos do treinamento, depois de normalizado. As previsões fora desse
domínio recebem uma aptidão ruim e não entram no ranking; o arquivo
`applicability_domain.csv` registra essa filtragem.

Essa proteção é importante porque a base contém peptídeos de 7 a 46 resíduos, enquanto
o AG pode explorar peptídeos curtos. Em especial, uma regressão linear como BR pode
transformar vetores CKSNAP muito distantes em scores artificialmente extremos. O limiar
não é uma incerteza calibrada nem prova de validade biológica: docking independente e
validação experimental continuam obrigatórios.

AAC descreve apenas frequências de aminoácidos; sequências que são permutações com a
mesma composição têm exatamente o mesmo vetor AAC e, portanto, a mesma previsão em
um surrogate determinístico como RF. O ranking condensa esses aliases em um único
candidato e informa o número de sequências equivalentes em
`descriptor_profile_sequences`.

`predicted_score` é sempre previsão do surrogate e
`requires_external_docking=true` é deliberado: este repositório não reproduz
PEP-FOLD3, HPEPDOCK, a avaliação por especialistas nem a validação laboratorial. Antes
de priorizar síntese, são necessários docking independente, filtros de toxicidade,
hemólise, solubilidade, estabilidade, imunogenicidade e ensaios experimentais.

As figuras e os candidatos do framework são resultados computacionais. Eles não
substituem docking externo, filtros de segurança ou validação experimental.
