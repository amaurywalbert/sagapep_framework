# SAGAPEP Static Baseline — 20/10/2026

Identificação: **Static Baseline 2026-10-20**, publicada como **v0.3.0** a partir do
pacote 0.2.0. Repositório
`amaurywalbert/sagapep_framework`, branch `codex/modular-framework`.
Commit inicial de referência: `266e426d19bff676216bca4f16cbbc7272d0a309`.
A árvore estava limpa antes da implementação. Esta entrega consiste nas alterações
de trabalho dessa mesma branch; não reescreve histórico nem altera outras branches.

## Contratos científicos preservados

- Extração AAC/AAL/CKSNAP/CKSAAGP, ordem de atributos, bases e oito matrizes originais.
- Grade, cinco algoritmos disponíveis, hiperparâmetros padrão, CV, splits, seeds,
  ajuste final, persistência, catálogo e critérios de seleção de modelos.
- Inicialização, torneio, cruzamento, substituição/permutação, reinserção, parada,
  derivação das seeds, trajetória e fitness do AG.
- StandardScaler, vizinho euclidiano, limiar do percentil 95, penalização e exclusão
  dos candidatos rejeitados dos rankings elegíveis.
- Histórico completo de candidatos avaliados, figuras e finalidade dos relatórios;
  ranking geral pela melhor previsão elegível por sequência entre modelos.

`descriptors.py`, `surrogates.py`, `ga.py`, `domain.py`, dados originais e modelos
anteriores não foram alterados. Não há aprendizagem ativa, meta-aprendizado,
atualização online, novo surrogate ou docking executado pelo framework.

## Alterações por módulo/arquivo

| Arquivos | Alteração |
| --- | --- |
| `registry.py`, `training.py` | Projeção dos metadados existentes em `trained_models.csv`, com 12 colunas exatas, ordem de treinamento e checkpoint atômico por modelo persistido. |
| `workflow.py` | Conserva o CSV também na raiz do pipeline, inclusive ao propagar interrupção/erro do treinamento. |
| `experiment.py`, `optimization.py` | Unicidade por `(model_id,peptide)`; fallback da API histórica por configuração; remoção de aliases por descritores; desempate estável por sequência no ranking geral. |
| `reporting.py` | Scientific Report da Static Baseline, tabelas de sequências distintas, `occurrences` e `runs_found`, descrição dos dois CSVs de treinamento. |
| `external_import.py` | CSV de uma/múltiplas poses, mapeamento de IDs/fontes, leitura conservadora de OUT/PDB/TAR.GZ, validações de identidade/ranks/contagem/proveniência. |
| `external_validation.py` | Associação das previsões registradas e bundles congelados, métricas, domínio, rastreabilidade, relatório e quatro tipos de figuras. |
| `cli.py` | Comando independente `validate-external`, sem mudança de defaults dos comandos existentes. |
| `pyproject.toml` | Declara SciPy diretamente para correlações; a biblioteca já é requerida pelo scikit-learn. |
| `tests/test_descriptors_and_ga.py`, `tests/test_modular_framework.py` | Atualizam apenas expectativas de condensação de aliases para preservar sequências distintas. |
| `tests/test_static_baseline.py` | Checkpoints, interrupções, rankings, importadores, métricas, proveniência, domínio e ausência de alterações/ajustes na validação externa. |
| `README.md`, `docs/architecture.md`, `docs/validation.md`, `docs/external_validation.md`, este arquivo | Contratos, comandos, regras atuais e limites; registro histórico anterior preservado e contextualizado. |

## Limpeza e justificativa das remoções

Antes das exclusões foram procuradas referências com `rg` em fontes, testes e
documentação. Não foram removidos arquivos completos, dados, modelos ou testes.

- Removida `deduplicate_descriptor_equivalents()` de `experiment.py`: seu único
  consumidor de produção era a condensação dos rankings em `optimization.py`.
  O outro consumidor era o teste da regra anterior, substituído por um teste que
  exige duas linhas para AAG/GAA com descritores/scores idênticos. Não restou uso
  legítimo dessa condensação na baseline solicitada.
- Removido `hashlib.blake2b` em `experiment.py`, usado exclusivamente pela função.
- Removida a construção local de `configurations` em `optimization.py`, usada
  exclusivamente pela condensação, e seus imports/campos dependentes.
- Removidos dos novos rankings/relatórios `descriptor_profile_sequences` e
  `descriptor_profile_occurrences`, que representavam agrupamentos abandonados.

`legacy.py`, `run_reproduction`, `load_data`, funções de seleção histórica,
reexports de domínio, menu e script interativo foram mantidos: ainda existem
chamadores funcionais e/ou testes de compatibilidade. APIs públicas sem prova
de obsolescência não foram removidas por simples ausência de chamadas internas.

## Histórico dos modelos

Os 12 nomes e sua ordem são os da lista explícita do pedido (a referência a
"11 colunas" nos critérios era inconsistente com essa lista):

```text
model_id,dataset_id,target_column,objective,algorithm,representation,category,rmse_mean,rmse_std,mae_mean,r2_mean,created_at
```

As linhas vêm diretamente de `metadata.json`, sem ordenar por mérito, sem
arredondamento e sem segundo catálogo. O CSV é iniciado com cabeçalho e atualizado
após cada persistência concluída, inclusive quando uma interrupção ocorre após
a gravação do bundle e antes do retorno de `save`. Modelos incompletos não são
considerados modelos concluídos. O checkpoint anterior fica íntegro durante a
escrita temporária. O resumo de CV mantém sua ordenação e finalidade.

Testes simulam interrupção antes do próximo save, imediatamente após um save
concluído e durante o treinamento do pipeline. Encerramento forçado do processo,
queda de energia e falha de disco não foram simulados; a janela entre persistir
um modelo e substituir o CSV não é uma transação distribuída com o catálogo.

## Validação e comparação determinística

Antes das alterações: `python -m unittest discover -s tests -v` — **28 testes
passaram**, em 38,684 s.

Após a implementação: o mesmo comando — **41 testes passaram**, em 46,255 s,
no Windows com a `.venv` existente. O sandbox do Windows bloqueou `os.replace`
nas pastas temporárias (`WinError 5`); a execução final, autorizada fora do sandbox,
passou sem mudar o mecanismo de checkpoint atômico.

Foi executado o mesmo pipeline antes/depois, na mesma instalação, com base original,
AAC, BR/RF/KNN/SVM/MLP, CV 2×1, seed 42, dois AGs por modelo, população 12, torneio 2
e três gerações. RF usou quatro árvores e MLP uma camada de quatro unidades/duas
épocas somente nesse teste reduzido; os defaults de produção permanecem intactos.

Artefatos locais em `results/static_baseline_comparison/` (ignorados pelo Git):

- `before/`, `after/`: execuções, catálogos, dados, previsões e CSVs de comparação.
- `comparison.json`: resultados das asserções de igualdade e contagens.
- `results/static_baseline_check.py`: script local usado para gerar os dois lados.

| Saída comparada | Resultado |
| --- | --- |
| RMSE_mean, RMSE_std, MAE_mean, R²_mean dos cinco algoritmos | Igualdade exata dos DataFrames. |
| Inferência persistida dos cinco modelos em AAG/GAA/WWS/RFGYGYGPY | Igualdade exata dos arrays (20 valores). |
| `ga_history.csv` | Igualdade exata, retirando apenas IDs de modelos gerados. |
| `ga_evaluations.csv` | Igualdade exata de scores brutos, fitness e domínio, retirando IDs. |
| `ga_final_populations.csv` | Igualdade exata, retirando IDs. |
| Candidatos por modelo | 122 → 126; o novo conjunto coincide exatamente com todos os pares configuração/sequência elegíveis distintos presentes nas avaliações. |
| Ranking geral | 122 → 126 sequências. |
| Top 10 combinado | 46 → 46 linhas; continua limitado aos candidatos elegíveis por modelo. |

As diferenças esperadas nos rankings decorrem da preservação de sequências antes
agrupadas por descritores; as entradas da evolução, fitness e trajetórias não mudam.
Sementes, versões e métricas também são cobertas pelos testes existentes, incluindo
a trajetória legada BR/AAL e comparação das oito matrizes históricas.

## Validação externa de integração

A suíte verifica 100 poses, ranks/contagens inválidos, duplicatas, scores não
finitos, correspondência de sequência/IDs, formatos brutos e pacote sem extração.
Verifica fórmulas de RMSE/MAE/bias/R²/correlações/regret/Precision@K em minimização
e maximização, NaN para métricas indefinidas, rank 1 preservado mesmo com scores
não monotônicos e estatísticas das poses. A integração bloqueia chamadas de ajuste,
reavaliação por `ModelBundle.predict` e ajuste de domínio, e compara hashes dos
artefatos originais antes/depois. Rejeitados não participam das métricas principais.

O comando CLI também foi executado sobre o experimento real `after/`, usando
**scores artificiais apenas para verificação do software**, dez poses por peptídeo:

```powershell
python -m sagapep validate-external --experiment results/static_baseline_comparison/after/pipeline_20261020T180139_c658603532e5 --files results/static_baseline_comparison/synthetic_docking.csv --protocol results/static_baseline_comparison/synthetic_protocol.json --output results/static_baseline_comparison/external_demo --expected-poses 10 --k 3 --relevance-threshold -140
```

Não houve novo docking real nem dados externos reais de HPEPDOCK2 disponibilizados.
As figuras de previsão/docking e erro/distância dessa integração foram inspecionadas
visualmente; títulos, eixos e limite do domínio permaneceram legíveis.
O importador bruto aceita somente os formatos explícitos documentados, não todo
layout histórico/atual do servidor. A compatibilidade científica do alvo exige
declaração de protocolo verificada pelo responsável. A grade completa padrão
72 modelos × CV 10×10 × dez AGs de 50 gerações não foi repetida nesta consolidação.

## Comandos de uso

```powershell
python -m sagapep train --config examples/quick.json
python -m sagapep models --catalog results/quick/models
python -m sagapep ga --config examples/quick.json --model-ids ID_PERSISTIDO --runs 1 --generations 5
python -m sagapep validate-external --experiment PASTA_DO_AG --catalog results/quick/models --files docking.csv --protocol protocolo_verificado.json --output results/external_validations
```

Consulte [external_validation.md](../external_validation.md) para mapeamento,
compatibilidade, definições de relevância, métricas e limites de inferência.

## Estado final da entrega

Alterações implementadas e verificadas em `codex/modular-framework`, com integração
à branch principal `main` pelo PR #4 e publicação da tag/release `v0.3.0`.
O commit inicial `266e426d19bff676216bca4f16cbbc7272d0a309` permanece como referência
anterior à consolidação; o commit publicado pode ser consultado pela tag `v0.3.0`.
Cada entrega posterior deve receber nova versão, preservando essa referência.
`git diff --check` passou. Saídas locais de verificação permanecem em `results/`,
fora do versionamento; dados científicos e artefatos anteriores foram preservados.
