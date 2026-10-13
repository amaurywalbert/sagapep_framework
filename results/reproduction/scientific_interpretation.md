# Reprodução SAGAPEP: interpretação científica

## Escopo e rastreabilidade

Esta execução reproduz o fluxo computacional da dissertação: descritores de sequência, surrogate supervisionado por scores de docking e busca por AG. Ela **não** reproduz HPEPDOCK/PEP-FOLD3 nem constitui validação biológica; candidatos novos exigem docking externo e ensaio experimental.

- Base: 296 linhas, 295 sequências únicas, comprimento 7-46 (média 15.56).
- Energia observada: média -175.976; melhor score de docking da base -230.308 kcal/mol (valores mais negativos são melhores neste conjunto).
- AG: `{'population_size': 50, 'tournament_size': 3, 'crossover_rate': 1.0, 'mutation_rate': 0.3, 'generations': 50, 'min_peptide_size': 2, 'max_peptide_size': 10}`; 40 execuções em 19279.5 s.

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
| KNN     | 16.764 ± 2.066 | 19.689 ± 2.509 | 16.530 ± 2.424 | 17.866 ± 2.447 |
| MLP     | 19.414 ± 2.446 | 19.431 ± 2.450 | 19.417 ± 2.445 | 19.395 ± 2.437 |
| RF      | 14.000 ± 1.888 | 16.792 ± 2.318 | 14.257 ± 1.806 | 14.970 ± 2.007 |
| SVM     | 17.744 ± 2.126 | 19.107 ± 2.319 | 17.798 ± 2.232 | 18.988 ± 2.259 |

### Tabela 3 - descritores híbridos

| descriptors          | BR             | KNN            | MLP            | RF             | SVM            |
|:---------------------|:---------------|:---------------|:---------------|:---------------|:---------------|
| AAC+AAL              | 13.849 ± 2.207 | 19.556 ± 2.495 | 19.430 ± 2.450 | 13.943 ± 1.957 | 19.096 ± 2.314 |
| AAC+CKSAAGP_k1       | 14.940 ± 2.275 | 16.101 ± 2.186 | 19.413 ± 2.442 | 13.454 ± 1.880 | 17.891 ± 2.193 |
| AAC+CKSNAP_k5        | 13.866 ± 1.849 | 17.955 ± 2.372 | 19.398 ± 2.439 | 14.273 ± 1.970 | 18.964 ± 2.251 |
| AAL+CKSAAGP_k1       | 13.812 ± 2.252 | 19.696 ± 2.481 | 19.429 ± 2.453 | 14.104 ± 1.805 | 19.092 ± 2.310 |
| AAL+CKSNAP_k5        | 12.578 ± 1.753 | 19.225 ± 2.571 | 19.437 ± 2.451 | 14.938 ± 2.051 | 19.110 ± 2.296 |
| CKSNAP_k5+CKSAAGP_k1 | 13.775 ± 1.811 | 18.009 ± 2.389 | 19.397 ± 2.440 | 14.028 ± 1.966 | 18.961 ± 2.246 |

### Apêndice - CKSNAP por k

| model   | CKSNAP_k1      | CKSNAP_k2      | CKSNAP_k3      | CKSNAP_k4      | CKSNAP_k5      |
|:--------|:---------------|:---------------|:---------------|:---------------|:---------------|
| BR      | 17.557 ± 3.123 | 15.567 ± 2.362 | 15.427 ± 2.235 | 14.519 ± 1.980 | 13.943 ± 1.841 |
| KNN     | 19.024 ± 2.239 | 18.360 ± 2.127 | 18.340 ± 2.374 | 18.186 ± 2.372 | 17.866 ± 2.447 |
| MLP     | 19.380 ± 2.430 | 19.385 ± 2.433 | 19.390 ± 2.435 | 19.393 ± 2.436 | 19.395 ± 2.437 |
| RF      | 16.387 ± 2.154 | 15.438 ± 2.110 | 15.442 ± 2.121 | 15.265 ± 2.001 | 14.970 ± 2.007 |
| SVM     | 19.144 ± 2.318 | 19.080 ± 2.351 | 19.020 ± 2.252 | 19.005 ± 2.243 | 18.988 ± 2.259 |

### Apêndice - CKSAAGP por k

| model   | CKSAAGP_k1     | CKSAAGP_k2     | CKSAAGP_k3     | CKSAAGP_k4     | CKSAAGP_k5     |
|:--------|:---------------|:---------------|:---------------|:---------------|:---------------|
| BR      | 15.960 ± 2.061 | 15.825 ± 2.006 | 15.611 ± 2.021 | 15.421 ± 1.982 | 15.126 ± 1.926 |
| KNN     | 16.530 ± 2.424 | 16.395 ± 2.107 | 16.483 ± 2.111 | 16.397 ± 2.166 | 16.130 ± 2.095 |
| MLP     | 19.417 ± 2.445 | 19.422 ± 2.447 | 19.426 ± 2.448 | 19.428 ± 2.449 | 19.429 ± 2.449 |
| RF      | 14.257 ± 1.806 | 14.369 ± 1.870 | 14.682 ± 1.949 | 14.476 ± 1.938 | 14.731 ± 2.016 |
| SVM     | 17.798 ± 2.232 | 17.741 ± 2.259 | 17.660 ± 2.256 | 17.369 ± 2.210 | 17.242 ± 2.204 |

RMSE mede erro em kcal/mol sob validação cruzada. Um RMSE baixo melhora a triagem, mas não garante que extremos otimizados pelo AG sejam corretos: a busca tende a explorar erros sistemáticos do surrogate.

## Resultado da busca (previsões, não docking)

| config         |   mean_best_predicted_score |   std_best_predicted_score |   best_predicted_score |   unique_best_sequences |
|:---------------|----------------------------:|---------------------------:|-----------------------:|------------------------:|
| BR_AAL_CKSAAGP |                    -274.381 |                      9.738 |               -287.324 |                       8 |
| BR_AAL         |                    -263.717 |                      7.443 |               -272.751 |                      10 |
| RF_AAC         |                    -218.969 |                      2.367 |               -221.189 |                      10 |
| RF_AAC_AAL     |                    -218.703 |                      2.272 |               -220.989 |                      10 |

Os valores acima são previsões do modelo treinado em toda a base. Não devem ser comparados diretamente aos valores de referência da dissertação como se fossem uma replicação exata: sementes, versões de scikit-learn e a ausência das sequências confidenciais/publicadas mudam a trajetória do AG.

### Dez candidatos com melhor score previsto

| config         |   run | peptide    |   length |   predicted_score | seen_in_training   |   nearest_feature_distance |   distance_percentile_vs_training |
|:---------------|------:|:-----------|---------:|------------------:|:-------------------|---------------------------:|----------------------------------:|
| BR_AAL_CKSAAGP |     8 | WWWWWWWWWM |       10 |          -287.324 | False              |                    132.462 |                                 1 |
| BR_AAL_CKSAAGP |     8 | WWWWWWWWWM |       10 |          -287.324 | False              |                    132.462 |                                 1 |
| BR_AAL_CKSAAGP |     8 | WWWWWWWWWM |       10 |          -287.324 | False              |                    132.462 |                                 1 |
| BR_AAL_CKSAAGP |     8 | WWWWWWWWWM |       10 |          -287.324 | False              |                    132.462 |                                 1 |
| BR_AAL_CKSAAGP |     8 | WWWWWWWWWM |       10 |          -287.324 | False              |                    132.462 |                                 1 |
| BR_AAL_CKSAAGP |     8 | WWWWWWWWWM |       10 |          -287.324 | False              |                    132.462 |                                 1 |
| BR_AAL_CKSAAGP |     5 | WWWWWWWWWM |       10 |          -287.324 | False              |                    132.462 |                                 1 |
| BR_AAL_CKSAAGP |     5 | WWWWWWWWWM |       10 |          -287.324 | False              |                    132.462 |                                 1 |
| BR_AAL_CKSAAGP |     8 | WWWWWWWWWM |       10 |          -287.324 | False              |                    132.462 |                                 1 |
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
