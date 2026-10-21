# Auditoria dos retornos HPEPDOCK — registro histórico de 21/10/2026

Auditoria local dos artefatos existentes, sem novo treinamento, AG ou docking.
Auditoria anterior à consolidação 0.5.0, executada em `codex/interactive-validation` com pacote 0.4.0. Os resultados abaixo são históricos; não representam uma nova execução na revisão de consolidação.

## Treinamento e algoritmo genético

O treinamento `training_20261020T210550_ae519c8caf73` produziu 50 modelos:
BR, RF, SVR, MLP e KNN × dez representações. Foram conferidos os 5.000 folds
(100 por modelo); suas médias de RMSE coincidem com os metadados (tolerância
absoluta 1e-10). Os 1.000 folds de MLP registram aviso de convergência/limite de
iterações. Isso merece avaliação ao interpretar esses modelos; os parâmetros
originais foram preservados. O menor RMSE de CV é de BR AAL+CKSNAP:5:
12,54135, R² médio 0,55143; a seleção pela própria CV não constitui teste independente.

O experimento `experiment_20261021T020227_0402468053e9` contém 500 execuções
(10 por modelo), todas encerradas por `max_generations`, e 25.500 registros de
histórico (51 gerações incluindo a inicial × 500 execuções). Há 800.708 linhas
de avaliação incluindo repetições entre execuções, correspondentes a 793.763
pares modelo/sequência distintos: 606.416 aceitos e 187.347 rejeitados pelo domínio.
O Top 10 salvo contém 500 linhas, com 475 sequências distintas entre modelos.

## Pacotes em results/hpepdock

Todos os sete pacotes são importáveis: 10 peptídeos e 1.000 poses por pacote,
70 sequências distintas e 7.000 poses ao todo. Nenhum score foi extraído dos nomes
dos arquivos; foram usadas as tabelas nativas com sequência explícita.

| Pacote | Sobreposição com Top 10 do modelo de mesmo nome | Menor/maior score de rank 1 |
| --- | --- | --- |
| BR_AAL | 9/10 | −251,078 / −215,478 |
| BR_AAL_CKSAAGP_k1 | 10/10 | −247,838 / −217,448 |
| BR_AAL_CKSNAP_k5 | 10/10 | −251,455 / −214,459 |
| BR_CKSNAP_k5 | 10/10 | −252,125 / −196,720 |
| RF_AAC | 0/10 | −217,356 / −176,174 |
| RF_AAC_AAL | 9/10 | −224,496 / −201,919 |
| RF_AAC_CKSAAGP_k1 | 9/10 | −230,298 / −209,659 |

Todos os peptídeos têm avaliação registrada. Há 72 pares modelo/sequência em sete
modelos, todos aceitos pelo domínio. `YGPYGYGRF` tem previsão nos modelos RF AAC e
RF AAC+AAL; `RYGPFGY` nos modelos RF AAC+AAL e RF AAC+CKSAAGP:1. As correspondências
adicionais são preservadas e identificadas. Uma associação por sequência, mesmo
com sobreposição integral com o Top 10, não certifica a origem da submissão.
RF_AAC continua associável pelas avaliações, apesar de não coincidir com o Top 10
atual; não é possível reconstruir a seleção original apenas pelo nome do pacote.

## Por que o relatório anterior parecia incompleto

A validação `external_validation_20261021T024301_093f61cd1b1a` importou os scores,
mas seu manifesto contém `protocol={}` e `comparable=false`. Por isso RMSE, MAE,
bias, correlações, melhoria frente ao treino e figuras comparativas ficaram
indefinidos. A tabela apresentava os 50 modelos, incluindo 43 sem docking.

HPEPDOCK/ITScore não documentam por si só equivalência de receptor, preparação,
versão e definição do alvo original. A correção não preenche artificialmente essa
evidência: distingue importação bem-sucedida de comparação pendente e apresenta
scores, previsões, domínio, associações, Top 10 e gráficos descritivos de docking.

## Verificação da correção

- `python -m unittest discover -s tests -v`: 76 testes aprovados, 54,499 s.
- CLI executada sem `--experiment`, com os sete pacotes: um único experimento
  identificado, 7.000 poses, 70 peptídeos, 72 pares e sete gráficos descritivos.
- Conferência vetorizada das previsões e agrupamento de execuções apenas dos
  pares associados reduziram esta execução de cerca de 4min30s para 43,98 s.
  O tempo depende da máquina, catálogo e volume de resultados.
- Todas as colunas anteriores do CSV de peptídeos coincidem exatamente com a
  validação anterior, incluindo previsões, scores, domínio e execuções associadas.
- 239 arquivos originais conferidos por SHA-256 permaneceram inalterados.
- Integração sintética verifica igualdade exata das métricas entre arquivo nativo,
  CSV convertido e descoberta automática, e entre menu avançado e CLI; bloqueia
  treinamento, novas previsões e ajuste do domínio.

O diagnóstico local detalhado, com tabela dos 50 modelos, contagens de todos os
CSVs e hashes, está em `results/diagnostico_hpepdock/diagnostico.md`. Os resultados
continuam locais e ignorados pelo Git, conforme a política existente. Nova saída
auditada: `results/external_validations/external_validation_20261021T030913_ad34409bc36a`.

Consulte [o fluxo de validação externa](external_validation.md) para o modo padrão
somente com arquivo, escolha de experimentos e declaração de comparabilidade.
