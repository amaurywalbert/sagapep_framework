# Rastreabilidade das afirmações e objetos científicos

Todos os caminhos abaixo são relativos à raiz do repositório, exceto os links internos desta análise. O manifesto [fontes_sha256.csv](evidencias/fontes_sha256.csv) identifica as fontes por hash e tamanho; nomes de pasta não são usados como prova de independência. O script [analisar.py](scripts/analisar.py) não chama o framework para treinar, predizer novos casos ou executar docking.

Abreviações de caminho:

| Símbolo | Caminho |
|---|---|
| D | `results/modular/datasets/base_uesb_c08a3dbb7c91d04dff3c/` |
| T | `results/modular/training_20261021T041337_e668d150b849/` |
| G | `results/modular/optimization_20261021T111142_c2f50525ac13/` |
| E | `results/external_validations/external_validation_20261023T230510_ca9bbb5d25e2/` |
| P | `docs/references/sagapep_cec2024.pdf` |

## 1. Afirmações quantitativas do manuscrito

| ID | Afirmação/objeto | Fonte e seleção | Cálculo reproduzível/saída |
|---|---|---|---|
| Q01 | 295 sequências, 7–46, média −176,016, extremos −230,308/−126,060 | `data/base_uesb.csv`: ambas as colunas; D/`data_audit.csv`; D/`dataset.json` | `base.json`: n, min/max_length, target_mean/min/max |
| Q02 | Zero exclusões/duplicatas; 14 pares com uma edição | D/`data_audit.csv`, `validation_log.csv`; CSV bruto | `base.json`; `pares_base_distancia_1.csv`; Levenshtein sobre todos os pares de diferença de comprimento ≤1 |
| Q03 | 50 configurações, 4 simples +6 híbridas, 5 modelos; 800/45/400/20 atributos | T/`training_configuration.json`; T/`surrogate_cv_summary.csv`: model, descriptors, features | `tabela_1_cv.csv`; agrupamentos por algoritmo/representação |
| Q04 | 10×10 CV, seed42, sem teste reservado | T/`training_configuration.json`: config, development_rows, test_rows | Verificação de `RepeatedKFold`; `cv_repeticoes.csv` |
| Q05 | 5.000 folds, 147.500 previsões; dez por sequência/modelo | T/`surrogate_cv_folds.csv`, `surrogate_cv_predictions.csv`: fold,row,model_id | Asserções de cardinalidade, unicidade e repetição em `analisar.py` |
| Q06 | Todos os valores da Tabela 1/heatmap | T/`surrogate_cv_summary.csv`: rmse_mean/std,mae_mean,r2_mean,features | `tabela_1_cv.csv`; médias/DP conferidos contra os folds |
| Q07 | Redução interna 9,89% | BR_AAL_CKSNAP_k5 vs BR_CKSNAP_k5 em T/`surrogate_cv_summary.csv` | `resumo.json`: cv_relative_reduction = 1−12,541354228162572/13,917635627627613 |
| Q08 | RMSE da média do treinamento 19,289 | CSV bruto; partições reconstruídas do protocolo T | `baseline_media_treino.csv`; média do y de treino usada nos respectivos testes; depois média dos RMSEs |
| Q09 | 1.000 folds MLP no limite | T/`surrogate_cv_summary.csv`: mlp_max_iter_reached_folds; T/`surrogate_cv_folds.csv`: fit_status | `convergencia_treinamento.csv`; `resumo.json`: cv_mlp_warnings |
| Q10 | Grupos de 61/174/60; RMSE13,549/11,381/15,078; vieses−5,691/−0,878/+5,733 | T/`surrogate_cv_predictions.csv`: sequence,observed,predicted,config=BR_AAL_CKSNAP_k5 | `cv_comprimento.csv`; 7–10/11–20/21–46; RMSE agrupado, viés previsto−observado |
| Q11 | Artigo: 296, 7–46, extremos | P, Seção III-A, p. 3 | Valores publicados; não recalculados a partir da base local |
| Q12 | Artigo: média −175,975 | P, Seção V, p. 7 | Valor agregado publicado; rótulos individuais indisponíveis |
| Q13 | 20 médias/DP da Tabela I | P, Seção IV-A, Tabela I, p. 6 | Transcrição conferida visualmente: `sagapep_tabela_I.csv`; comparações em `tabela_1_cv.csv` |
| Q14 | Artigo: 10 execuções, população50, 50gerações, torneio3, crossover1, mutação0,3, max10 | P, Seção IV-B, p. 6; mínimo2 na III-B, p. 5 | Conferência textual/visual; matriz comparativa |
| Q15 | Dez pares da Tabela II e sinais ausentes na média | P, Tabela II, p. 7; Seção V confirma média observada negativa | Transcrição fixa no script; `tabela_2_sagapep.csv`; não houve correção do PDF |
| Q16 | Média prevista −265,3248; observada −242,0963; oito melhores que −230,308; mínimo−272,136 | Q15 | `sagapep_recalculado.json`; média aritmética e contagem observed<−230,308 |
| Q17 | MAE25,2077; MSE930,4804529; RMSE30,50377768; viés−23,2285; R²−2,558169 | Q15 | Função `metrics`; `sagapep_recalculado.json`; erro e=previsto−observado |
| Q18 | Spearman−0,236364; Kendall−0,155556; Top3 sem interseção | Q15 | SciPy spearmanr/kendalltau; ordenação crescente; `sagapep_recalculado.json` |
| Q19 | Pep4: previsão mínima, quarto docking; perda24,249; Pep10: erro56,420 | Q15, linhas Pep4/Pep10 | `tabela_2_sagapep.csv`; −247,887−(−272,136); abs(−267,173+210,753) |
| Q20 | 500execuções/seeds, 25.500histórias, 25.000indivíduos finais | G/`ga_runs.csv`, `ga_history.csv`, `ga_final_populations.csv` | Cardinalidades; `sementes_ag.csv`; `tabela_3_ag.csv` |
| Q21 | Médias/DP/IC95% e unicidade da Tabela3 | G/`ga_runs.csv`: predicted_score; G/`ga_history.csv`: generation=50,unique_sequences | `tabela_3_ag.csv`; IC = média ± t(0,975;9)×s/√10 |
| Q22 | Inicial/final −191,276/−243,469 e −201,883/−253,933 | G/`ga_history.csv`, configurações BR_AAL_CKSNAP_k5/BR_CKSNAP_k5, generation0/50 | `tabela_3_ag.csv`: initial_mean,mean; Figura5 |
| Q23 | Última melhoria39,1/41,3; RF_AAC4 sem melhora após20 | G/`ga_history.csv`: best_fitness,generation,run | `tabela_3_ag.csv`: last_improvement_mean,no_improvement_after20; diferença absoluta >1e−9 |
| Q24 | 500pares Top10, 480sequências, 43posições <7; MLP_CKSAAGP tripeptídeos | G/`top10_by_model.csv`: model_id,peptide,length | `resumo.json`; `diversidade_top10.csv` |
| Q25 | Distância mínima mediana6; uma sequência conhecida; distâncias entre candidatos | E/`external_validation_peptides.csv`; CSV bruto; G/`top10_by_model.csv` | `distancia_treinamento.csv`, `diversidade_top10.csv`; edição sem alinhamento estrutural |
| Q26 | 483sequências, 54jobs, 48.277poses; 482×100 e 1×77 | E/`external_validation_poses.csv`: peptide,evaluation_id,job_id,rank | `poses_por_avaliacao.csv`; `resumo.json`; GSP ranks1–77 |
| Q27 | 570associações, 500 Top10, 70extras, 9foraAD, n10–17 | E/`external_validation_peptides.csv`: model_id,peptide,is_top10_candidate,within_applicability_domain | `tabela_4_externa.csv`: evaluation_set=all_associated/top10; `sensibilidade_dominio.csv` |
| Q28 | Zero comparáveis; alvo unknown/UNVERIFIED | E/`external_validation.json`: counts,protocol; E/`database_snapshot/selection.json`: protocol; CSV de pares: comparison_eligible | Asserção de zero elegíveis; `external_validation_metrics.csv`: n=0 e validation_status=protocol_required |
| Q29 | Métricas exploratórias completas e Tabela4 | E/`external_validation_peptides.csv` juntado a G/`top10_by_model.csv` por model_id+peptide | `tabela_4_externa.csv`; igualdade com E/`external_validation_metrics.csv` e `external_validation_top10_metrics.csv` para RMSE,MAE,viés,R² |
| Q30 | Nove modelos com previsão constante; extremos RMSE6,296/86,608 | G/`top10_by_model.csv`; Q29 | `diversidade_top10.csv`: n_distinct_predictions (arredondamento a9decimais); `resumo.json` |
| Q31 | MLP_CKSAAGP previsão média−173,334, docking−87,396, viés−85,939 | E/`external_validation_top10_metrics.csv`: config=MLP_CKSAAGP_k1, exploratory_predicted_mean/observed_mean/bias | `tabela_4_externa.csv`; média prevista = observada + viés |
| Q32 | Dez menores scores, sequências/novidade e previsão FYRFYYYRYG−248,453 | E/`external_validation_peptides.csv`; unicidade por peptide; CSV bruto | `tabela_5_candidatos.csv`; menor score =−274,111; `associated_configs` registra fontes |
| Q33 | Média externa483 =−198,935536 | E/`external_validation_peptides.csv`, uma linha por sequência | `resumo.json`: external_score_mean; sem ponderar por modelos associados |
| Q34 | RFGYGYGPY: −230,308/−222,372; diferença+7,936 | CSV bruto e E/`external_validation_peptides.csv` | `controle_sequencia_compartilhada.csv` |
| Q35 | CV10.474,164s, MLP8.810,296s, RF1.599,276s | T/`surrogate_cv_folds.csv`: seconds,model | `tempos_cv.csv`; soma sem atribuir unidade de tempo ao docking |
| Q36 | Treinamento global10.599,30s; AG533,693s | T/`training_report.md`, sumário; G/`experiment.json`: elapsed_seconds | Registro medido original; sem estimar tempo de docking |
| Q37 | 799.308avaliações em cache/run; 792.307pares distintos/modelo; 606.362aceitos | G/`ga_runs.csv`: cached_evaluations; G/`applicability_domain.csv`: evaluated_by_ga,accepted_by_domain | `resumo.json`, `dominio.csv`; não equivale a consultas reais |
| Q38 | Banco: 510peptídeos,55jobs,530avaliações,52.977poses | `storage/docking_registry.sqlite`, aberto URI mode=ro | `sqlite_somente_leitura.json`; counts por tabela, integrity_check=ok |
| Q39 | Versões históricas e três literais da candidata | T/`training_configuration.json`; G/`experiment.json`; E/`external_validation.json`; `pyproject.toml`, `cli.py`, `artifacts.py` | `ambiente_analise.json`; manifesto de versão; não se reescrevem versões históricas |

## 2. Fórmulas, dependência e critérios

Para cada conjunto, `e_i = previsão_i − observação_i`; MAE = média de `abs(e)`; MSE = média de `e²`; RMSE = raiz de MSE; viés = média de `e`; R² = `1 − soma(e²)/soma((y−média(y))²)`. O DP entre folds é amostral, ddof=1. O RMSE agrupado de todas as previsões OOF não é a média dos RMSEs dos folds, e a média por sequência usada na figura OOF não altera a definição das métricas da tabela.

Os cálculos de ranking ordenam scores crescentemente. Constância numérica para correlações usa amplitude <1e−9; a contagem de previsões distintas arredonda a nove casas. Spearman/Kendall são deixados indefinidos em conjuntos constantes. Não se estimam valores de p, precisão com relevância não definida ou intervalos por bootstrap de candidatos dependentes. O IC t do AG pressupõe execuções condicionalmente independentes e distribuição aproximadamente normal da média; com dez sementes, tem alcance limitado e não sustenta testes múltiplos entre 50 métodos.

## 3. Objetos e fontes das figuras

| Objeto | Dados e transformação | Limite interpretativo |
|---|---|---|
| Figura1 | T/`surrogate_cv_summary.csv`, matriz modelo×descritor de rmse_mean | Médias de folds correlacionados |
| Figura2 | T/`surrogate_cv_predictions.csv`, média das dez previsões por row e modelo | 295 pontos/modelo; não novo ajuste |
| Figura3 | Mesma fonte OOF, resíduos médios por row e comprimento | Não 2.950 amostras independentes |
| Figura4 | P/TabelaII, pares transcritos e erros | Sem sequências/descritores publicados dos candidatos |
| Figura5 | G/`ga_history.csv`, média/DP por generation; unique_sequences | Predição/fitness, não score validado por geração |
| Figura6 | G/`ga_runs.csv`, dez predicted_score por configuração | Mesmo treinamento e sementes diferentes entre configurações |
| Figura7 | G/Top10 + E/pares, união model_id/peptide | Comparação exploratória em conjuntos diferentes |
| Tabela6 | Inspeção dos módulos/campanhas e Q01–Q39 | Síntese interpretativa; não inventa métricas ausentes |

As figuras são geradas pelo mesmo script e entregues em PNG e SVG. A correspondência com a numeração do manuscrito é mantida nos nomes de arquivo. As Figuras 4 e 5 **do artigo original** são apenas discutidas como evidência publicada; não foram digitalizadas nem reutilizadas como dados locais.

## 4. Interpretações e ausências

As explicações sobre *optimizer's curse*, exploração do surrogate, extrapolação, efeitos da representação e mudanças de distribuição são hipóteses interpretativas apoiadas pelos contrastes descritos, não mecanismos causalmente comprovados. A ausência de AL, meta-aprendizado, atualização de modelos e múltiplas tarefas resulta da inspeção dos módulos e das configurações, em contraste com as etapas previstas em `docs/references/Proposta_Tese.pdf`, pp. 6–9. Não foram atribuídas conclusões às referências bibliográficas citadas por esses PDFs que não foram examinadas diretamente.

## 5. Verificações da entrega

[preservacao.json](evidencias/preservacao.json) verifica as fontes contra o manifesto inicial e permite somente a troca dos literais de versão em dois módulos, conferida por AST normalizada. [revisao_critica.md](revisao_critica.md) registra as decisões de revisão. Os logs dos testes e a verificação final da entrega são materiais técnicos separados, sem uso como observações científicas.
