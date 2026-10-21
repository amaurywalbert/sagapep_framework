# SAGAPEP Static Baseline — framework modular para avaliação e descoberta de peptídeos

Versão **0.4.0** — suporte nativo a pacotes HPEPDOCK, mantendo a baseline científica
estática. A branch `main` contém a versão principal; a tag `v0.3.0` preserva a
baseline original. Cada entrega posterior recebe uma
nova versão, sem substituir tags ou releases já publicadas. Consulte o
[histórico de versões](CHANGELOG.md) e as [regras de contribuição](CONTRIBUTING.md).

O SAGAPEP transforma sequências e valores-alvo de um CSV em modelos de regressão e
usa modelos persistidos para orientar a busca de novas sequências por algoritmo
genético. Cada etapa pode ser executada separadamente ou no pipeline completo.
O alvo pode ser um score de docking ou outra medida quantitativa, com minimização
ou maximização explícita.

```mermaid
flowchart LR
    CSV[CSV: sequência e alvo observado] --> M1[1. Preparação e descritores]
    M1 --> M2[2. Validação e treinamento]
    M2 --> CAT[Catálogo de modelos finais]
    CAT --> M3[3. AG assistido por surrogate]
    M3 --> R[Rankings, figuras e Scientific Report]
    M1 -. mesmos descritores na inferência .-> M3
    R --> M4[Validação externa independente]
    D[Scores de docking externo já obtidos] --> M4
```

A refatoração conserva os descritores, hiperparâmetros padrão e operadores do
experimento original. A Figura 7 da monografia separa avaliação e descoberta;
aqui a preparação dos dados é um módulo independente dentro desse mesmo fluxo.
A geração de docking molecular continua sendo uma etapa externa ao framework.

## Instalação e testes

Na raiz do projeto, com Python 3.11 de 64 bits:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
python -m unittest discover -s tests -v
```

O pacote também expõe `sagapep` como comando após a instalação. Use uma `.venv`
própria do projeto; não misture binários de versões diferentes do Python.

## Executar os módulos

Todos os comandos abaixo usam a mesma raiz de artefatos, `results/modular`.
As pastas de experimentos recebem data UTC e identificador aleatório. Execuções
anteriores são preservadas; somente atributos idênticos são reutilizados por cache.

**1. Preparação e extração** — sem treinamento:

```powershell
python -m sagapep prepare --data data/base_uesb.csv
python -m sagapep prepare --data examples/alternative_peptides.csv --dataset-id activity_demo --sequence-column sequence --target-column activity --objective maximize --representations "AAC;AAL+CKSAAGP:2"
```

Sem seleção de representações, `prepare` calcula AAC, AAL, CKSNAP:1–5 e
CKSAAGP:1–5 individualmente. `--representations` separa representações com `;`
e concatena descritores com `+`, preservando a ordem informada. A ordem e os nomes
das colunas permanecem iguais aos do projeto original: 20 atributos AAC, 400 AAL,
400 CKSNAP por k e 25 CKSAAGP por k. AAL conta pares adjacentes; os descritores CK
usam o máximo por posição inicial nas Eqs. 11–12, sem substituir a definição por
outras variantes de descritores de nome semelhante.

A validação normaliza maiúsculas e espaços nas extremidades, exclui sequências
inválidas, alvos ausentes/não numéricos/não finitos e duplicatas idênticas. Sequências
com valores-alvo conflitantes interrompem a preparação por padrão. As políticas
`--invalid-policy error` e `--conflict-policy drop` permitem mudar esse comportamento;
`drop` para conflitos exclui todas as observações conflitantes, sem tirar uma média.
Cada alteração/exclusão registra a sequência original e sua linha lógica no CSV em
`validation_log.csv`. O comprimento mínimo aceito é dois resíduos, compatível com
os descritores de pares e os operadores do AG.

**2. Treinamento, avaliação e persistência** — sem AG:

```powershell
python -m sagapep train --data data/base_uesb.csv
python -m sagapep train --config examples/quick.json
python -m sagapep train --algorithms BR,RF,KNN,SVR,MLP --representations "AAC;AAL+CKSAAGP:1" --cv-splits 2 --cv-repeats 1 --test-fraction 0.2
```

`--prepared CAMINHO` carrega uma pasta de dataset produzida pelo módulo 1,
dispensando o CSV original. Alternativamente, `train` prepara e reutiliza os
atributos automaticamente. Hiperparâmetros podem ser informados por algoritmo no
JSON centralizado, como `{"RF":{"n_estimators":50},"KNN":{"n_neighbors":3}}`.
No BR, parâmetros sem prefixo são aplicados ao estimador da Pipeline;
`normalize__...` identifica o transformador. Sementes são configuradas pelo
experimento, sem sobrescrita por hiperparâmetros.

RMSE, desvio padrão amostral entre dobras, MAE e R² são salvos e impressos ao final.
A normalização legada do BR é ajustada apenas no treinamento de cada dobra.
Os demais algoritmos mantêm seu pré-processamento original. Com `test_fraction > 0`,
o teste é reservado antes da CV e suas métricas não participam da seleção.
Depois da avaliação, um novo modelo final é ajustado em toda a base para uso no AG.
Seu artefato contém o estimador, a Pipeline, o domínio de aplicabilidade e os
metadados necessários à inferência. O teste avalia o modelo experimental treinado
apenas no desenvolvimento; não é uma avaliação independente desse ajuste final.

**Consultar e selecionar modelos**:

```powershell
python -m sagapep models
python -m sagapep models --catalog results/quick/models
```

O catálogo mostra ID, algoritmo, dataset, alvo, objetivo, representação, RMSE, STD,
MAE e R². Não é necessário treinar novamente para consultar ou usar um modelo.

**3. AG com modelos já persistidos** — sem treinamento:

```powershell
python -m sagapep ga --data data/base_uesb.csv
python -m sagapep ga --config examples/quick.json --model-ids ID_DO_MODELO --runs 1 --generations 5
python -m sagapep ga --prepared CAMINHO_DO_DATASET --catalog results/quick/models --output results/quick --model-ids ID1,ID2 --runs 1
```

Substitua os IDs pelos exibidos no catálogo. Sem IDs, a seleção padrão exige dois
modelos simples e dois híbridos do mesmo treinamento compatível e usa o menor
RMSE de validação (desempates: STD e nome da configuração). O catálogo escolhe o
treinamento compatível mais recente que satisfaça esses requisitos. O alvo, os
dados auditados, o objetivo, a implementação e a ordem dos atributos devem coincidir.
Modelos incompatíveis geram uma mensagem explicativa; não são substituídos por
modelos de outra base. `--all-trained` executa todos os modelos do treinamento
compatível mais recente, sem exigir o conjunto 2+2.

## Pipeline e interface de terminal

```powershell
# Experimento integral: grade original, CV 10×10, quatro guias e 10 AGs por guia
python -m sagapep pipeline --config examples/original.json

# Integração rápida com avaliação em teste reservado; não é reprodução integral
python -m sagapep pipeline --config examples/quick.json

# Outra base, outras colunas, maximização e todos os cinco algoritmos
python -m sagapep pipeline --config examples/alternative.json

# Menu existente, agora com preparação, treinamento e catálogo
python scripts/run_interactive_experiments.py
# ou
python -m sagapep interactive
```

Sem argumentos, `python -m sagapep` executa o pipeline padrão. O menu permite
selecionar CSV, colunas, objetivo e representações; parâmetros avançados estão na
CLI/JSON. O exemplo alternativo usa **valores sintéticos apenas para demonstração**.
Ele não mede atividade biológica real.

### Opção 4 — AG com catálogo (Unreleased)

Na branch `codex/interactive-validation`, escolha **4 — AG com catálogo**, informe
os dados e o catálogo e consulte a listagem de modelos. Em seguida, há três modos:

1. **Seleção automática (padrão):** mantém os dois melhores simples e os dois
   melhores híbridos, conforme a regra existente do catálogo. Envia `ga` sem
   `--model-ids` e sem `--all-trained`.
2. **Selecionar modelos por ID:** exige pelo menos um ID separado por vírgula,
   remove espaços nas extremidades e repetições, mantendo a ordem. Envia
   `--model-ids`; a CLI conserva as validações de compatibilidade.
3. **Todos os modelos do treinamento compatível:** usa `--all-trained`. O catálogo
   seleciona o treinamento compatível mais recente e todos os seus modelos, sem
   limitar aos quatro melhores e sem misturar automaticamente treinamentos.
   Não significa executar todos os arquivos do catálogo independentemente da
   compatibilidade. Um grupo com 50 modelos elegíveis usa os 50.

O modo 3 mostra catálogo, critério, quantidade efetiva, ID do treinamento e
execuções do AG por modelo (atualmente 10, obtidas da configuração padrão da CLI).
A seleção de prévia chama `ModelCatalog.select(default=False)`, sem duplicar
filtros ou regras de seleção. Após o resumo, confirme em
`Executar AG com todos os modelos selecionados? [S/n]:` ou cancele sem iniciar o AG.

Para verificar a compatibilidade antes da confirmação, o menu prepara/reutiliza o
cache auditado dos dados, sem extrair descritores nem treinar modelos. A CLI recebe
`--prepared` com essa mesma base, além de `--all-trained`, preservando o fingerprint
conferido na prévia. Cancelar não executa o AG; o cache de dados da prévia pode
permanecer disponível. Modelos ausentes/incompatíveis ou artefatos inválidos mantêm
as mensagens do catálogo e permitem escolher novamente o modo de seleção.

Esta melhoria continua **Unreleased**, na mesma branch da opção 6. A versão
permanece 0.4.0; main, tags e releases não são alteradas nesta etapa. Parâmetros,
sementes, operadores, domínio, rankings e validação externa permanecem preservados.

Testes: `python -m unittest discover -s tests -v` — 68 aprovados nesta branch.
Os 8 casos novos de `tests/test_interactive_catalog.py` cobrem os três modos,
entradas inválidas, cancelamento, grupo compatível mais recente com 50 modelos e
equivalência com a CLI, usando mocks para não iniciar AG ou treinamento real.

As opções antigas continuam disponíveis:

```powershell
python -m sagapep --data data/base_uesb.csv --output results/reproduction
python -m sagapep --runs 1 --generations 3 --skip-cv --output results/smoke
```

`--skip-cv` é apenas integração com os quatro guias históricos de smoke. Não produz
métricas de validação nem uma seleção por RMSE; esses modelos são inelegíveis para
a seleção automática padrão. As saídas antigas passam a receber uma subpasta única.

## Configuração e protocolo padrão

Os arquivos em `examples/` são configurações completas ou parciais. Campos omitidos
assumem os padrões abaixo; flags explícitas sobrescrevem o JSON. Caminhos são
relativos ao diretório de execução. `--help` de cada módulo lista suas opções.

| Componente | Padrão e opções |
| --- | --- |
| Dados | `data/base_uesb.csv`; dataset `base_uesb`; colunas `peptide_fasta_sequence`, `best_docking_score`; `minimize`. |
| Modelos | BR, RF, KNN, SVM; MLP disponível por seleção explícita; SVR é alias de SVM. |
| BR | BayesianRidge com centralização e norma L2 legadas em Pipeline; não StandardScaler. |
| RF / KNN / SVM | 200 árvores / 10 vizinhos / kernel polinomial, grau 3, C=1. |
| MLP | Camadas (100,300,500), tanh, 300 épocas; avisos de convergência registrados. |
| Representações elegíveis 2+2 | Simples: AAC, AAL, CKSNAP:5, CKSAAGP:1. Híbridas: seus seis pares. |
| Variações de k | CKSNAP e CKSAAGP de 1 a 5; variantes fora da grade principal são `custom`, disponíveis por IDs explícitos ou `--all-trained`. |
| Grade | Grade principal + varreduras de k; 18 representações únicas × 4 algoritmos = 72 modelos. Configurações que pertencem a duas famílias são avaliadas uma vez e aparecem nas duas tabelas de família. |
| Validação | 10 partições × 10 repetições; seed 42; mesmas partições entre modelos; teste reservado desligado para preservar o protocolo. |
| Seleção | Menor média de RMSE de validação, dois simples + dois híbridos. Nenhum score de teste participa. |
| AG | População 50, torneio 3, 50 gerações, cruzamento 1.0, mutação 0.30, comprimentos 2–10, 10 execuções, seed 42. |
| Elitismo | `null`: reinserção ordenada original dos melhores entre pais e filhos. Inteiro: reserva essa quantidade dos melhores pais, preenche com filhos e, se necessário, pais restantes. |
| Parada | Máximo de gerações; opcionais `patience`, `min_delta`, `target_fitness`. |
| Objetivo | O objetivo salvo com o dataset/modelo governa o AG; não é inferido pelo sinal dos scores. |

O cruzamento permanece de dois pontos; substituição de duas posições e permutação
continuam sendo mutações independentes. As sementes por configuração e execução
preservam a derivação histórica, independente da ordem do menu. IDs e timestamps
mudam entre execuções; trajetórias e previsões com mesmos dados/configuração/seed
são reproduzíveis sob as mesmas versões, com tolerância numérica de ponto flutuante.
A CV exige ao menos duas observações por dobra para calcular R²; bases pequenas
exigem menos partições e KNN pode precisar de menos vizinhos.

## Artefatos e Scientific Report

```text
results/modular/
  datasets/<dataset>_<hash>/
    dataset.json, cleaned_data.csv, validation_log.csv, data_audit.csv
    <dataset>_<descritores>_<hash>.csv + .json
  models/<model_id>/
    metadata.json, model.joblib
  training_<id>/                         # treinamento independente
    training_configuration.json, training_report.md, trained_models.csv
    surrogate_cv_summary.csv, surrogate_cv_folds.csv, surrogate_cv_predictions.csv
    <familia>_summary.csv, <familia>_folds.csv, <config>_test_predictions.csv
    figures/validation_rmse.png, validation_predictions_residuals.png
  pipeline_<id>/ ou optimization_<id>/
    framework_configuration.json         # pipeline
    training/                            # avaliação do pipeline
    experiment.json, configuration_manifest.csv, configuration_details.csv
    selected_surrogates.csv, experiment_ranking.csv, applicability_domain.csv
    ga_runs.csv, ga_history.csv, evolution_statistics.csv
    ga_evaluations.csv, ga_final_populations.csv
    ga_candidates_by_model.csv, ga_candidates.csv, top10_by_model.csv
    top10_by_model/<model_id>.csv
    figures/figura_08_*.png, figura_15_*.png, figura_16_*.png, figura_17_*.png
    figures/figure_manifest.csv
    experiment_report.md, scientific_interpretation.md
```

O pipeline também conserva na raiz os CSVs de avaliação/famílias, `data_audit.csv`
e a comparação com os descritores originais em `descriptor_validation.csv`.
Cada modelo registra ID único, dataset/hash, alvo, objetivo, seed, algoritmo,
hiperparâmetros, nomes e ordem dos atributos, métricas, data e versões. Hashes
validam os dados preparados e os artefatos persistidos. Use apenas arquivos joblib
produzidos em ambiente confiável; o carregamento exige a versão de scikit-learn
registrada no treinamento.

O **Top 10 por modelo** considera todos os candidatos avaliados em todas as gerações
e execuções desse modelo, não somente a população final. Exclui candidatos fora do
domínio e remove somente repetições literais da mesma sequência dentro do modelo.
Sequências distintas, inclusive AAG/GAA em AAC, ocupam linhas próprias mesmo com
atributos ou scores idênticos. `occurrences` e `runs_found` registram recorrências
nos registros avaliados e nas execuções; não contam indivíduos repetidos da população.
Há até dez sequências elegíveis por modelo, com desempate estável por sequência,
sem preenchimento artificial quando faltam candidatos.

O **ranking geral** mantém a regra histórica: retém a melhor previsão elegível por
sequência entre modelos (mínimo ou máximo), sem média ou consenso. Esse critério
favorece previsões extremas e não demonstra concordância entre os surrogates.
`ga_evaluations.csv` conserva os scores brutos, a aptidão penalizada e a aceitação
no domínio, inclusive para candidatos rejeitados. `ga_final_populations.csv`
permite comparar a população final com o histórico completo usado nos rankings.

O Scientific Report inclui identificação, configurações, métricas de validação,
sementes, evolução, diversidade, domínio, tempo, ranking geral, Top 10 por modelo e
as quatro figuras tradicionais. Treinamentos acrescentam comparação de RMSE,
previsões fora da dobra e resíduos. Resultados locais continuam ignorados pelo Git;
dados e matrizes de referência permanecem versionados e não são modificados.

## Interpretação científica e validação

Scores dos candidatos são sempre **previsões de surrogate**, nunca novo docking
real. O alvo observado da base é mostrado separadamente. O domínio de aplicabilidade
preserva o percentil 95 das distâncias entre vizinhos do treino padronizado; fora
dele, a aptidão recebe penalidade no sentido correto e o candidato não entra no
ranking. A distância não é incerteza calibrada nem evidência biológica.

Escolher modelos pela mesma CV usada para compará-los pode produzir estimativas
otimistas. Use teste reservado para investigar generalização após seleção; o
protocolo padrão mantém o original, sem conjunto de teste separado. Previsões de
modelos diferentes e extremos encontrados pelo AG precisam de avaliação externa.
A coluna legada `improvement_vs_best_training_predicted` é somente uma diferença
entre previsão e melhor alvo observado, não um ganho confirmado.

Os testes verificam os oito CSVs de referência disponíveis (AAC, AAL, CKSAAGP:1,
CKSNAP:1–5), os cinco algoritmos, persistência/previsões, separação teste/CV,
transformações por dobra, carregamento sem treino, minimização/maximização,
seleção 2+2, rankings de todo o histórico, preservação de sequências distintas, figuras e repetibilidade.
Não há matrizes históricas CKSAAGP:2–5 para comparação externa; sua extração usa a
mesma Eq. 12. Consulte [a documentação de arquitetura](docs/architecture.md) e
[o registro de validação](docs/validation.md) para detalhes e limites das execuções.
Aprendizagem ativa, meta-aprendizado e atualização online não são implementados.


## Histórico de treinamento e baseline estática

Cada modelo concluído atualiza `trained_models.csv` a partir do `metadata.json`
persistido, na ordem real de treinamento, inclusive em caso de interrupção Python.
O pipeline mantém o arquivo em `training/` e também na raiz da execução, inclusive
quando interrompido. A tabela contém exatamente os 12 campos explicitamente
solicitados, sem arredondar métricas:

```text
model_id,dataset_id,target_column,objective,algorithm,representation,category,rmse_mean,rmse_std,mae_mean,r2_mean,created_at
```

`surrogate_cv_summary.csv` continua ordenado por RMSE para comparação/seleção;
`trained_models.csv` é a projeção cronológica do catálogo, sem um segundo catálogo.
A referência inicial e os resultados determinísticos desta consolidação estão em
[Static Baseline](docs/static_baseline.md).

## Validação externa após o AG

### Acesso pelo menu interativo — Unreleased

Na branch de desenvolvimento `codex/interactive-validation`, execute:

```powershell
python -m sagapep interactive
```

Selecione **6 — Validação externa (HPEPDOCK / CSV)**. As opções 1 a 5 mantêm
numeração e comportamento. Aceite o **modo 1 (padrão)** com Enter e informe apenas
o `.tar.gz` retornado pelo HPEPDOCK. O programa procura em `results` um experimento
com avaliações registradas para todas as sequências exatas do retorno. Se houver
vários, selecione um na lista; nunca é escolhido o mais recente por suposição.
O nome do pacote não determina o modelo. Caminhos com espaços e aspas externas
são aceitos; não é necessário extrair ou converter o pacote.

O protocolo JSON é opcional. Sem ele, o menu avisa que o docking será importado e
auditado, mas métricas dependentes de comparabilidade continuarão indefinidas;
é permitido prosseguir. Nenhuma evidência científica é preenchida automaticamente.

Mapeamento e catálogo são opcionais. Poses esperadas ficam não especificadas quando
o campo é deixado vazio; K mantém 10, relevância fica não especificada e a saída
padrão é `results/external_validations`. O **modo 2 (avançado)** permite indicar
experimento, vários retornos, protocolo e esses parâmetros. Nesse modo, revise o
resumo e confirme com `s`, ou cancele sem executar. Falhas científicas da
CLI continuam visíveis e permitem editar os campos ou encerrar. Ao concluir, são
mostrados a pasta criada e `external_validation_report.md`.

O fluxo usa a mesma CLI e implementação científica, sem solicitar dados de treino,
descritores, regressores ou configuração do AG. A versão do projeto permanece
**0.4.0** nesta branch; essa integração ainda não constitui uma nova release e
não modifica a `main`. Consulte [os detalhes](docs/external_validation.md).

### Execução direta pela CLI

Uso padrão, indicando somente o retorno:

```powershell
python -m sagapep validate-external --files "results/hpepdock/BR_AAL.tar.gz"
```

Use `--search-root OUTRA_RAIZ` para buscar fora de `results`, ou `--experiment`
para escolher explicitamente. Sem protocolo, o relatório apresenta scores de rank 1,
previsões registradas, domínio, sobreposição com o Top 10 e gráficos descritivos
somente de docking. `validation_status=protocol_required` distingue métricas pendentes
de uma importação malsucedida. O CSV de métricas conserva todos os modelos; o
relatório destaca apenas os que têm correspondência.

A [auditoria dos resultados locais](docs/hpepdock_diagnostico_2026-10-21.md) registra
os 50 modelos, 500 execuções do AG, sete pacotes, causas das métricas indefinidas
e evidências dos 76 testes e da preservação dos arquivos originais.

O comando independente importa docking já realizado e compara com as previsões
registradas, sem retreinar, prever novamente, executar docking ou alterar a execução
original. Um CSV mínimo contém `peptide,docking_score` (uma pose de rank 1 por
sequência); para várias poses use `peptide,rank,docking_score`.

Pacotes HPEPDOCK podem ser importados diretamente, sem converter nem descompactar.
O `.out` nativo contém cinco campos sem cabeçalho: ID do peptídeo, rank, nome do
ligante, ITScore e sequência. A sequência explícita é associada exatamente às
avaliações do AG; o nome do pacote não seleciona um surrogate. `hpepdock_all.out`
tem prioridade, `.out` equivalentes são comparados e não duplicados, e arquivos
estruturais ficam registrados como proveniência, sem gerar novos scores.

```powershell
python -m sagapep validate-external --experiment CAMINHO_DO_EXPERIMENTO --files "examples/hpepdock/BR_AAL.tar.gz" --expected-poses 100
# Para habilitar as mesmas métricas, acrescente um protocolo cuja compatibilidade foi verificada:
python -m sagapep validate-external --experiment CAMINHO_DO_EXPERIMENTO --files "examples/hpepdock/BR_AAL.tar.gz" --expected-poses 100 --protocol protocolo_verificado.json
```

O [pacote de referência](examples/hpepdock/README.md) contém 10 sequências e 1.000
poses. A observação principal permanece o score de rank 1, mesmo com inversões
numéricas entre ranks; médias/desvios das outras poses são estatísticas complementares.
Identificar ITScore/HPEPDOCK não comprova equivalência com `best_docking_score`:
o protocolo documentado continua obrigatório para habilitar as métricas comparativas.

```powershell
python -m sagapep validate-external --experiment results/modular/optimization_ID --files docking.csv --output results/external_validations
python -m sagapep validate-external --experiment results/modular/optimization_ID --catalog results/modular/models --files docking_poses.csv --protocol protocolo_verificado.json --expected-poses 100 --k 10 --relevance-threshold -180
```

A primeira forma importa e audita os dados; métricas que exigem comparabilidade
ficam indefinidas até haver declaração documentada do protocolo. O limiar −180 é
apenas um exemplo de definição de relevância, não uma recomendação científica.
Cada validação cria pasta única com CSVs de peptídeos, poses e métricas, relatório,
manifesto com hashes e figuras quando há pelo menos dois pares elegíveis por modelo.
Scores rejeitados pelo domínio ficam identificados no CSV e fora das métricas principais.

Consulte [o contrato de validação externa](docs/external_validation.md) para formatos
seguros de `.out`, `.pdb` e `.tar.gz`, mapeamento, protocolo e definições de métricas.
A referência é rank 1 quando compatível com o alvo original. Scores de docking não
são energia livre experimental; nenhum desses valores comprova atividade biológica.
