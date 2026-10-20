# Registro de validação — 16–17/10/2026

## Ambiente

Windows, Python 3.11.9 (64 bits), NumPy 2.4.6, pandas 3.0.5,
scikit-learn 1.9.1, matplotlib 3.11.2, joblib 1.6.0 e SciPy 1.17.1.
Cada novo experimento registra suas próprias versões; estes números descrevem
o ambiente desta validação, não restringem a instalação a uma única plataforma.

## Testes automatizados

Comando: `python -m unittest discover -s tests -v`.

Resultado: **28 testes passaram**, incluindo os 16 testes existentes e 12 testes
novos dos contratos modulares. A suíte cobre:

| Critério | Evidência |
| --- | --- |
| Extração dos CSVs originais | As 295 sequências foram extraídas e comparadas às oito matrizes disponíveis, incluindo nomes/ordem; todos os status `ok`, diferenças menores que 1e-12. |
| CKSAAGP e CKSNAP 1–5 | Geração e dimensões verificadas para todos os 12 descritores; exemplos das equações permanecem testados. |
| Qualidade dos dados/cache | Ausentes, alfabeto inválido, alvo não finito, normalização, duplicatas, conflitos, mudança de objetivo e adulteração de cache. |
| Cinco regressões | BR, RF, KNN, SVM e MLP com CV e persistência; orçamentos reduzidos de RF/MLP apenas no teste de integração. |
| Igualdade de inferência persistida | Previsões antes/depois de salvar e carregar comparadas com igualdade exata para os cinco algoritmos. |
| Ausência de vazamento por normalização | BR com 295 linhas e teste de 20%: tamanhos de ajuste 118, 118, 236 e 295 para duas dobras, avaliação de teste e modelo final, respectivamente. |
| Separação de teste/CV | As 59 linhas de teste não aparecem nas previsões de CV; métricas de teste invertidas artificialmente não alteram seleção pelo RMSE de validação. |
| AG sem retreinamento | Teste bloqueia chamadas de ajuste do surrogate e do domínio durante a otimização com modelos persistidos. |
| Compatibilidade | Dataset incompatível, IDs incompatíveis e ordem de atributos adulterada geram erro. |
| Preservação do AG | Guard e sementes originais mantêm vencedor WWS e score próximo de −180.76551568 na configuração BR/AAL de referência. |
| Reprodutibilidade | Duas execuções do mesmo modelo/configuração/seed têm históricos, candidatos, avaliações e Top 10 iguais. |
| Histórico completo | População final de teste omite propositalmente o melhor candidato; ele continua no Top 10 por ter sido avaliado anteriormente. |
| Sequências distintas | Regra histórica desta execução: AAG/GAA ocupavam um perfil. A Static Baseline de 20/10/2026 substitui essa regra por uma linha para cada sequência exata; veja static_baseline.md. |
| Maximização/parada | Ordenação decrescente, evolução, patience e target_fitness reproduzíveis. |
| Rankings vazios | Rejeição de todos os candidatos produz CSVs vazios válidos, figuras e explicação no relatório. |
| População mínima | Dois indivíduos ainda fornecem dois pais distintos; o caso antes não produzia cruzamento. |
| Composição/CLI | Pipeline, catálogo, seleção padrão 2+2 e AG por `--prepared`; pasta existente não é sobrescrita. |

O modelo salvo/carregado deve produzir exatamente as mesmas previsões no mesmo
ambiente. Comparações com o cálculo legado e round-trip de CSV usam tolerância
2e-12; a maior diferença observada na trajetória foi aproximadamente 1.42e-13.

## Execuções reais de integração

Além da suíte, foram executados:

```powershell
python -m sagapep pipeline --output results/validation_default_grid --cv-splits 2 --cv-repeats 1 --runs 1 --generations 3 --population-size 12
python -m sagapep ga --output results/validation_default_grid --runs 1 --generations 3 --population-size 12
python -m sagapep pipeline --config examples/quick.json
python -m sagapep pipeline --config examples/alternative.json
python -m sagapep prepare --config examples/alternative.json
python -m sagapep train --config examples/alternative.json --algorithms BR --representations AAC
```

A grade padrão treinou **72 modelos únicos**: BR/RF/KNN/SVM com as 18 representações
da grade e varreduras. A seleção pelo RMSE de validação produziu dois simples e dois
híbridos: BR/CKSNAP:5, RF/AAC, BR/AAL+CKSNAP:5 e RF/AAC+CKSAAGP:1. Os quatro modelos
guiaram o AG, que registrou 163 avaliações e 35 linhas de Top 10 no conjunto.
O mesmo catálogo foi carregado pelo comando `ga` independente, sem treinamento;
seu histórico foi comparado ao do pipeline com igualdade de DataFrames.

O exemplo alternativo usou 20 observações sintéticas, colunas `sequence`/`activity`,
maximização, cinco algoritmos, duas representações, teste de 20%, elitismo 2 e
patience 3. Os dez modelos foram usados independentemente no AG; foram registradas
476 avaliações e 97 linhas no Top 10 combinado. Todos os rankings respeitaram a
maximização e o filtro de domínio. Esses valores demonstram integração e não
constituem uma avaliação de atividade biológica.

Foram gerados e inspecionados visualmente os gráficos de convergência, ranking e
diagnósticos de predição/resíduos. As execuções incluem também as figuras de
distribuição da base e comparação de scores, tabelas CSV e relatórios Markdown.
Os exemplos quick e alternativo concluíram; prepare reutilizou cache existente e
train executou independentemente com uma configuração selecionada.

## Comparação com os resultados anteriores em CV 10×10

Os quatro surrogates selecionados no resultado anterior de `results/reproduction`
foram reavaliados individualmente com seus hiperparâmetros padrão, mesma seed 42,
dez partições e dez repetições. Os valores abaixo coincidiram com o resumo anterior,
incluindo os valores completos serializados de RMSE/STD/MAE/R² (diferença observada 0).

| Configuração | RMSE médio | STD de RMSE | MAE médio | R² médio |
| --- | ---: | ---: | ---: | ---: |
| BR_CKSNAP_k5 | 13.917635628 | 1.759551232 | 11.117660060 | 0.449041597 |
| RF_AAC | 14.024488416 | 1.811387400 | 11.134949491 | 0.442879441 |
| BR_AAL_CKSNAP_k5 | 12.541354228 | 1.812270683 | 9.901018256 | 0.551434283 |
| RF_AAC_CKSAAGP_k1 | 13.545818008 | 1.786706851 | 10.867656497 | 0.479324391 |

Os novos ajustes e diferenças foram salvos localmente em
`results/validation_reference_cv/`, incluindo `reference_metric_differences.csv`.
Os resultados originais e os CSVs de referência não foram alterados.

## Limites da validação

- A combinação completa **72 modelos × CV 10×10 × dez AGs de 50 gerações** não foi
  repetida nesta refatoração. A grade toda foi testada com CV 2×1 e AG curto; os
  quatro guias históricos receberam separadamente a CV integral 10×10. O comando
  em `examples/original.json` mantém todos os valores padrão para uma reprodução
  integral posterior.
- Só existem matrizes históricas para CKSAAGP:1; CKSAAGP:2–5 segue a mesma Eq. 12,
  mas não dispõe de arquivos externos equivalentes para conferência.
- O resultado original local descreve o CSV com 295 linhas, enquanto a monografia
  menciona 296 peptídeos. Os testes usam os arquivos existentes, sem reconstruir
  artificialmente um dado ausente.
- A CV preserva divisões aleatórias por sequência; não foi acrescentado agrupamento
  por homologia ou por perfis de descritores. Avaliação após seleção pode ser
  otimista; o teste reservado opcional é a alternativa disponível nesta etapa.
- Não foram executados novo docking, síntese, ensaios biológicos nem os mecanismos
  futuros de aprendizagem ativa, meta-aprendizado ou atualização online.

Os logs e artefatos volumosos permanecem sob `results/`, como antes, ignorados pelo
Git. O workflow de CI executa a suíte automatizada em Python 3.11 em cada push/PR.


## Consolidação de 20/10/2026

O registro acima documenta a validação histórica. A regra de aliases foi substituída
na [Static Baseline](static_baseline.md), que registra a nova suíte, os checkpoints
e a comparação determinística antes/depois. Os resultados históricos não foram alterados.
