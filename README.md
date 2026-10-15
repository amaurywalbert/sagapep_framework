# SAGAPEP - reprodução computacional auditável

Este repositório transforma os notebooks exploratórios em uma implementação Python
reutilizável do método descrito em `sagapep_monografia.pdf`: **S**urrogate-**A**ssisted
**G**enetic **A**lgorithm for **PEP**tide discovery. Ele reproduz o fluxo computacional
e registra os parâmetros e resultados necessários para auditoria, sem extrapolar os
limites científicos do estudo.

## O que é reproduzido

- Base de 296 pares `sequência -> best_docking_score` em `data/base_uesb.csv`.
- Descritores AAC, AAL, CKSNAP (`k=1` a `5`) e CKSAAGP (`k=1` a `5`), incluindo
  as seis combinações híbridas dois a dois da monografia.
- Os cinco surrogates da avaliação publicada: BR, RF, KNN, SVM/SVR e MLP, com os
  hiperparâmetros da Seção 4.1.2.
- Validação cruzada repetida 10 x 10 das Tabelas 2 e 3 e do Apêndice A: 100
  configurações no total.
- As quatro buscas de descoberta publicadas: BR/AAL, RF/AAC, BR/(AAL+CKSAAGP) e
  RF/(AAC+AAL), com dez execuções cada.
- AG minimizador com população 50, torneio 3, cruzamento de dois pontos, os dois
  operadores independentes de mutação e reinserção ordenada.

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

## Executar a reprodução da monografia

A execução integral avalia as 100 configurações de surrogate por CV repetida 10 x 10
e executa o AG nas quatro configurações selecionadas no estudo. Ela pode demorar:

```powershell
python -m sagapep --data data/base_uesb.csv --output results/reproduction
```

Para verificar somente a integração do AG, sem métricas de CV e sem produzir ranking
de RMSE, use uma execução curta em uma pasta separada:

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
  combinações publicadas;
- a configuração do AG da monografia, uma demonstração curta ou uma configuração
  personalizada (população, torneio, gerações, tamanho dos peptídeos e taxas);
- número de execuções e semente aleatória.

A opção **todas as combinações** usa AAC, AAL, CKSNAP `k=5` e CKSAAGP `k=1`, mais
suas seis combinações em pares: dez conjuntos de atributos para cada surrogate
selecionado. Valores alternativos de `k` continuam disponíveis na seleção manual.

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
`predicted_score` comparáveis entre o executor interativo e a reprodução completa.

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
| `experiment_ranking.csv` | Ranking consolidado do executor interativo, com RMSE e melhor busca do AG. |
| `ga_runs.csv`, `ga_history.csv`, `ga_candidates.csv` | Sementes, evolução por geração, candidatos sem repetição por configuração e sinalização de extrapolação. |
| `experiment_report.md` ou `scientific_interpretation.md` | Relatório legível da execução. |

### Aviso do MLP

A monografia fixa o MLP em 300 épocas. Por isso, `ConvergenceWarning: Maximum
iterations (300) reached` significa que o otimizador não atingiu seu critério interno
antes desse teto; não é uma exceção nem invalida as previsões. O framework preserva o
parâmetro publicado, não imprime o aviso bruto repetidamente e registra:

- `fit_status` e `convergence_warning` em cada dobra;
- `mlp_max_iter_reached_folds` nos resumos e no relatório final.

Ao reproduzir a monografia, não aumente `max_iter`, pois isso modificaria o protocolo
publicado. Para uma investigação metodológica separada, compare explicitamente uma
nova configuração e reporte-a como variação, não como reprodução direta.

## Interpretação científica

Scores mais negativos são melhores apenas no sentido do docking que gerou a base. Um
ganho previsto pelo surrogate não equivale a ligação física, bloqueio de Spike ou
atividade antiviral. A busca pode explorar erro/extrapolação do modelo; por isso cada
candidato recebe distância ao vizinho mais próximo no espaço de atributos.

`predicted_score` é sempre previsão do surrogate e
`requires_external_docking=true` é deliberado: este repositório não reproduz
PEP-FOLD3, HPEPDOCK, a avaliação por especialistas nem a validação laboratorial. Antes
de priorizar síntese, são necessários docking independente, filtros de toxicidade,
hemólise, solubilidade, estabilidade, imunogenicidade e ensaios experimentais.

O estudo de origem não divulga as sequências candidatas; portanto, o projeto reproduz
o método sobre a base entregue, mas não reivindica reprodução dos peptídeos
confidenciais nem de seus docks externos.
