# Inventário e auditoria dos experimentos

Data de corte: 26/10/2026. Investigação realizada antes da redação definitiva. Código inspecionado no commit `365686c`; os experimentos mantêm suas versões originais. As referências foram encontradas em `docs/references/`, e não em `docs/referencias/`. Nenhum arquivo original foi renomeado.

## 1. Acervo e critério de inclusão

A campanha científica principal consiste em uma preparação de dados, um treinamento de 50 configurações, uma otimização com os 50 modelos e uma análise externa exploratória. Pastas de auditoria contêm cópias, testes sintéticos, execuções reduzidas e reprocessamentos dos mesmos resultados. Esses registros não constituem novas execuções científicas independentes. O inventário automático de todos os manifestos está em [inventario_registros.csv](tabelas/inventario_registros.csv); todos os 455 CSVs encontrados sob `results/` estão em [inventario_csv.csv](tabelas/inventario_csv.csv). Não foram encontrados notebooks, Parquet ou planilhas Excel no acervo de resultados.

O manifesto [fontes_sha256.csv](evidencias/fontes_sha256.csv) identifica 3.336 arquivos preexistentes em dados, resultados, banco, código e referências. Inclui artefatos ignorados pelo Git: disponibilidade local não equivale a distribuição pública. A reprodução integral desta análise exige esses arquivos, especialmente a campanha em `results/modular/` e a validação externa. As tabelas derivadas são entregues separadamente para permitir inspeção dos resultados mesmo quando o acervo operacional não estiver disponível.

| ID | Unidade experimental e objetivo | Fonte principal | Situação |
|---|---|---|---|
| E0 | Preparar/auditar a base UESB e representações | `data/base_uesb.csv`; `results/modular/datasets/base_uesb_c08a3dbb7c91d04dff3c/` | 295 sequências; preparação preservada |
| E1 | Comparar fidelidade de regressores/descritores | `results/modular/training_20261021T041337_e668d150b849/` | 50 configurações, CV 10×10, sem teste reservado |
| E2 | Avaliar busca evolutiva por surrogate | `results/modular/optimization_20261021T111142_c2f50525ac13/` | 10 sementes por configuração; 500 execuções |
| E3 | Confrontar previsões congeladas e docking posterior | `results/external_validations/external_validation_20261023T230510_ca9bbb5d25e2/` | 483 sequências, 570 associações, protocolo não verificado |
| R1 | Referência publicada | `docs/references/sagapep_cec2024.pdf` | 20 pares de CV; 10 candidatos publicados |
| R2 | Delimitar hipóteses futuras | `docs/references/Proposta_Tese.pdf`, sobretudo pp. 6–9 | Planejamento, não resultado experimental |
| H1 | Contexto histórico | `sagapep_monografia.pdf` | Monografia de Elias de Abreu Domingos da Silva, 2022; não contada como campanha local independente |
| T1 | Verificação de software | `tests/`; `results/*audit*/`; logs | Testes/fixtures/smokes; não comprovam eficácia científica |

Os identificadores internos diferem dos nomes de pasta: E1 usa `training_20261021T041337_a47538dfe01d`; E2 usa `experiment_20261021T111142_cd7e5016d352`. O fingerprint compartilhado é `c08a3dbb7c91d04dff3cbc598b7141533b0d9bce0294a88a733b6608908eb97d`.

## 2. Implementação confirmada e limites

| Componente | Evidência de implementação | Evidência experimental |
|---|---|---|
| Preparação, auditoria, cache | `src/sagapep/data.py` | E0; 295 entradas e saídas, zero exclusões |
| AAC, AAL, CKSNAP, CKSAAGP | `src/sagapep/descriptors.py` | E1/E2; quatro simples e seis combinações de dois |
| BR, RF, KNN, SVR, MLP | `src/sagapep/surrogates.py`, `training.py` | E1: cinco algoritmos × dez representações |
| RF como ensemble interno | `RandomForestRegressor`, 200 árvores | E1; não é combinação de surrogates distintos |
| Catálogo/seleção por CV | `registry.py`, `optimization.py` | E2 executou todos os 50; seleção anterior à busca |
| AG com modelos persistidos | `ga.py`, `optimization.py` | E2; modelo e AD congelados |
| Domínio geométrico | `domain.py`, `optimization.py` | E2/E3; percentil 95 das distâncias de treinamento |
| Docking externo/SQLite | `external_import.py`, `external_validation.py`, `docking_repository.py` | E3; ingestão e análise posteriores à busca |
| Análise exploratória separada | `external_analysis.py`; manifesto E3 | E3; colunas formais permanecem sem elegibilidade |
| Retreinamento online, atualização incremental | Não identificados no ciclo de otimização | Nenhum experimento identificado |
| Seleção dinâmica ou ensemble de surrogates | Não identificados como estratégia online | Ranking pelo menor score entre modelos não constitui ensemble calibrado |
| Meta-aprendizado/few-shot | Previsto na proposta, pp. 6–8 | Não implementado/avaliado no acervo auditado |
| AL/incerteza/aquisição híbrida | Previstas na proposta, pp. 7–8 | Sem ciclo de aquisição, controle aleatório ou curvas por consultas |
| Embeddings, grafos, BO, NSGA-II, multi-alvo | Previstos na proposta | Sem experimentos correspondentes identificados |

Uma infraestrutura incremental de banco não é um surrogate incremental. Exportação de pendências e deduplicação operacional não demonstram aprendizagem ativa. Os arquivos `cksnap_k_sweep_*` e `cksaagp_k_sweep_*` desta campanha contêm, respectivamente, somente k=5 e k=1: o nome da família não comprova uma varredura completa de k.

## 3. E0: base, proveniência e duplicação

O CSV original local possui duas colunas: `peptide_fasta_sequence` e `best_docking_score`. São 295 sequências distintas, de 7 a 46 resíduos; comprimento médio 15,5627; score mínimo −230,308, máximo −126,060, média −176,015803 e DP amostral 19,365092. A auditoria persistida informa 295 entradas, 295 saídas e zero exclusões. A divergência em relação às 296 sequências do artigo, portanto, antecede a limpeza desta execução. Não há evidência que identifique qual observação explica a divergência.

O vínculo histórico com peptídeos salivares e a proteína Spike é descrito em Silva et al. (2024), Seção III-A, p. 3; o CSV local não contém identificadores de receptor, estrutura, sítio, preparação, versão de docking ou histórico de obtenção dos rótulos. A identidade do alvo atual não é confirmada por esse contexto histórico.

Fontes: `dataset.json`, `data_audit.csv`, `validation_log.csv` e `cleaned_data.csv` na pasta E0; os hashes do CSV bruto e dos dados preparados constam do manifesto. [base.json](evidencias/base.json) reproduz a estatística descritiva. Duplicação exata não foi identificada; proximidade entre sequências é auditada em [pares_base_distancia_1.csv](tabelas/pares_base_distancia_1.csv). Proximidade por edição é um diagnóstico textual, não um agrupamento de homologia.

## 4. E1: treinamento e validação

**Objetivo reconstruído:** examinar o efeito do algoritmo e da representação na predição do score de treinamento. A campanha não contém um protocolo de hipóteses pré-registrado.

Representações: AAC (20 atributos), AAL (400), CKSNAP k=5 (400), CKSAAGP k=1 (25), além das seis concatenações de dois descritores. AAL usa contagens; AAC e os descritores CK usam as normalizações definidas no código. Dimensões e valores estão preservados; não foram substituídos por implementações homônimas de outras bibliotecas.

| Modelo | Configuração efetiva principal |
|---|---|
| BR | `LegacyFeatureNormalizer` dentro do pipeline, centralização/norma L2 por coluna; `BayesianRidge` |
| RF | 200 árvores, `n_jobs=1` |
| KNN | 10 vizinhos, pesos uniformes, distância Minkowski p=2 |
| SVR | kernel polinomial, grau 3, C=1, epsilon=0,1, gamma=`scale` |
| MLP | (100,300,500), tanh, Adam, limite de 300 iterações; sem early stopping |

Hiperparâmetros fornecidos pelo usuário: `{}`; parâmetros efetivos completos em `results/modular/models/<model_id>/metadata.json` e `selected_surrogates.csv` de E2. A campanha aplica parâmetros fixos: não foi encontrada busca de hiperparâmetros executada em E1. O artigo original declara grid search, mas não permite reconstruir sua eventual separação entre seleção e avaliação a partir dos dados individuais disponíveis.

O arquivo `training_configuration.json` registra seed 42, `n_splits=10`, `n_repeats=10`, `test_fraction=0.0`; todas as 295 linhas entram no desenvolvimento. `RepeatedKFold` usa as mesmas partições para os modelos. O normalizador de BR é ajustado dentro de cada fold. As sementes dos estimadores da CV são `42 + fold`; as sementes do ajuste final e do AG são derivadas da assinatura da configuração. O ajuste final usa toda a base e é separado dos estimadores que produziram as previsões OOF.

São 5.000 registros de folds e 147.500 previsões OOF: cada sequência aparece dez vezes por configuração, uma por repetição. Os 100 folds não são 100 execuções com bases independentes. O script conferiu a correspondência das linhas, alvos e sequências, a ausência de duplicação em `(modelo,fold,linha)`, as dez previsões por sequência e a reconstrução das partições pelo splitter. Recalculou média/DP de RMSE e conferiu igualdade com o resumo salvo.

Métricas: RMSE, MAE, R² e tempos por fold; avisos de convergência. Não há um conjunto externo supervisionado comum aos 50 modelos. A seleção da melhor representação usa a própria CV reportada, sem avaliação externa aninhada; o desempenho do vencedor pode ser otimista. Não há indício de inclusão direta da linha de teste no ajuste do fold, mas CV aleatória não controla famílias de sequências relacionadas. O ajuste final em toda a base não invalida a CV já produzida e tampouco cria um teste adicional.

Fontes individuais/agregadas: `surrogate_cv_folds.csv`, `surrogate_cv_predictions.csv`, `surrogate_cv_summary.csv`, `trained_models.csv`, `training_report.md`. Melhores configurações, métricas por comprimento e referência da média do treinamento estão em [tabela_1_cv.csv](tabelas/tabela_1_cv.csv), [cv_comprimento.csv](tabelas/cv_comprimento.csv) e [baseline_media_treino.csv](tabelas/baseline_media_treino.csv). Essa referência adicional é calculada a partir dos rótulos dos folds, sem treinar um novo surrogate.

## 5. E2: otimização

**Objetivo reconstruído:** verificar busca e estabilidade condicional aos surrogates estáticos. Os 50 modelos de E1 foram ajustados e persistidos; cada um orientou dez execuções com sementes distintas. São 500 sementes distintas no conjunto, registradas em `ga_runs.csv` e [sementes_ag.csv](tabelas/sementes_ag.csv). O índice run não estabelece pareamento entre modelos: a semente depende da configuração.

Parâmetros efetivos: população 50, torneio 3, crossover 1,0, mutação 0,30, 50 gerações, comprimentos 2–10, minimização. `elitism`, `patience` e `target_fitness` são nulos; a reinserção padrão seleciona os melhores entre pais e filhos. Há dois operadores de mutação independentes, substituição e permutação. O AD é ajustado antes da busca e usa distância ao vizinho mais próximo em atributos padronizados; fora do domínio, o fitness recebe −21,812 nesta base, preservando a previsão bruta em campo separado.

Resultados individuais: 500 linhas em `ga_runs.csv`, 25.500 em `ga_history.csv` (gerações 0–50), 25.000 indivíduos nas populações finais. `ga_evaluations.csv` registra 799.308 pares sequência/execução/modelo, incluindo repetições entre execuções. O cache compartilhado por modelo registra 792.307 pares modelo/sequência efetivamente distintos; 606.362 são aceitos pelo AD. Nenhuma dessas contagens é orçamento de docking.

Os dez selecionados por modelo são os melhores candidatos elegíveis reunidos nas dez execuções, com unicidade por sequência. Não equivalem a um vencedor por execução como na Tabela II original. São 500 pares modelo/sequência e 480 sequências únicas. O ranking global toma a menor previsão elegível entre modelos para cada sequência; não calcula média de modelos nem calibra seus erros.

Fontes: `experiment.json`, `selected_surrogates.csv`, `configuration_details.csv`, `ga_runs.csv`, `ga_history.csv`, `ga_evaluations.csv`, `ga_final_populations.csv`, `applicability_domain.csv`, `top10_by_model.csv`, `experiment_ranking.csv`. Os ICs em [tabela_3_ag.csv](tabelas/tabela_3_ag.csv) usam distribuição t, n=10 e 9 graus de liberdade; são condicionais ao modelo/base fixos e não controlam a seleção entre 50 configurações. Não foram usados para testes de superioridade entre métodos.

## 6. E3: validação externa e réplicas

O manifesto da validação registra modo `exploratory`, método HPEPDOCK, ITScore, campanha `sagapep_original`, status `UNVERIFIED`. O snapshot do protocolo informa `target_name=unknown`. Não documenta identidade estrutural do receptor e sítio compatíveis com o treinamento. Há **zero pares formalmente comparáveis**; os erros numéricos são exploratórios.

O snapshot seleciona 483 avaliações de sequências únicas, oriundas de 54 jobs, com 48.277 poses. São 482 avaliações de 100 poses e uma de 77 poses, para `GSP`, ranks 1–77. O parâmetro `expected_poses` está nulo no manifesto, portanto o acervo não demonstra que todos os jobs precisariam ter exatamente 100 poses. A diferença é registrada sem imputar 23 scores nem descartar a avaliação que possui rank 1. O script verificou igualdade entre o score de rank 1 e o score externo associado a cada sequência.

São 570 pares modelo/sequência associados: 500 pertencem ao Top 10 salvo e 70 são associações adicionais, incluindo nove rejeitadas pelo AD. Os conjuntos por modelo variam de 10 a 17 pares e não formam um teste comum. Além das 480 sequências únicas do Top 10, há `PFVHYFMPY`, `FPGGYR` e `RFRYGPYGY`. A associação exata dessas sequências à busca explica o aproveitamento entre modelos; não é uma nova avaliação de cada par. Todas as 500 posições dos Top 10 possuem docking associado; isso é cobertura do conjunto salvo, não independência nem validação protocolar.

O banco vivo, aberto somente em leitura, contém 510 peptídeos, 55 jobs, 530 avaliações e 52.977 poses, com `PRAGMA integrity_check=ok`. Avaliações adicionais e referências selecionadas não devem ser somadas às 483 como réplicas independentes do manuscrito. A análise usa o snapshot congelado para os resultados científicos. Os arquivos `BR_AAL.tar.gz` e os pacotes identificados por modelo pertencem ao mesmo acervo; reimportações, backups e gráficos não aumentam n.

A sequência `RFGYGYGPY` existe no treinamento (−230,308) e no acervo externo (−222,372), diferença externa menos treinamento de +7,936. É uma observação sobre discrepância entre acervos, insuficiente para identificar sua causa ou estimar variabilidade do oráculo. Também impede tratar todo candidato externo como sequência nova.

Fontes: `external_validation.json`, `external_validation_peptides.csv`, `external_validation_poses.csv`, `external_validation_jobs.csv`, `external_validation_metrics.csv`, `external_validation_top10_metrics.csv`; `database_snapshot/selection.json`, `manifest.json`, `validation_protocol.json`; pacotes em `results/hpepdock/`; `storage/docking_registry.sqlite`. O script verificou os hashes internos do snapshot e recalculou RMSE, MAE, viés e R² dos dois conjuntos contra as colunas `exploratory_*` persistidas. Não converteu métricas exploratórias em formais.

## 7. Ambiente, custos e evidências ausentes

E0–E2 registram Python 3.11.9, NumPy 2.4.1, pandas 3.0.0, scikit-learn 1.8.0 e SAGAPEP 0.5.0. E3 registra SAGAPEP 0.7.0, com as mesmas versões das bibliotecas. A versão atual da documentação não muda a versão histórica de execução. Não houve carregamento dos bundles joblib nesta análise.

O relatório de treinamento registra 10.599,30 s de duração global. A soma dos tempos dos 5.000 folds é 10.474,164 s, incluindo ajuste, previsão e cálculo de métricas dentro de cada fold. O AG registra 533,693 s globais em `experiment.json`. Não há medição separada de inferência, retreinamento, docking, fila ou tempo integral de descoberta. Não há curva cronológica confiável de melhor docking por consulta, nem atribuição de todos os custos por método. As hipóteses adaptativas e de eficiência de AL permanecem sem dados adequados.

## 8. Reprodução e preservação

Executar `python analises/resultados_discussao/scripts/analisar.py` na raiz, com o ambiente científico disponível. O script só lê fontes e escreve dentro desta análise; não chama treinamento, otimização, inferência dos bundles ou docking. A extração/conferência das referências está documentada em [README.md](README.md). A auditoria final, inclusive a exceção estrita para os literais de versão exigidos pelo repositório, é registrada em [preservacao.json](evidencias/preservacao.json). Resultados auxiliares de testes desta entrega ficam separados do acervo científico.
