# SAGAPEP - reprodução computacional auditável

Este repositório transforma os notebooks exploratórios em uma implementação Python
reutilizável do método descrito em `sagapep_monografia.pdf`: **S**urrogate-**A**ssisted
**G**enetic **A**lgorithm for **PEP**tide discovery. O objetivo é reproduzir o
fluxo computacional e deixar explícitos os limites de interpretação científica.

## O que é reproduzido

- Base de 296 pares `sequência -> best_docking_score` em `data/base_uesb.csv`.
- Descritores AAC, AAL, CKSNAP (`k=1` a `5`) e CKSAAGP (`k=1` a `5`), inclusive
  todas as combinações híbridas dois a dois usadas na dissertação.
- Os cinco surrogates avaliados: BR, RF, KNN, SVM e MLP, com os hiperparâmetros
  descritos na seção 4.1.2.
- Validação cruzada repetida 10 x 10 para as Tabelas 2 e 3 e para as Tabelas 8 e 9
  do apêndice (100 configurações no total).
- Quatro configurações de descoberta: BR/AAL, RF/AAC, BR/(AAL+CKSAAGP) e
  RF/(AAC+AAL).
- AG minimizador com população 50, torneio 3, cruzamento de dois pontos,
  mutação por substituição/permutação e reinserção ordenada.

O comando também verifica AAC, AAL, CKSAAGP k=1 e CKSNAP k=1 a 5 contra os CSVs
presentes em `data/processed/`. Ele não altera esses arquivos nem os notebooks.

## Preparação e execução

Crie um ambiente virtual e instale o pacote a partir da raiz do projeto:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e .
python -m unittest discover -s tests -v
python -m sagapep --data data/base_uesb.csv --output results/reproduction
```

### Execução interativa de combinações

Para escolher os surrogates (BR, RF, SVR ou MLP), uma representação ou combinação
de descritores e a configuração do algoritmo genético, execute:

```powershell
python scripts/run_interactive_experiments.py
```

O menu oferece os parâmetros publicados na monografia, uma configuração curta apenas
para demonstração e uma configuração personalizada. A opção "todas as combinações"
executa as quatro representações publicadas (AAC, AAL, CKSNAP k=5 e CKSAAGP k=1)
e as seis combinações híbridas de pares, para cada surrogate escolhido.

Cada execução cria uma pasta nova em `results/interactive/`, grava um manifesto de
configuração e os CSVs de validação cruzada, execuções/histórico do AG, candidatos e
`experiment_ranking.csv` (o relatório consolidado em ordem de RMSE).
No fim, o terminal apresenta as configurações em ordem crescente de **RMSE** (a sigla
correta; às vezes aparece como "RSME" por engano) e os melhores resultados do AG.

A execução completa treina 10.000 modelos (100 configurações x CV 10 x 10) e pode
demorar. Para validar apenas a execução do AG sem a bateria de tabelas, use `--skip-cv`.

Para uma checagem rápida, sem CV e com uma execução curta:

```powershell
python -m sagapep --runs 1 --generations 5 --skip-cv --output results/smoke
```

## Saídas

`results/reproduction/scientific_interpretation.md` é o ponto de partida para a
interpretação. Os CSVs preservam auditoria dos dados, validação de atributos, métricas
de CV das Tabelas 2, 3, 8 e 9, histórico por geração e candidatos por execução.
`predicted_score` é sempre um score do surrogate; `requires_external_docking=true` é
deliberado, pois HPEPDOCK não é reproduzido pelo projeto.

## Como interpretar os resultados

Scores mais negativos são melhores somente no sentido do docking usado na base. Um
ganho previsto pelo AG não equivale a ligação física, bloqueio de Spike ou atividade
antiviral. A busca pode explorar extrapolação/erro do surrogate; por isso os candidatos
recebem distância ao vizinho mais próximo no espaço de atributos. Antes de qualquer
priorização experimental, é necessário docking independente e filtros de segurança,
estabilidade, solubilidade e especificidade, seguidos de validação laboratorial.

O estudo de origem também reporta que as sequências candidatas não foram divulgadas.
Assim, esta execução reproduz o método sobre a base entregue, mas não pode reivindicar
reprodução dos peptídeos confidenciais ou dos respectivos docks externos.
