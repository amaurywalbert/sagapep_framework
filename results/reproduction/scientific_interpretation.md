# Reprodução SAGAPEP: interpretação científica

## Escopo e rastreabilidade

Esta execução reproduz o fluxo computacional da dissertação: descritores de sequência, surrogate supervisionado por scores de docking e busca por AG. Ela **não** reproduz HPEPDOCK/PEP-FOLD3 nem constitui validação biológica; candidatos novos exigem docking externo e ensaio experimental.

- Base: 296 linhas, 295 sequências únicas, comprimento 7-46 (média 15.56).
- Energia observada: média -175.976; melhor score de docking da base -230.308 kcal/mol (valores mais negativos são melhores neste conjunto).
- AG: `{'population_size': 50, 'tournament_size': 3, 'crossover_rate': 1.0, 'mutation_rate': 0.3, 'generations': 50, 'min_peptide_size': 2, 'max_peptide_size': 10}`; 40 execuções em 19805.4 s.

## Integridade da implementação

| descriptor   | source                                  | status   |   max_abs_difference |
|:-------------|:----------------------------------------|:---------|---------------------:|
| AAC          | data\processed\base_uesb_AAC.csv        | ok       |          9.71445e-17 |
| AAL          | data\processed\base_uesb_AAL.csv        | ok       |          0           |
| CKSAAGP_k1   | data\processed\base_uesb_CKSAAGP_k1.csv | ok       |          9.71445e-17 |
| CKSNAP_k1    | data\processed\base_uesb_CKSNAP_k1.csv  | ok       |          1.11022e-16 |
| CKSNAP_k2    | data\processed\base_uesb_CKSNAP_k2.csv  | ok       |          1.66533e-16 |
| CKSNAP_k3    | data\processed\base_uesb_CKSNAP_k3.csv  | ok       |          1.66533e-16 |
| CKSNAP_k4    | data\processed\base_uesb_CKSNAP_k4.csv  | ok       |          1.66533e-16 |
| CKSNAP_k5    | data\processed\base_uesb_CKSNAP_k5.csv  | ok       |          1.66533e-16 |

`ok` significa que as features recalculadas coincidem com as CSVs pré-processadas fornecidas. Essa checagem é importante porque AAL usa contagens brutas; normalizá-lo alteraria o experimento.

## Desempenho do surrogate

A reprodução executa todas as 100 configurações de validação cruzada repetida 10 x 10: Tabela 2 (20), Tabela 3 (30) e os apêndices de `k` para CKSNAP e CKSAAGP (25 cada). Os CSVs por experimento preservam as métricas por dobra e as previsões fora da dobra.

### Tabela 2 - descritores individuais

| model   | AAC            | AAL            | CKSAAGP_k1     | CKSNAP_k5      |
|:--------|:---------------|:---------------|:---------------|:---------------|
| BR      | 15.285 ± 2.395 | 14.559 ± 2.442 | 15.960 ± 2.061 | 13.943 ± 1.841 |
| KNN     | 17.579 ± 2.189 | 18.855 ± 2.563 | 17.842 ± 2.211 | 20.410 ± 2.120 |
| MLP     | 19.414 ± 2.446 | 19.431 ± 2.450 | 19.417 ± 2.445 | 19.395 ± 2.437 |
| RF      | 14.000 ± 1.888 | 16.792 ± 2.318 | 14.257 ± 1.806 | 14.970 ± 2.007 |
| SVM     | 17.353 ± 2.131 | 18.875 ± 2.452 | 17.712 ± 2.145 | 18.620 ± 2.296 |

### Tabela 3 - descritores híbridos

| descriptors          | BR             | KNN            | MLP            | RF             | SVM            |
|:---------------------|:---------------|:---------------|:---------------|:---------------|:---------------|
| AAC+AAL              | 13.849 ± 2.207 | 19.039 ± 2.480 | 19.430 ± 2.450 | 13.943 ± 1.957 | 18.861 ± 2.450 |
| AAC+CKSAAGP_k1       | 14.940 ± 2.275 | 17.578 ± 2.082 | 19.413 ± 2.442 | 13.454 ± 1.880 | 17.330 ± 2.132 |
| AAC+CKSNAP_k5        | 13.866 ± 1.849 | 19.552 ± 2.108 | 19.398 ± 2.439 | 14.273 ± 1.970 | 18.479 ± 2.285 |
| AAL+CKSAAGP_k1       | 13.812 ± 2.252 | 19.049 ± 2.454 | 19.429 ± 2.453 | 14.104 ± 1.805 | 18.859 ± 2.450 |
| AAL+CKSNAP_k5        | 12.578 ± 1.753 | 19.263 ± 2.508 | 19.437 ± 2.451 | 14.938 ± 2.051 | 18.847 ± 2.440 |
| CKSNAP_k5+CKSAAGP_k1 | 13.775 ± 1.811 | 20.180 ± 2.121 | 19.397 ± 2.440 | 14.028 ± 1.966 | 18.534 ± 2.274 |

### Apêndice - CKSNAP por k

| model   | CKSNAP_k1      | CKSNAP_k2      | CKSNAP_k3      | CKSNAP_k4      | CKSNAP_k5      |
|:--------|:---------------|:---------------|:---------------|:---------------|:---------------|
| BR      | 17.557 ± 3.123 | 15.567 ± 2.362 | 15.427 ± 2.235 | 14.519 ± 1.980 | 13.943 ± 1.841 |
| KNN     | 21.475 ± 2.449 | 21.611 ± 2.172 | 21.228 ± 2.178 | 20.788 ± 2.182 | 20.410 ± 2.120 |
| MLP     | 19.380 ± 2.430 | 19.385 ± 2.433 | 19.390 ± 2.435 | 19.393 ± 2.436 | 19.395 ± 2.437 |
| RF      | 16.387 ± 2.154 | 15.438 ± 2.110 | 15.442 ± 2.121 | 15.265 ± 2.001 | 14.970 ± 2.007 |
| SVM     | 18.811 ± 2.211 | 18.577 ± 2.196 | 18.618 ± 2.264 | 18.586 ± 2.287 | 18.620 ± 2.296 |

### Apêndice - CKSAAGP por k

| model   | CKSAAGP_k1     | CKSAAGP_k2     | CKSAAGP_k3     | CKSAAGP_k4     | CKSAAGP_k5     |
|:--------|:---------------|:---------------|:---------------|:---------------|:---------------|
| BR      | 15.960 ± 2.061 | 15.825 ± 2.006 | 15.611 ± 2.021 | 15.421 ± 1.982 | 15.126 ± 1.926 |
| KNN     | 17.842 ± 2.211 | 17.311 ± 2.258 | 17.287 ± 2.268 | 16.914 ± 2.178 | 16.515 ± 2.055 |
| MLP     | 19.417 ± 2.445 | 19.422 ± 2.447 | 19.426 ± 2.448 | 19.428 ± 2.449 | 19.429 ± 2.449 |
| RF      | 14.257 ± 1.806 | 14.369 ± 1.870 | 14.682 ± 1.949 | 14.476 ± 1.938 | 14.731 ± 2.016 |
| SVM     | 17.712 ± 2.145 | 17.091 ± 2.075 | 16.822 ± 2.133 | 16.647 ± 2.154 | 16.513 ± 2.139 |

RMSE mede erro em kcal/mol sob validação cruzada. Um RMSE baixo melhora a triagem, mas não garante que extremos otimizados pelo AG sejam corretos: a busca tende a explorar erros sistemáticos do surrogate.
Para o MLP, `mlp_max_iter_reached_folds` registra as dobras em que o otimizador alcançou as 300 épocas definidas na monografia antes do critério interno de convergência. É uma nota de auditoria, não uma exceção: as previsões seguem disponíveis nos CSVs.

## Resultado da busca (previsões, não docking)

| config         |   mean_best_predicted_score |   std_best_predicted_score |   best_predicted_score |   unique_best_sequences |
|:---------------|----------------------------:|---------------------------:|-----------------------:|------------------------:|
| BR_AAL_CKSAAGP |                    -274.381 |                      9.738 |               -287.324 |                       8 |
| BR_AAL         |                    -263.369 |                      7.828 |               -272.752 |                      10 |
| RF_AAC         |                    -218.915 |                      2.433 |               -221.189 |                      10 |
| RF_AAC_AAL     |                    -217.907 |                      2.982 |               -221.949 |                      10 |

Os valores acima são previsões do modelo treinado em toda a base. Não devem ser comparados diretamente aos valores de referência da dissertação como se fossem uma replicação exata: sementes, versões de scikit-learn e a ausência das sequências confidenciais/publicadas mudam a trajetória do AG.

### Dez candidatos com melhor score previsto

| config         |   run | peptide    |   length |   predicted_score | seen_in_training   |   nearest_feature_distance |   distance_percentile_vs_training |
|:---------------|------:|:-----------|---------:|------------------:|:-------------------|---------------------------:|----------------------------------:|
| BR_AAL_CKSAAGP |     5 | WWWWWWWWWM |       10 |          -287.324 | False              |                    132.462 |                                 1 |
| BR_AAL_CKSAAGP |     5 | WWWWWWWWWM |       10 |          -287.324 | False              |                    132.462 |                                 1 |
| BR_AAL_CKSAAGP |     5 | WWWWWWWWWM |       10 |          -287.324 | False              |                    132.462 |                                 1 |
| BR_AAL_CKSAAGP |     5 | WWWWWWWWWM |       10 |          -287.324 | False              |                    132.462 |                                 1 |
| BR_AAL_CKSAAGP |     5 | WWWWWWWWWM |       10 |          -287.324 | False              |                    132.462 |                                 1 |
| BR_AAL_CKSAAGP |     5 | WWWWWWWWWM |       10 |          -287.324 | False              |                    132.462 |                                 1 |
| BR_AAL_CKSAAGP |     8 | WWWWWWWWWM |       10 |          -287.324 | False              |                    132.462 |                                 1 |
| BR_AAL_CKSAAGP |     8 | WWWWWWWWWM |       10 |          -287.324 | False              |                    132.462 |                                 1 |
| BR_AAL_CKSAAGP |     5 | WWWWWWWWWM |       10 |          -287.324 | False              |                    132.462 |                                 1 |
| BR_AAL_CKSAAGP |     8 | WWWWWWWWWM |       10 |          -287.324 | False              |                    132.462 |                                 1 |

## Leitura científica e limites

1. A otimização minimiza o score previsto porque, no conjunto, valores mais negativos representam melhor energia de interação. Isso é um critério de triagem, não evidência de bloqueio de Spike ou eficácia antiviral.
2. `distance_percentile_vs_training` alto sinaliza que a representação do candidato está distante da vizinhança da base. É uma bandeira de extrapolação; não é uma incerteza calibrada.
3. AAC perde a ordem dos resíduos e AAL/CK capturam apenas relações locais. Logo, sequências diferentes podem ser indistinguíveis para um descritor, e diversidade de sequência não implica diversidade estrutural ou funcional.
4. A base tem apenas 296 exemplos e 1 sequência repetida(s). Para uma avaliação mais conservadora, deduplique sequências antes da CV e reporte um split por grupos/por similaridade de sequência.
5. Antes de priorizar síntese, filtre toxicidade, hemólise, solubilidade, estabilidade/proteases, imunogenicidade e similaridade com peptídeos humanos; em seguida gere conformações, faça docking no sítio ACE2--Spike e valide in vitro. O modelo aqui não avalia esses desfechos.

## Arquivos produzidos

- `data_audit.csv`: consistência da base.
- `descriptor_validation.csv`: equivalência com os descritores pré-processados.
- `single_descriptors_*`, `hybrid_descriptors_*`, `cksnap_k_sweep_*` e `cksaagp_k_sweep_*`: reprodução das Tabelas 2, 3, 8 e 9, com resumos e métricas por dobra.
- `surrogate_cv_summary.csv`, `surrogate_cv_folds.csv` e `surrogate_cv_predictions.csv`: consolidação auditável da avaliação preditiva.
- `ga_runs.csv`, `ga_history.csv` e `ga_candidates.csv`: rastreabilidade completa das buscas e bandeiras de extrapolação.
