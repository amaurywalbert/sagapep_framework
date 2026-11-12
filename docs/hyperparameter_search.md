# Treinamento e busca aleatória — candidata 0.11.0

Na candidata 1.0.0, os nomes listados abaixo são **funções lógicas**: os arquivos
físicos são canônicos e localizados por `artifact_path`/manifesto, inclusive
checkpoints desde a primeira escrita. [Convenção e compatibilidade](artifacts_and_preparation.md).
O protocolo de busca desta página permanece o mesmo.

Perfil opt-in `vinicius_random_search`, implementado a partir das seções III-C/D/E
e Tabela II do [manuscrito de Duarte et al.](references/Vinicius_cec_pap458s2.pdf).
O perfil `historical` continua sendo o padrão. Esta entrega não altera o AG,
os operadores, fitness, domínio, lógica do catálogo ou modalidades de seleção.

## Protocolo e diferenças explícitas

| Aspecto | Perfil vinicius_random_search | Perfil histórico preservado |
| --- | --- | --- |
| Partição | Split único 90% desenvolvimento / 10% teste por padrão | test_fraction=0.0 por padrão; opcional |
| CV | 10 folds × 10 repetições no desenvolvimento por padrão | CV existente, sem busca |
| Seleção | Menor média dos RMSE por fold de uma tentativa completa | Métricas da configuração fornecida |
| Busca | 300 s por base × representação × regressor com espaço | Não executada |
| Pré-processamento | StandardScaler em todos os regressores, ajustado por treino do fold | Normalização histórica; scaler ESM-2 |
| Modelo persistido | Mesma pipeline reajustada no desenvolvimento e avaliada uma vez no teste | Ajuste operacional adicional em 100% |
| BR | Defaults sklearn + scaler; busca not_applicable | LegacyFeatureNormalizer para descritores |
| MLP | Adam, ReLU, lote 512, early stopping e paciência 3 | Defaults históricos do framework |

O teste não participa do tuning, escolha de configuração, scaler ou early
stopping. O early stopping do MLP usa somente dados derivados do treino de cada
fold e, no reajuste final, somente desenvolvimento. Exige ao menos duas
observações na validação interna e duas no treino interno: dados insuficientes
produzem estado inválido, sem desabilitar early stopping. A fração interna segue
o default da versão instalada do sklearn. Lote 512 permanece no estimador;
quando o sklearn limita o lote à quantidade de amostras, seu aviso é registrado.

Não há reajuste em 100% neste perfil e não foi adicionada uma operação de refit
integral. O bundle, sequências/alvos de referência e AD correspondem apenas ao
desenvolvimento. A definição/cálculo do AD permanece igual: recebe a matriz bruta
do conjunto efetivamente usado no ajuste. `dataset_fingerprint` identifica a
base fonte para compatibilidade do catálogo; `fit_dataset_fingerprint`,
`fit_row_positions` e `fit_scope=development_only` identificam o subconjunto.
As métricas de teste pertencem ao estimador persistido que não incorporou o teste.

## Tabela II e decisões operacionais

| Regressor | Espaço |
| --- | --- |
| RF | Inteiros log-uniformes: n_estimators 10–100; max_depth 5–50; min_samples_split 2–11; min_samples_leaf 1–11; max_features 1–13. criterion uniforme: squared_error, absolute_error. |
| KNN | n_neighbors inteiro uniforme 1–20, extremos incluídos. |
| SVR (alias SVM) | C real log-uniforme 0.1–50; epsilon real log-uniforme 0.001–1; kernel uniforme poly/rbf/sigmoid. |
| MLP | hidden_layer_sizes uniforme (4,), (16,), (64,), (256,); learning_rate_init log-uniforme 0.0001–0.01; alpha log-uniforme 0.000001–0.01. |
| BR | Sem espaço de busca na publicação; uma avaliação CV dos defaults sklearn, busca not_applicable. |

Para inteiros log-uniformes, a implementação usa a distribuição discreta
**P(k) = (1/k) / soma(1/j)** no suporte inteiro inclusivo. Para reais, amostra
uniformemente no log e aplica exp; categorias têm a mesma probabilidade.
Esse método de discretização é uma **interpretação operacional**.
A amostragem usa reposição: hiperparâmetros repetidos são avaliados novamente,
registrados como tentativas e contabilizados no tempo. A contagem de tentativas
concluídas não deve ser interpretada como número de configurações distintas.

A inspeção do PDF e das fontes do projeto, pesquisas pelo título/SAGAPEP/Duarte
e consulta às [publicações do AINET](https://ainet.facom.ufu.br/publications_eng.html)
e [página do orientador](https://www.facom.ufu.br/~murillo/publications_eng.html)
não localizaram código dos autores para esclarecer discretização, avaliação
interna das tentativas ou timeout. O AINET lista o artigo; essa listagem não
comprova detalhes do algoritmo. A página do orientador teve falha HTTP 502 na
abertura durante esta auditoria. Não se afirma inexistência de código público.

Na ausência de evidência adicional, **cada tentativa usa a mesma CV 10×10
materializada no desenvolvimento**. Não se implementa CV aninhada nem se atribui
essa interpretação aos autores. Restantes parâmetros vêm de estimadores sklearn
novos; não se herdam RF=200 árvores, MLP=tanh/300 épocas ou SVR=poly históricos.
Parâmetros efetivos e versões são persistidos. Overrides de hiperparâmetros
históricos são rejeitados nesse perfil; subconjuntos de modelos/representações
e configurações reduzidas continuam disponíveis.

Parâmetros fora do suporte, tipos errados, max_features acima da dimensão ou KNN
com mais vizinhos que o menor treino de fold são registrados como inválidos;
não são corrigidos ou truncados. SVM e SVR são aliases e não podem duplicar uma
combinação. Falhas de ajuste são distintas de parâmetros inválidos.

## Orçamento flexível e interrupções

Usa relógio monotônico separado para cada combinação, depois da materialização
de todas as matrizes. Não se substituem 300 segundos por número de tentativas.
Orçamento menor é uma execução personalizada.

A política é **flexível entre folds**: verifica o prazo antes do próximo fold;
um fit/predict já iniciado termina. Se faltarem folds, a tentativa é
`interrupted` e seus resultados parciais não concorrem. Se o último fold
terminar após o prazo, a tentativa completa pode concorrer, e o excedente é
registrado. Isso **não é timeout rígido**: um fit nativo longo ou travado pode
ultrapassar o orçamento sem limite superior. Não há sinais POSIX ou processos
abandonados; a mesma política funciona em Windows e Linux.

Estados: running (checkpoint antes do trabalho), completed, invalid, failed e
interrupted (prazo ou usuário). Ctrl+C durante CV preserva evidência parcial e
encerra a grade; combinações já persistidas continuam no catálogo. Checkpoints
JSON e tabelas centrais são substituídos atomicamente. Uma interrupção abrupta
do processo pode deixar o último estado running; não é convertido em completed.
A retomada automática não é implementada: use nova saída e inspecione os
checkpoints existentes. Sem tentativa completa, não há vencedor/fallback nem
bundle artificialmente validado.

Tempos de leitura/extração das matrizes, busca, reajuste e teste são separados.
A preparação medida no módulo inclui consulta a caches, mas não auditoria/limpeza
CSV anterior; `preparation_times.json` explicita esse escopo. Hardware, CPUs
lógicas, bibliotecas BLAS/OpenMP, limites e variáveis de threads são registrados.
Candidatos e folds são sequenciais; `search_threads=1` limita pools numéricos
via threadpoolctl. Parâmetros sklearn não especificados, como n_jobs=None,
seguem a biblioteca. Quantidades de tentativas dependem do ambiente e orçamento.

## Divisões e seeds

`split_and_folds.json` materializa a divisão única, folds locais e posições na
base limpa; `partition_rows.csv` associa posições, sequências, alvos e partições.
Todas as representações, modelos e tentativas da base usam essas divisões.
Com a mesma base limpa/configuração/seeds, execuções separadas reproduzem os
índices, identificados por split_id.

Seeds separadas: split_seed, cv_seed, sampling_seed e estimator_seed; se ausentes
usam seed do treinamento (42 por padrão da implementação, sem atribuição ao artigo).
A seed efetiva da amostragem é derivada de base seed, regressor e representação
pela função estável já existente. Os estimadores de um mesmo fold recebem
(estimator_seed + número do fold) mod 2**32 para todos os candidatos e
representações; o reajuste recebe estimator_seed. Os valores estão nos artefatos.
O relógio altera quantas tentativas completam: a seed reproduz a sequência de
amostras, sem garantir o mesmo vencedor em computadores diferentes.

RMSE, MAE, R² e desvios da CV são métricas de **seleção**, potencialmente otimistas.
Dobras repetidas não são observações independentes e STD não é intervalo de
confiança. Rankings de seleção e métricas do teste são separados. Não misture
protocolos distintos para atribuir diferenças somente à representação.

## CLI, JSON e menu 3

Instalação base: `python -m pip install -e .`.
Para ESM-2: `python -m pip install -e ".[esm2]"`; CPU é padrão.
Primeiro download e caches seguem [ESM-2](esm2.md).

```powershell
# Treinamento reduzido: BR/KNN + AAC, CV 2×1, teste 20%, 2 s de busca KNN
python -m sagapep train --config examples/vinicius_random_search_smoke.json

# Equivalente sem JSON: não inicia AG
python -m sagapep train --data data/base_uesb.csv --training-profile vinicius_random_search --representations AAC --algorithms BR,KNN --cv-splits 2 --cv-repeats 1 --test-fraction 0.2 --search-seconds 2 --output results/tuning_customizado

# Preset completo: 5 representações × 5 regressores, 20 buscas de 300 s e 5 BR
# Comando fornecido para execução posterior autorizada; não executado nesta entrega
python -m sagapep train --config examples/vinicius_random_search.json
```

O preset completo usa AAC, AAL, CKSNAP:5, CKSAAGP:1 e ESM-2 isolados.
`full_paper_preset` identifica grade/configuração, sem alegar reprodução numérica
integral. Alterar grade/CV/teste/orçamento gera `grid_scope=customized`.
Use `--algorithms` e `--representations` para subconjuntos. O default histórico
de representações não muda ao selecionar somente a flag de perfil.

Menu: **3 — Treinar modelos surrogate → base/colunas → regressores →
representações → protocolo 2 — vinicius_random_search → avançados opcionais →
conferir resumo → confirmar**. Avançados permitem CV, teste, orçamento, threads,
seeds e JSON base; não permitem overrides históricos no novo perfil.
O resumo informa base, grade, split, CV, orçamento e número de buscas.
Após terminar, os IDs/métricas ficam disponíveis para decisão posterior do usuário.

UESB já possui CSV de referência. Para LHS ou Random, use dados efetivamente
disponíveis/READY, `--data CAMINHO --dataset-id ID` e `--allow-singletons`
quando necessário. Não se regeneram/alteram dados para obter a contagem do artigo.
Random é extensão do framework; o artigo descreve SAGAPEP e LHS.

## Artefatos e seleção posterior para o AG

Em training_*/: training_configuration.json, split_and_folds.json,
partition_rows.csv, environment.json, preparation_times.json,
training_progress.json, surrogate_cv_summary.csv, surrogate_cv_folds.csv,
surrogate_cv_predictions.csv, surrogate_test_metrics.csv, previsões de teste,
trained_models.csv e training_report.md.

Em searches/<config>/: search_space.json, trial_*.json (métricas, estados e
avisos por fold), trials.csv, search_result.json e selected_model.json.
Configuração, vínculos e hashes usam os manifestos/exportações identificadas
existentes. Cada bundle referencia esses artefatos, split_id, hiperparâmetros,
tempos e escopo do ajuste. Buscas sem conclusão permanecem nos checkpoints,
sem entrada falsa no catálogo.

`ga.py`, `optimization.py`, `domain.py` e `registry.py` permanecem intactos.
O menu 4 mantém suas opções, defaults e critérios. IDs, seleção personalizada,
todos do treinamento compatível e seleção padrão 2+2 continuam sob controle do
usuário. O preset do artigo contém apenas representações individuais: não
satisfaz por si só a exigência histórica de dois híbridos da seleção padrão.
Escolha IDs/todos se desejar; o treinamento não escolhe por você. A regra
experimental “dois ESM + AAL/BR + melhor tradicional” não foi implementada.

```powershell
python -m sagapep models --catalog results/tuning_customizado/models
# Escolha posterior e explícita; use um ID realmente listado:
$model = Read-Host "ID do modelo"
python -m sagapep ga --data data/base_uesb.csv --catalog results/tuning_customizado/models --model-ids "$model" --runs 1 --generations 1 --population-size 4 --tournament-size 2 --output results/compatibilidade_ag
```

## Verificações e limites

```powershell
python -m unittest discover -s tests -p test_random_search.py -v
python -m unittest discover -s tests -v
python scripts/smoke_random_search.py
# Opcional: pesos reais previamente baixados; AAC + ESM-2, cinco regressores
python scripts/smoke_random_search.py --esm2
```

Os scripts usam alvos sintéticos e orçamento de segundos, não são reprodução da
grade integral. A verificação separada do AG escolhe explicitamente BR/AAC e
executa uma geração/população 4, sem alterar seu código ou automatizar seleção.
A suíte inclui CV 10×10 focalizada, relógio controlado, folds incompletos/falhas,
ausência de vencedor, isolamento do teste, scaler por fold, persistência,
catálogo, CLI/JSON e menu. Evidências efetivas em [validation.md](validation.md).

Não foram feitas campanhas completas nas três bases, novo docking, aprendizagem
ativa, meta-aprendizado ou fine-tuning. Não se promete reprodução das métricas do
artigo sem seus dados/splits/seeds/ambiente exatos.
