# Registro de validação

Este documento identifica evidências por data e versão. Testes automatizados,
smoke tests, reproduções experimentais e auditorias externas têm alcances diferentes.
Os registros históricos não foram reescritos como resultados da consolidação atual.

## Ambiente e execução

### Consolidação da baseline 1.1.0 — 09/12/2026

O responsável concluiu seus testes funcionais e autorizou expressamente merge e
publicação, substituindo a espera das candidatas. A entrega integra a cadeia dos
PRs #13–#16 pelo PR #16 à `main`; a identidade definitiva é a tag `v1.1.0`
no commit de merge. As restrições registradas nas seções históricas abaixo
referem-se às datas anteriores, não a uma autorização pendente.

Evidências novas em `results/release_v110_validation/` (ignoradas no Git):

| Verificação desta consolidação | Evidência |
| --- | --- |
| Nova base original | 7.862 bytes, 296 linhas, 295 sequências distintas; SHA-256 `fa5d6210eea9d74c35402828ee554b328058dd4c3d785c207dec8db651a873ac`, preservado antes/depois. Metadados e regressão verificam o original; nenhuma origem científica inventada. |
| Suíte completa local | **340 testes em 482,436 s: 338 aprovados, duas omissões esperadas**, sem erros/falhas (`full_tests.log`). Omissões: symlink Windows sem privilégio e integração real opt-in; a preparação real CPU da nova base foi executada separadamente. |
| Seis regressões novas | Auditoria estrita, catálogo com aviso, rejeição de conflitos, menus 2/3, preparação AAC e associação ESM-2; seis aprovadas em 15,222 s (`dataset_tests.log`). |
| Preparação AAC real | 296 entradas, 295 preparadas, uma duplicata registrada na linha CSV 141; matriz 295×20 (`preparation_aac.log`). |
| ESM-2 real em CPU | Pesos locais, sem rede, nova pasta/cache isolados; 295 sequências únicas calculadas, matriz bruta 296×320, linhas 2–297 preservadas e vetores da duplicata exatamente iguais. Carga persistida validada e associação supervisionada 295×320 (`preparation_esm.log`, `engineering_summary.json`). |
| Treino reduzido | BR/AAC, CV 2×1, teste 20%, sem AG/docking; bundle/relatório gerados (`training_smoke.log`). É teste de engenharia, não estimativa científica nova da baseline. |
| Preservação científica | Dez módulos científicos byte a byte iguais ao início da consolidação; seleção de modelos do menu AG com AST idêntica. `engineering_summary.json` lista hashes/contratos verificados. |
| Instalação e versão | Instalação editável sem atualizar dependências; pacote, CLI e metadados 1.1.0. O TEMP inicial da sandbox foi substituído por pasta própria para o build setuptools. |
| Integridade documental | Links relativos dos sete documentos de entrada/histórico conferidos; originais das notas/changelog intermediários arquivados em `docs/history/`. |

A suíte completa e os checks finais Linux/Windows/ESM-2 CPU são executados no
commit desta entrega; resultados e links são registrados no PR #16.
Reaproveitam-se as evidências anteriores de igualdade das 11 tabelas/previsões
tradicionais, 15 previsões dos modelos operacionais, encoder real e smokes de
menu/tuning/duas bases AG descritas abaixo. Não se repete campanha extensa,
retreino dos modelos do usuário, submissão de docking ou validação biológica.

### Cache compartilhado e progresso do AG — candidata 1.0.1 (12/11/2026)

Base `95f3dcc11f70be43fce4c8beb25edb297650102d`, PR #15 aberto/draft, sem merge.
Branch `codex/ga-cache-progress`; PATCH compatível. Nenhuma tag/release publicada.
IDs dos ensaios usam UTC de 13/11; execução no fuso America/Sao_Paulo em 12/11.
[Diagnóstico e aplicação](ga_cache_progress.md). Evidências locais ignoradas:
`results/ga_progress_validation/`.

| Verificação | Resultado |
| --- | --- |
| Suíte completa local | **333 testes em 456,826 s: 331 aprovados, duas omissões esperadas**, sem falhas/erros (`full_final.log`). Omissões: symlink Windows sem privilégio e integração real opt-in. |
| Novas regressões | Onze testes: consultas indexadas, commit único por lote/cache hits sem regravação, publicação parcial sem varredura, integridade de arquivo não envolvido, recuperação de lote interrompido, legado intacto, heartbeat/flush/encerramento, trajetória/RNG/fitness exatos e duas bases consecutivas. Testes focais adicionais validam fontes iteráveis e caminhos absolutos. |
| Ensaio com índice real copiado | 264.012 caminhos históricos, 1.069 entradas originais, 20 vetores sintéticos: **21 gravações → uma**, **16,292 s → 1,426 s** (11,4×), mesmos nomes físicos. `benchmark_summary.json`. Não houve escrita no cache original; ensaio de metadados, sem 264 mil vetores físicos nem AG integral. |
| Smoke ESM-2 CPU | `real_cpu_smoke/`: duas bases/targets distintos, dois BR, quatro AGs de duas gerações/população quatro, um cache compartilhado com 264.012 slots históricos sintéticos. **Dez índices / 127 arquivos físicos**, hashes/nomes/relacionamentos sem divergências. Slots virtuais não são arquivos históricos validados. |
| Preservação tradicional | Script existente em `comparison/`: **11 tabelas e previsões dos cinco algoritmos exatamente iguais** à fonte 1.0.0 no mesmo ambiente, configuração reduzida AAC/CV 2×1/AG três gerações, sem docking real. |
| Modelos operacionais do usuário | Mesmos cinco IDs do log, Python global/scikit-learn **1.8.0**, caches novos isolados: **15 previsões exatamente iguais**, 15 arquivos de modelos byte a byte preservados (`user_models_comparison.json`). Sem retreino, sem acesso de escrita ao cache operacional. |
| Código científico | `scientific_preservation.json`: ga.py, domain.py, descriptors.py, descriptor_policy.py, esm2.py, registry.py, surrogates.py, tuning.py, dataset_sampling.py e config.py com bytes idênticos; seleção do menu com AST idêntica. |
| Ambiente operacional | Apenas SAGAPEP editável atualizado para 1.0.1, sem índice de rede, sem build isolation e sem dependências. Scikit-learn 1.8.0 preservado; `.venv` de testes continua separada. API/CLI/distribuição sincronizadas. |

A primeira rodada local teve falhas porque a cópia do manifesto de benchmark
foi colocada como ancestral do diretório temporário dos testes, alterando o seu
escopo de nomes. O fixture foi isolado em `benchmark_input/`, sem mudança de
código para contornar os testes; a suíte completa foi então repetida e aprovada.
O smoke e o benchmark não alteram dados/modelos/cache operacionais existentes.

A correção não altera a sessão Python que já estava aberta. Reiniciar o menu
é necessário; embeddings completos são reutilizados, mas não há retomada
automática da geração interrompida. Não foram executados os 50 AGs completos
nem alterados população, seeds, hiperparâmetros ou threads científicas.
A suíte integral foi ampliada para 334 casos com a regressão adicional de
publicação de referências entre etapas, validada também no conjunto focal.
CI do commit final registrado no PR, incluindo o novo smoke de duas bases.


### Nomes canônicos de artefatos — candidata 1.0.0 (12/11/2026)

Base limpa: `716e1e2b2261fbc2c74d9e6b88a53a660fa8ca08`, candidata 0.11.0,
PR #14 aberto/draft/sem merge. Branch própria `codex/canonical-artifact-names`.
MAJOR por substituir nomes físicos nas saídas novas; método científico preservado.
Pacote, API, CLI e versões de metadados importam a mesma versão 1.0.0 candidata.
Sem merge, auto-merge, tag ou release definitiva; os PRs anteriores são dependências.

Evidências locais ignoradas em `results/canonical_names_validation/`; registros
anteriores desta página permanecem históricos. [Contrato e nomes reais](artifacts_and_preparation.md).

| Verificação | Resultado e evidência |
| --- | --- |
| Suíte completa local antes do ajuste 8.3 | **322 testes em 370,865 s: 320 aprovados, duas omissões esperadas, zero falhas/erros** (`full_candidate.log`). Omissões: symlink Windows sem privilégio e integração ESM real opt-in, executada abaixo. Inclui 14 regressões novas específicas de nomes/índices/retomada/integridade/compatibilidade/atomicidade. |
| Integração real CPU | `RealCPUIntegrationTests`: **um teste aprovado em 17,664 s**, opt-in com pesos em cache (`real_cpu_integration.log`). Tokenização, padding, pooling, treino e persistência reais. |
| Comparação tradicional | `release_comparison.log` e índice do diretório `release_comparison/`: **11 tabelas e previsões dos cinco algoritmos exatamente iguais** à fonte 0.11.0 no mesmo ambiente. AAC, CV 2×1, RF 4 árvores/MLP 4 unidades e 2 épocas, dois AGs/modelo com população 12 e três gerações, validação externa sintética. IDs/caminhos/tempos ficam fora da igualdade numérica. |
| Comparação ESM-2 | `esm2_comparison/comparison.json`: seis linhas (incluindo duplicata), **6×320 float32 bit a bit iguais**, contrato exatamente igual, extração real CPU das duas árvores fonte, caches novos independentes, pesos/revisão idênticos. |
| Menu CPU final | `release_menu_smoke/`: menu 2 → duas preparações, matriz 13×320/12 sequências únicas na base com scores, treino/recarga dos cinco regressores e cinco AGs reduzidos. **12 índices schema 2 / 128 arquivos**, zero problemas e zero genéricos desconhecidos na auditoria. `release_menu_smoke_audit.json`. |
| Tuning CPU final | `release_cpu_smoke/`: 48 sequências/alvos sintéticos, AAC + ESM-2, cinco algoritmos por representação, **dez bundles**, CV 2×1, hold-out 25%, 4 s por busca, recarga e AG por ID explícito. **24 índices / 743 arquivos**, auditoria sem problemas (`release_cpu_audit.json` e `release_cpu_smoke_audit.json`). Quantidade de trials é variável pelo limite de tempo. |
| Dataset Builder final | `release_dataset_demo/`: LHS/Random article-296, lote sintético de seis sequências, importação parcial/final e CSV READY. **Seis índices / 36 arquivos**, sem problemas (`release_dataset_demo_audit.json`). Nenhum score real inventado. |
| Docking persistente | `docking_smoke/`: importação sintética, TXT/FASTA de pendências por modelo, exportação CSV, backup SQLite e restauração: todas as tabelas iguais; hashes e experimento de origem preservados. **Quatro índices / 37 arquivos**, sem problemas (`docking_smoke_audit.json`). Dez testes específicos do planejamento também passaram (`docking_pending3.log`) antes da rodada final. |
| Auditoria do candidato comparado | `release_comparison_candidate_audit.json`: **dez índices / 107 arquivos**, sem problemas; o worker histórico usa intencionalmente seu layout anterior. |
| Leitura histórica real | Candidato 1.0.0 carrega BR/ESM-2 da candidata 0.11.0 e faz inferência; **1.810 arquivos históricos byte a byte preservados** (`release_legacy_read.json`). Casos sem manifesto/schema 1 também estão na suíte. |
| Código científico | `protected_science.json`: bytes idênticos de ga.py, domain.py, descriptors.py, descriptor_policy.py, surrogates.py, tuning.py, dataset_sampling.py e config.py; AST de `ModelCatalog.select` e `_catalog_selection` idênticas. SHA científico ESM-2 preservado pela normalização explícita de três costuras de I/O; SHA físico novo registrado separadamente. |
| Preservação histórica | As 28 fontes de `scripts/analysis/sources.json` mantêm seus hashes; objetos de todas as tags anteriores conferidos com `initial_tags.txt`/`final_tags.txt`. Dados de entrada, pesos válidos e resultados anteriores não foram migrados automaticamente. |
| Instalação e interfaces | Instalação editável 1.0.0 aprovada, `pip check` sem requisitos quebrados, CLI 1.0.0, help/compileall e links locais conferidos. `cli_audit.json`: auditoria pela CLI sem gravar. Instalação local reutilizou dependências; resolução limpa/Linux dependem do CI. |

A auditoria dinâmica final cobre **1.051 arquivos** nesses cinco conjuntos, sem
arquivos desconhecidos ou divergências de hash. Os snapshots de proveniência têm
finalidade própria; modelos, tabelas e matrizes novos não mantêm aliases genéricos.
O inventário estático final (`write_inventory_final.json`) contém **274 chamadas
Python candidatas: 165 no runtime/utilitários ativos e 109 em utilitários históricos**.
Inclui wrappers e temporários: os números não equivalem a 274 formatos de saída.
Os chamadores de caminhos indiretos foram revisados; o scanner não cobre MJS,
PowerShell ou LaTeX das fontes arquivadas, cuja exceção é explícita no contrato.
Não se declara cobertura integral desses utilitários históricos.

O primeiro CI passou em Linux e ESM-2, mas o runner Windows detectou três
asserções afetadas pela equivalência entre o caminho curto `RUNNER~1` e o
caminho longo. A escrita canônica agora resolve a raiz antes de retornar o
caminho, como a leitura já fazia; o histórico continua no lugar. Foi acrescentada
uma regressão com raiz relativa: **15 testes específicos aprovados** na rodada
local adicional (`canonical_windows_fix.log`). A suíte do candidato passa a ter
323 testes; o resultado remoto do commit final fica registrado no
[PR #15](https://github.com/amaurywalbert/sagapep_framework/pull/15).

As rodadas intermediárias detectaram suposições de nomes curtos, links/hashes
calculados antes da resolução, contexto ausente em fixtures históricas e um lock
transitório do Windows. A rodada final acima incorpora as correções e testes de
falha permanente da escrita atômica, preservando o índice anterior.

Limites: Windows/Python 3.11.9 no ambiente local existente; CUDA e instalação
limpa não executadas localmente; preset científico completo de 300 s/CV 10×10 nas
três bases não executado. Alvos dos smokes são sintéticos. Sem docking real,
fine-tuning ou alteração da seleção de modelos. Use um produtor por pasta de
execução; não foi introduzida transação de índices entre processos. CI remoto
do commit final será registrado no PR, sem tratar fila como aprovação.


### Busca de hiperparâmetros e avaliação — candidata 0.11.0

Implementação iniciada sobre `18a436fea8c462451be581e923922b72e5440f8d`,
candidata 0.10.1 na branch do PR #13, confirmado aberto/draft/sem merge.
Nova branch `codex/vinicius-random-search`, versão MINOR 0.11.0; última release
estável continua v0.8.2. Perfil novo autorizado nesta tarefa, opt-in, sem alterar
o comportamento histórico. [Contrato e decisões operacionais](hyperparameter_search.md).
Commit final e CI ficam registrados no PR, sem tag/release definitiva.

Evidências locais em `results/random_search_validation/`, ignoradas pelo Git.
`reference_src/` e `protected_before.json` foram preservados antes da implementação.

| Verificação | Resultado e alcance |
| --- | --- |
| Suíte integral final | **308 testes em 295,200 s: 306 aprovados, dois ignorados, zero falhas/erros** (`full_final.log`). Omissões: symlink Windows sem privilégio e integração ESM-2 opt-in. |
| Testes focais | **19 aprovados em 22,761 s** (`final_profile.log`): espaços/tipos/limites, amostragem reproduzível, relógio controlado, fold incompleto, falhas/invalidações/ausência de vencedor, interrupção, JSON estrito, retry Windows, BR/MLP, scaler por fold, teste isolado, pipeline/AD/alvos de desenvolvimento, recarga/catálogo e CLI/JSON/menu. A suíte integral inclui também as regressões novas. |
| CV 10×10 focalizada | Teste `test_exact_10_by_10_cv_uses_100_shared_folds`: BR em matriz sintética de 40 linhas, **100 folds e 400 previsões**, dez por observação. Fora da campanha completa; nenhuma métrica do artigo é usada como asserção. |
| Smoke real CPU | `confirmed_smoke.log` e `confirmed_smoke/synthetic_tuning_smoke_20261111T202543_97b09fdd635e/smoke_evidence.json`: **48 sequências/alvos sintéticos, AAC + ESM-2 real CPU, dez bundles BR/RF/KNN/SVR/MLP**, CV 2×1, teste 25%, orçamento 4 s por busca. Todos recarregados, previsões finitas e catálogo compatível. Busca BR not_applicable; demais buscas tiveram candidatos completos. |
| Escopo de ajuste | Smoke persiste 36 observações de desenvolvimento por bundle, sem incorporar 12 de teste. Teste de regressão altera apenas os alvos do teste e confirma métricas CV/split inalterados, com alteração apenas da avaliação de teste. Scalers do modelo/AD e sequências/alvos persistidos conferidos contra desenvolvimento. |
| Compatibilidade do AG | Smoke escolhe explicitamente **BR/AAC por ID** e chama `optimize` existente: uma execução/geração, população 4, sem retreino. É uma verificação separada; o treinamento independente não chama AG. Testes anteriores de IDs/todos/seleção padrão e rotas do menu continuam na suíte. |
| Artefatos | **23 manifestos e 875 hashes de artefatos identificados conferidos** no smoke (`evidence_summary.json`). Split/folds, estados, espaços, parâmetros efetivos, seeds, avisos, tempos, fit_scope, IDs e métricas CV/teste separados. Nenhum artefato operacional é incluído no Git. |
| Preservação determinística | `comparison/comparison.json`: **11 tabelas e previsões persistidas dos cinco algoritmos tradicionais exatamente iguais** à candidata 0.10.1, no mesmo ambiente. Script existente, AAC/CV 2×1, RF 4 árvores, MLP 4 unidades/2 épocas, dois AGs/modelo de três gerações e validação externa sintética. |
| Código protegido | `protected_after.json`: bytes idênticos de ga.py, optimization.py, domain.py, registry.py, descriptors.py, descriptor_policy.py e esm2.py; workflow.py também idêntico. AST de catalog_arguments e _catalog_selection idêntica à referência. Nenhuma lógica/default de seleção do catálogo/AG alterada. |
| Instalação | Instalação editável 0.11.0 aprovada, pacote/API/CLI/metadados sincronizados, pip check sem requisitos quebrados; comandos/help, exemplos JSON e links locais conferidos. Instalação local reutilizou dependências existentes; resolução limpa é tarefa do CI. |

Ambiente local: Windows/Python 3.11.9, NumPy 2.4.6, pandas 3.0.5,
scikit-learn 1.9.1, SciPy 1.17.1, torch 2.15.0 CPU, transformers 4.57.6,
threadpoolctl 3.6.0. ESM-2 t6/8M, revisão
`c731040fcd8d73dceaa04b0a8e6329b345b0f5df`, extrator preservado.
Smoke offline com pesos locais; busca sequencial/pools numéricos limitados a 1.
As buscas reduzidas completas tiveram duração real entre 4,000 e 4,078 s;
tempos BR não são tratados como orçamento de busca. Limite flexível, sem garantia
de duração máxima de um fit nativo; quantidades de tentativas incluem reposições.

O primeiro smoke detectou NaN em avisos ausentes do pandas 3; a serialização foi
corrigida para null e recebeu regressão. Um bloqueio transitório de substituição
no Windows motivou retry limitado com teste próprio. A primeira suíte integral
encontrou um roteiro que não respondia à nova pergunta de perfil do menu 3;
o roteiro foi atualizado mantendo a asserção de rota. Os resultados acima são
das execuções corrigidas, sem excluir testes ou alterar os mecanismos científicos.

Não foram executados o preset completo de 300 s/CV 10×10 nas três bases,
campanhas extensas, novas submissões de docking, CUDA, fine-tuning,
aprendizagem ativa ou meta-aprendizado. O workflow CPU separado também executa
o smoke reduzido novo; status do commit exato é registrado no PR. A aprovação
automática não substitui os testes/autorização do responsável para integração.

### Consolidação da baseline ESM-2 — candidata 0.10.1 (11/11/2026)

Última release confirmada no GitHub: v0.8.2, commit
`7b9e6cb7421850333c6352e92a6bff6ea61c7d22`. A implementação acumulada estava
local na branch `codex/esm2-menu-artifact-names`, com versão efetiva 0.10.0,
sem PR aberto equivalente. Esta consolidação recebe PATCH 0.10.1; permanece
candidata até testes e confirmação explícita do responsável. Identidade do commit
e resultado do CI ficam no PR, sem tag ou publicação definitiva antecipada.

Evidências locais novas em `results/thesis_consolidation_audit/`, ignoradas pelo
Git. O snapshot `reference_src/`, status, HEAD e tags iniciais foram preservados
antes desta consolidação. As verificações abaixo usam o código runtime 0.10.1.

| Verificação | Resultado e alcance |
| --- | --- |
| Suíte completa 0.10.1 | **289 testes em 395,975 s: 287 aprovados, dois ignorados, zero falhas/erros** (`full_suite.log`). Omissões: symlink sem privilégio no Windows e integração real opt-in, executada separadamente abaixo. |
| Integração ESM-2 real CPU | **14 testes aprovados em 161,566 s**, zero falhas/erros (`esm2_cpu.log`). Inclui tokenizer/padding/pooling reais, freeze/eval, limite de tokens e pipeline reduzido BR. Os demais casos usam mocks e verificam cache, contratos, scaler e os cinco regressores. A resolução inicial tentou HEAD na rede restrita e reutilizou os pesos locais; não foi necessário novo download. |
| Menu → preparo → cinco modelos → recarga → AG | Smoke real CPU `smoke_menu_cpu.log`, com `HF_HUB_OFFLINE=1`, cache local de pesos e alvos sintéticos. 13 linhas/12 sequências distintas, matriz **13×320**, CV 2×1, teste 25%, RF 3 árvores, KNN 2 vizinhos, MLP 4 unidades/2 épocas, população 4, uma geração/execução por modelo. Cinco bundles recarregados com previsões equivalentes à pipeline; **55 artefatos identificados com hashes conferidos**. |
| Cache/associação | Segunda base do smoke sem rótulos: três linhas, duas sequências distintas, **dois vetores únicos reaproveitados, zero novos**, uma duplicata preservada. Evidência em `smoke/synthetic_cpu_menu_smoke_20261111T145649_98b88ec51659/smoke_evidence.json`. |
| Comparação com release estável | `comparison_v082/comparison.json`: **11 tabelas e previsões persistidas dos cinco algoritmos exatamente iguais à tag v0.8.2**, no mesmo ambiente. Script existente, AAC/CV 2×1, RF 4 árvores, MLP 4 unidades/2 épocas, dois AGs/modelo de três gerações e validação externa sintética. Não é reprodução integral. |
| Código científico | `protected_code.json`: SHA-256 dos bytes de `descriptors.py`, `descriptor_policy.py`, `ga.py`, `domain.py` e `esm2.py` idênticos ao snapshot anterior. O extrator também é idêntico no índice Git: `d535437f4d2a2e8db29382566faf7f54793772df6bac0d74c04c8dac9d6b2869`. Regra LF explícita preserva esse hash entre plataformas. |
| Distribuição e originais | Nenhum dado, resultado operacional, modelo, peso ou cache novo no patch. 81 arquivos históricos em `analises/` e dez CSVs de referência continuam rastreados. Sete caminhos representativos de produtos/segredos locais conferidos no ignore. As 28 fontes canônicas de análise agora usam LF explícito e hashes atualizados; hashes dos originais mantidos e conferidos. Fontes Python passaram por AST; análises/LaTeX/apresentações não foram regenerados. |
| Instalação/versões | Instalação editável 0.10.1 aprovada, `pip check` sem dependências quebradas; pacote/API/CLI/metadados sincronizados. Instalação local reutilizou dependências (`--no-deps --no-build-isolation`); resolução limpa é verificada no CI. Links locais da documentação e YAML dos dois workflows conferidos. |

Ambiente: Windows/Python 3.11.9, NumPy 2.4.6, pandas 3.0.5, scikit-learn 1.9.1,
SciPy 1.17.1, matplotlib 3.11.2, joblib 1.6.0, torch 2.15.0 (CPU),
transformers 4.57.6, tokenizers 0.22.2, huggingface-hub 0.36.2.
Checkpoint `facebook/esm2_t6_8M_UR50D`, revisão
`c731040fcd8d73dceaa04b0a8e6329b345b0f5df`.
Restrições opcionais em `requirements/constraints-tested.txt` não substituem
o contrato de ambiente de bundles antigos.

O workflow `Tests` mantém Linux/Windows e instalação base sem ESM-2; o novo
`ESM-2 CPU integration` isola dependências/pesos públicos e executa o teste real
e o smoke em CPU nos PRs afetados ou por disparo manual. Status remoto e commit
final devem ser conferidos no PR. Sem CUDA, campanha extensa, tuning, novo docking,
ensaio biológico ou comprovação das métricas do artigo. Aprovação automática não
substitui a confirmação do responsável para merge.

### Menu ESM-2 e identidade de artefatos — candidata 0.10.0 (11/11/2026)

Branch `codex/esm2-menu-artifact-names`, entrega local aguardando testes e
autorização do responsável. Sem merge, auto-merge, tag, release ou submissão de
docking. As modificações locais anteriores, incluindo a candidata documental
0.9.1, foram preservadas. [Contrato e roteiro](artifacts_and_preparation.md).

| Verificação | Evidência e alcance |
| --- | --- |
| Suíte integral | **289 testes em 255,971 s: 287 aprovados, dois ignorados, zero falhas/erros**. Log `results/interface_artifacts_validation/full_release.log`. Os **16 testes novos** também passaram isoladamente em 20,101 s (`menu_artifacts_final.log`). Duas omissões esperadas: symlink Windows sem privilégio e integração ESM real opt-in, executada separadamente abaixo. |
| Integração real ESM-2 CPU | `esm2_cpu_v0100.log`: 14 testes aprovados em 47,189 s, incluindo pesos reais e pipeline reduzido. Padding/pooling/especiais, freeze/eval/sem gradientes e rejeição de 51 tokens conferidos. |
| Menu → matriz → treino → recarga → AG | `smoke_delivery.log`: menu 2 real, 13 linhas/12 sequências distintas, matriz 13×320, IDs e duplicata preservados, cinco regressores BR/RF/KNN/SVR/MLP. CV 2×1, hold-out 25%, RF 3 árvores, KNN 2 vizinhos, MLP 4 unidades/2 épocas, AG de uma geração, população 4, uma execução/modelo. Alvos explicitamente sintéticos; não são docking ou métricas do artigo. |
| Cache entre bases e sem rótulos | Outra preparação do smoke tem três linhas/duas sequências distintas, nenhuma com score. Dois vetores únicos reaproveitados, zero vetores novos, uma duplicata preservada. Cache físico por contrato/sequência, com escopo identificado `compartilhado`. |
| Manifestos e consumidores | Smoke verificou SHA-256 de 55 artefatos identificados. Testes cobrem nomes portáveis/colisões de caixa, composição agregada, hashes, links Markdown, snapshots imutáveis de índices filhos, leitura sem nomes curtos, descoberta/menu de experimentos e nomes históricos. Treino a partir da matriz testado com execução do extrator proibida pelo mock. |
| Preservação determinística | `comparison/comparison.json`: 11 tabelas e previsões persistidas dos cinco regressores exatamente iguais à árvore local anterior. Script existente, AAC/CV 2×1, RF 4 árvores, MLP 4 unidades/2 épocas, dois AGs/modelo de três gerações e validação externa sintética. Não constitui reprodução integral. |
| Código científico | `protected_code.json`: bytes SHA-256 idênticos de `descriptors.py`, `descriptor_policy.py`, `ga.py`, `domain.py` e `esm2.py` contra `reference_src/sagapep/`, copiada antes da implementação. Nenhuma mudança do encoder, pooling, operadores, fitness, AD ou descritores. |
| Índice e ignore | `initial_tracked.json` e comparação com `git ls-files`: nenhum arquivo retirado do índice. 81 arquivos históricos em `analises/` e dez CSVs de referência preservados. Regras verificadas com `git check-ignore -z --no-index`, incluindo exemplos, fixtures e dados que devem continuar visíveis. |
| Código de análise | 28 fontes próprias preservadas em `scripts/analysis/`, originais mantidos. 19 fontes Python passaram por AST; cinco PowerShell e quatro MJS passaram por parse/syntax check sem executar geração/PowerPoint/LaTeX. Mapa e hashes em `scripts/analysis/sources.json`; nenhum `node_modules` incluído. |
| Instalação | Distribuição editable local 0.10.0 instalada; versão do pacote, CLI e metadados sincronizada. Build com TEMP/TMP sob `results/interface_artifacts_validation/build_tmp`, evitando o caminho temporário com chaves do sandbox. `pip check` e `git diff --check` conferidos. |

Smoke persistente disponível em
`results/interface_artifacts_smoke/synthetic_cpu_menu_smoke_20261111T133534_e2ee3f0b803d/`:

- `smoke_evidence.json`: configuração, versões, contrato, shape, cache, IDs dos
  modelos, execução e índices conferidos;
- `preparations/`: veja a subpasta exata em `smoke_evidence.json`; matriz,
  associação de linhas e manifestos;
- `training_*`, `models/`, `optimization_*`: métricas de software, pipelines,
  previsões/fitness e relatórios reduzidos.

Exemplos **reais** de nomes produzidos por esse smoke com dados sintéticos
(caminhos completos mapeados em `results/interface_artifacts_validation/real_names.json`):

```text
synthetic_targets__sem_modelo__ESM2-8M__preparacao__embeddings-3b9e24cb76__preparation_2-e493ca87-e4e572e8.npz
synthetic_targets__BR__ESM2-8M__treinamento__seed42-model-ff7e69dd22__training_2026-3634c75e-d14812f8.joblib
synthetic_targets__multimodelo__ESM2-8M__otimizacao__seed42-ga_evaluations-7bfeaa9b27__experiment_20-272a5c03-0a1da046.csv
```

Os nomes identificados são publicados em `_artifacts/`; nomes contratuais curtos
continuam disponíveis. O manifestador é local e não autentica arquivos externos;
joblib continua exigindo fontes confiáveis. Resultados antigos não foram
renomeados ou migrados. A reindexação opcional usa `artifacts` em simulação por
padrão, com `--apply` explícito apenas para acrescentar views/manifesto.

Limites: validação local Windows/Python 3.11.9/CPU, numpy 2.4.6, pandas 3.0.5,
scikit-learn 1.9.1, torch 2.15.0, transformers 4.57.6. CUDA e CI remoto não foram
executados. Os comandos da suíte acima podem ser executados em Linux/Python 3.11;
CUDA requer ambiente PyTorch correspondente e `prepare --esm-device cuda`.
Apresentações e compilação LaTeX históricas não foram regeneradas. Não se declara
reprodução integral do artigo, tuning ou validação biológica nesta entrega.

### ESM-2 — candidata 0.9.0 (09/11/2026, não publicada)

Escopo autorizado: nova representação congelada conforme seção III-C do artigo
de Duarte et al.; sem nova busca de hiperparâmetros, campanha extensa ou submissão
de docking. [Contrato científico e comandos](esm2.md). A árvore local anterior
foi copiada, preservando bytes, para `results/esm2_validation/reference_src/`
antes das alterações. Mudanças locais da candidata documental 0.8.3 e análises
preexistentes foram mantidas; pacote/CLI/metadados novos identificam 0.9.0.

| Verificação | Resultado e alcance |
| --- | --- |
| Suíte integral da candidata | 273 testes em 202,142 s: 271 aprovados, dois ignorados (privilégio Windows de symlink e integração real opt-in), zero falhas/erros. `results/esm2_validation/full_suite_v090.log`. A integração real é executada separadamente na linha abaixo. |
| Unidade ESM-2 | Testes offline com mocks: padding fixo/limite incluindo especiais, pooling, especiais com máscara 1, dimensão, lote/ordem/duplicatas, cache/revisão/corrupção/falha atômica, freeze/eval/inference, CPU/CUDA opcional, dependências ausentes e divergentes, scaler por fold/treino, cinco regressores, persistência/AG, CLI/menu e seeds pareadas opt-in. |
| Integração real CPU | 14 testes aprovados em 46,863 s, incluindo teste opt-in com pesos reais e smoke completo BR. `results/esm2_validation/esm2_cpu_v090.log`. 48 resíduos aceitos como 50 tokens, 49 rejeitados; média manual de posições com máscara 1 confere numericamente com o extrator. Nenhuma métrica do artigo usada como asserção. |
| Smoke persistente dos cinco regressores | `scripts/smoke_esm2.py --local-files-only`: 12 sequências/alvos sintéticos, CV 2×1, teste 25%, população 4, uma geração/execução por BR/RF/KNN/SVR/MLP. RF 3 árvores, KNN 2 vizinhos, MLP 4 unidades/2 épocas apenas no ensaio. Treino, hold-out, recarga/inferência, domínio, AG e relatórios concluídos; nenhuma submissão. Evidência: `results/esm2_smoke/synthetic_cpu_smoke_20261110T012610_3dc725a90272/smoke_evidence.json`; log `results/esm2_validation/smoke_all_families_v090.log`. |
| Preservação determinística | Script existente `compare_static_baseline.py`: 11 tabelas (CV, previsões, AG, domínio, rankings e métricas externas sintéticas) e previsões recarregadas dos cinco algoritmos exatamente iguais à referência local anterior no mesmo ambiente. `results/esm2_validation/comparison/comparison.json`; configuração reduzida AAC/CV 2×1, RF 4 árvores, MLP 4 unidades/2 épocas, dois AGs/modelo de três gerações. Não é reprodução integral. |
| Código protegido | SHA-256 idêntico dos bytes de `descriptors.py`, `descriptor_policy.py`, `ga.py` e `domain.py` antes/depois; `results/esm2_validation/protected_code.json`. Não se editam dados/modelos científicos existentes. |
| Checkpoint | `facebook/esm2_t6_8M_UR50D`, revisão efetiva `c731040fcd8d73dceaa04b0a8e6329b345b0f5df`; seis blocos, 320 atributos, float32/CPU. Tokenizer e encoder fixados no mesmo SHA; source hash e versões registrados nos bundles. |
| Ambiente efetivo | Windows/Python 3.11.9, numpy 2.4.6, pandas 3.0.5, scikit-learn 1.9.1, torch 2.15.0 (runtime CPU), transformers 4.57.6, tokenizers 0.22.2, huggingface-hub 0.36.2. Escolhas da implementação, não atribuídas aos autores. Bundles históricos sklearn 1.8.0 continuam exigindo seu ambiente; não foram convertidos. |
| Instalação e interfaces | Instalação editable local concluída; versão declarada, distribuição instalada, CLI e metadados iguais a 0.9.0. `pip check` sem requisitos quebrados; help da CLI e `git diff --check` aprovados. O build usou TEMP/TMP em `results/esm2_validation/build_tmp` para contornar a interpretação de chaves no caminho temporário do sandbox pelo setuptools; não exigiu mudança no pacote. Log `results/esm2_validation/editable_install.log`. |

Inventário da implementação (separado das análises locais preexistentes):

| Área | Arquivos |
| --- | --- |
| Extrator e despacho novos | `src/sagapep/esm2.py`, `src/sagapep/representations.py` |
| Integração | `src/sagapep/config.py`, `data.py`, `training.py`, `surrogates.py`, `registry.py`, `optimization.py`, `workflow.py`, `cli.py`, `interactive.py`, `reporting.py` (todos sob `src/sagapep/`) |
| Testes e exemplo | `tests/test_esm2.py`, `tests/test_consolidation.py`, `scripts/smoke_esm2.py`, `examples/esm2_quick.json` |
| Documentação e versão | `README.md`, `docs/esm2.md`, `docs/architecture.md`, `docs/validation.md`, `CHANGELOG.md`, `pyproject.toml`, `src/sagapep/artifacts.py` e versão da CLI |

Os logs usam identificadores UTC de 10/11; a execução ocorreu em 09/11 no fuso
America/Sao_Paulo. Artefatos e pesos operacionais permanecem locais em `results/`
e `storage/`, sem sobrescrever as execuções anteriores. Testes/smokes não avaliam
superioridade científica, não reproduzem tuning/seleção integral dos autores e
não confirmam afinidade biológica. A candidata não declara publicação nem CI remoto.

### Consolidação da baseline 0.8.2 (08/11/2026)

Escopo: integração sequencial #9 → #10 → #11 por merge commits, atualização
documental e retirada de três logs locais do índice de distribuição. Nenhuma
mudança em código científico posterior ao head b48a69a do PR #11. Pacote, CLI
e metadados permanecem em 0.8.2, candidata final antes desta mesma publicação.

| Verificação | Resultado e alcance |
| --- | --- |
| Suíte integral local | 259 testes em 158,405 s: 258 aprovados, um ignorado por privilégio Windows de links simbólicos, zero falhas/erros. Fixtures incluem preparo histórico/monômeros, cinco surrogates, persistência/seleção, AG reduzido, builder, SQLite e relatórios. |
| Dependências e interfaces | pip check sem requisitos quebrados na .venv e no ambiente operacional 1.8.0; help, versão 0.8.2 e abertura/saída do menu 1–8 conferidos. Nenhuma biblioteca alterada. |
| Preservação | SHA-256 idêntico de 2.372 arquivos científicos preexistentes (3.105.432.786 bytes), incluindo dados, banco, modelos, preparados, docking, relatórios/snapshots e fontes. Logs históricos locais permanecem no disco após sair do índice. |
| Distribuição | Staging explícito, busca de padrões fortes de tokens/chaves privadas, inspeção de tipos proibidos e arquivos >10 MiB. O exemplo HPEPDOCK intencionalmente versionado permanece como fixture. Assets não distribuem resultados operacionais. |
| CI | Linux/Windows Python 3.11 nos PRs e no commit final são requisitos de publicação; URLs, SHA e resultados efetivos ficam no manifesto da release. |
| Análise acadêmica | results/scientific_baseline_review preservado como trabalho local em andamento; não integrado à release e não apresentado como validação científica concluída. |

Ambiente de testes: Python 3.11.9, NumPy 2.4.6, pandas 3.0.5, scikit-learn 1.9.1.
Bundles reais permanecem em 1.8.0 e exigem o runtime correspondente; não se
relaxam as guardas. Nenhum treinamento operacional completo ou docking novo.
Evidências locais ignoradas: results/release_v082_audit_20261108/. Identidade
imutável e limites da entrega: [baseline_v082.md](baseline_v082.md).

### Seleção de modelos de base_lhs — candidata 0.8.2 (05/11/2026)

Base limpa e74b792e3d55843097584973831fea1503be2a01, PR #10 ainda aberto sobre
o PR #9. Branch isolada codex/model-selection-diagnostics. O responsável confirmou
que a sessão problemática estava com a .venv ativada.

| Verificação | Evidência e alcance |
| --- | --- |
| Causa reproduzida antes da correção | .venv: scikit-learn 1.9.1, zero modelos compatíveis; todos os 105 bundles registram 1.8.0. Python global 1.8.0: 50 compatíveis para base_lhs atual. menu-before-venv.log e menu-before-global.log. |
| Catálogo real | 105 modelos: 50 UESB, cinco AAC LHS legados, 50 LHS recentes. Hashes e inferência dos 105 válidos no ambiente 1.8.0. Para o contrato atual LHS, os 55 restantes pertencem a outra base/contrato. before-global-diagnosis.json e after-global-diagnosis.json. |
| Identidade da base | Fingerprint atual e recente iguais: 28b9e2820affd129911195291be03eaa0683079f927fa90787bcc5033e5ca58b. Extrator, zero_vector, fonte, limpeza, colunas, objetivo e proveniência READY também iguais. Nenhum fingerprint foi alterado. |
| Seleção real | Mesmos IDs de e74b792 nas três modalidades: 4 automáticos, um explícito, 50 de um treinamento; predições dos 50 recentes exatamente iguais. Os 50 UESB também preservaram seleção em sua base. selection-reference.json e smoke-summary.json; referência extraída com os bytes locais inalterados dos arquivos assinados para preservar CRLF/SHA-256. |
| CLI/menu | Prévia real do menu nas três modalidades e preparação/seleção real pela CLI, inclusive --training-id, com os mesmos IDs. Para não executar 50 AGs, optimize foi interceptado somente nessa conferência de seleção; cli-real-selection.json declara o escopo. |
| AG real reduzido | BR/AAC model_20261105T201212_badc96a11378, treinamento training_20261105T201211_5c8b60f0024a. Uma execução, duas gerações, população 12, seed 42: 32 avaliações finitas e elegíveis, domínio funcional, CSVs/figuras/relatórios gerados. real_ga/optimization_20261106T005037_85432b0a51a2/. Sem retreinamento operacional, docking ou ajuste científico. |
| Regressões | Oito testes novos com fixtures sintéticas: compatibilidade, 20 monômeros, contratos, versões, integridade, dois treinamentos, seleção 2+2/IDs/todos, CLI/menu e AG reduzido. Expectativas de interface existentes foram adaptadas à prévia contextualizada em vez da listagem indiscriminada. |
| Suíte integral | 259 testes em 151,952 s na .venv: 258 aprovados, um ignorado por privilégio Windows de links simbólicos, zero falhas/erros; full-tests.log. Após incremento 0.8.2, oito testes de diagnóstico e oito de consolidação/versão aprovados novamente; final-selection-tests.log e version-and-baseline-tests.log. |
| Preservação | 590 arquivos operacionais inventariados antes da mudança mantêm SHA-256 idêntico; preservation.json. Dados, preparados existentes, modelos/metadados, resultados e SQLite não são regravados. Código científico de preparo/extração/treinamento/AG/domínio permanece intacto. |
| Versão e ambiente | Pacote editável da .venv, CLI e artifacts.py em 0.8.2 candidata, sem atualizar bibliotecas. Validação operacional executada com Python global 3.11.9/scikit-learn 1.8.0/NumPy 2.4.1/pandas 3.0.0; testes de software na .venv 3.11.9/1.9.1/2.4.6/3.0.5. Help/version e git diff --check conferidos. |

Evidências locais em results/model_selection_audit_20261105/, ignoradas pelo Git.
Não houve normalização artificial de versões, edição de bundles, migração de
fingerprints ou novo treino completo. O filtro que recusava a versão diferente
continua rigoroso; a correção expõe a causa e orienta o uso do ambiente compatível
já disponível. Resultados reduzidos validam o software, não superioridade científica.
O CI mantém Linux/Windows Python 3.11; o head do PR deve ser aprovado antes da
integração. Relatório completo e passo a passo: [model_selection.md](model_selection.md).

### Monômeros com zero_vector — candidata 0.8.1 (05/11/2026)

Base efetiva: HEAD local limpa 00108086a72e36ed2badb852ea2ea1035c035ddd,
branch codex/dataset-builder-lhs, PR #9 ainda aberto e não integrado. A correção
é isolada em codex/singleton-pair-zero-vector, dependente dessa branch. A regra
para monômeros foi confirmada diretamente por Vinícius P. Duarte e transmitida
pelo responsável pelo projeto; não se atribui esse detalhe ao texto do artigo.

| Verificação | Resultado e evidência local |
| --- | --- |
| Suíte integral final | 251 testes em 153,139 s: 250 aprovados, um ignorado por privilégio Windows de links simbólicos, zero falhas/erros. results/singleton_zero_vector_20261105/final-tests.log. |
| Política e integração | Dez testes novos: 20 monômeros, AAC, pares e todos os k/híbridos; igualdade para sequências >=2; inválidos; cache, contrato e persistência; menu 2 real com padrões/confirmação/cancelamento; AG reduzido. policy-tests.log, dez aprovados em 16,862 s. |
| Cinco surrogates | Fixtures sintéticas: BR/RF/KNN/SVM/MLP × AAL, CKSNAP:5 e AAC+CKSAAGP:1, 15 modelos; 32 observações, CV 2×1, holdout 25%, RF 3 árvores e MLP 4 unidades/2 épocas somente no teste. Previsões antes/depois da persistência exatamente iguais e política compartilhada com o guard do AG. |
| Dataset real READY | base_lhs.csv: 296 linhas e os 20 monômeros preservados; 12 descritores individuais e todas as representações de DEFAULT_SETS finitos; AAC normal e pares exatamente zerados nos monômeros. Nova pasta em results/singleton_zero_vector_20261105/processed/, sem alterar o CSV/manifesto original. |
| Smoke real reduzido | BR/AAL e BR/AAC+CKSAAGP:1 sobre base_lhs, CV 2×1, sem alterar defaults; predições exatas antes/depois de recarga; BR/AAL com população 6, uma geração e mínimo de 2 resíduos. smoke-summary.json e smoke_training/smoke_models/smoke_ga. Não é reprodução experimental integral nem docking novo. |
| Regressão determinística | Código anterior 0010808 contra candidato: igualdade exata de 11 tabelas e previsões dos cinco algoritmos com o script histórico reduzido; comparison/comparison.json. AAC/CV 2×1, RF 4 árvores, MLP 4 unidades/2 épocas, população 12/três gerações/dois AGs por modelo somente no ensaio. |
| Modelo histórico real | Bundle BR/AAL produzido pelo código anterior, sem contrato novo, carregado e selecionado pelo catálogo atual; previsões exatamente iguais, recusa de monômeros mantida. old_pair_compatibility.json. No harness extraído, descriptors.py recebe os bytes idênticos do arquivo local para preservar CRLF/assinatura; não há bypass ou whitelist de hashes. |
| Integridade preservada | 377 arquivos inventariados antes da mudança e conferidos após o smoke com SHA-256 idêntico: dados, pendentes, fontes HPEPDOCK, manifestos, SQLite, modelos/metadados históricos e descriptors.py. protected-before.json e smoke-summary.json. Nenhum arquivo científico original é regravado. |
| Identidades anteriores | Fingerprint de base_uesb e assinatura do extrator idênticos; preparado AAC legado de base_lhs ainda carrega. Nova preparação de monômeros ganha contrato/fingerprint/cache distintos e deixa o preparado anterior intacto. before.json e smoke-summary.json. |
| Versão/interfaces | Pacote instalado, CLI e artifacts.py identificam 0.8.1 candidata. Instalação editável --no-deps sem atualizar bibliotecas científicas. Help/version e git diff --check conferidos; CI mantém Linux/Windows Python 3.11. |

Ambiente: Windows/Python 3.11.9, NumPy 2.4.6, pandas 3.0.5 e scikit-learn 1.9.1,
sem troca de bibliotecas para aprovar testes. TMP/TEMP ficam em subpasta nova da
auditoria. Logs são ignorados pelo Git. Relatório e instruções:
[singleton_policy.md](singleton_policy.md).

Diferença esperada autorizada: somente monômeros admitidos recebem vetores de
pares nulos sob o contrato novo. Modelos de pares não distinguem os 20 monômeros
entre si, por construção; AAC mantém essa distinção. Artefatos históricos não
ganham a política automaticamente, preservando assinatura e verificações de
integridade/versão. Não há mudança de geração, dados finais, scores, docking,
seleção de modelos, fórmulas para >=2 ou algoritmo genético. A comunicação direta
não estabelece reprodução integral dos resultados do artigo.

### Dataset Builder — candidata 0.8.0 (26/10/2026)

HEAD inicial c055e1675fbdb13dfab4cc36398ac8c6424cace8; main remota
365686c16e528a5c5f872703b0298f9929abf41a. Implementação na branch
codex/dataset-builder-lhs, preservando os commits documentais locais 0.7.1.
Os testes usam Windows/Python 3.11.9 e as bibliotecas científicas já instaladas.
Pacote instalado, CLI e metadados identificam 0.8.0 candidata; instalação
editável com --no-deps, sem atualizar as bibliotecas científicas. A primeira
tentativa foi bloqueada por DNS no sandbox; a repetição com rede autorizada passou.

| Verificação | Evidência e alcance |
| --- | --- |
| Suíte integral | 241 executados em 108,726 s, 240 aprovados, um ignorado por privilégio Windows de links simbólicos, zero falhas/erros; results/dataset_builder_audit/candidate-tests.log. |
| Regressões novas | 29 testes de geração, cotas, estratos, discretização, sementes, saturação Random, manifestos, hashes, estados, identidade, protocolos, réplicas, importação, CLI/menu, monômeros, treino/AG e migração; testes exclusivamente sintéticos. |
| Comparação v0.7.0 | 11 tabelas e previsões persistidas dos cinco algoritmos exatamente iguais no mesmo ambiente; results/dataset_builder_audit/comparison/comparison.json. Usa o script histórico, AAC/CV 2×1, população 12/3 gerações, dois AGs/modelo, RF 4 árvores e MLP 4 unidades/2 épocas somente no ensaio. Não reproduz a grade integral. |
| Geração real dos artefatos | LHS e Random article-296: cada um com 296 sequências distintas, distribuição 20/36/30×8, zero colisões/regenerações na seed 42. Ambos permanecem PENDING. summary.json e fontes em results/dataset_builder_audit/demo_verified/. |
| Ciclo sintético | Terceiro dataset demo_synthetic com seis sequências; cobertura 2/6 e depois 6/6; finalização explícita READY; duas colunas exatas, fontes copiadas e snapshot. Sem docking real; scores sintéticos não são atribuídos aos presets. |
| Migração populada | Fixture v1 com avaliações, poses, seleção de referência, fontes e submissões; recusa sem backup sem modificar a fonte, cópia v1 íntegra, v2 preserva linhas/IDs/relações e aceita monômeros. Nenhum banco operacional foi migrado nesta auditoria. |
| Preservação | 18 arquivos de dados/código científicos idênticos à v0.7.0 pelo conteúdo normalizado pelo Git; SHA-256 dos arquivos locais também registrado. CRLF local é distinguido dos blobs LF; results/dataset_builder_audit/preservation.json. descriptors.py e sua assinatura local não são alterados. |
| Interfaces | Ajuda, versão, geração/importação/finalização/preparação pela CLI; menu 8 com cancelamento e seleção externa preservando monômeros; opções históricas cobertas pela suíte. git diff --check sem erros. |

Falhas encontradas e corrigidas durante a implementação: conexão de backup
SQLite não fechada explicitamente no Windows; checksum de chaves numéricas após
serialização JSON (comprimento 10); redistribuição uniforme após saturação de
monômeros. Duas expectativas históricas foram adaptadas ao campo opt-in omitido
do fingerprint e ao texto do menu 1–8. Nenhuma fórmula foi ajustada para aprovar
testes. Os logs anteriores preservam essas iterações; somente a execução final
aprovada é a evidência de aceite. Após a suíte integral, os testes do ciclo de
datasets foram repetidos para conferir os metadados de exportação/campanha.

Limites: monômeros são compatíveis somente com AAC nesta entrega; LHS denso pode
esgotar regenerações sem fallback Random; não há suporte a escritores concorrentes
do mesmo manifesto ou transação distribuída entre SQLite e arquivos. Publicações
interrompidas são recusadas. A migração v2 exige preservar backup v1 para executar
código antigo. Guia, demonstrações e exemplos em [dataset_builder.md](dataset_builder.md).
CI Linux/Windows Python 3.11 deve validar o head do PR antes da integração;
nenhuma tag/release definitiva ou merge automático faz parte desta entrega.

### Registros anteriores

As verificações locais desta consolidação usam Windows e a `.venv` do projeto:
Python 3.11.9, NumPy 2.4.6, pandas 3.0.5, scikit-learn 1.9.1, SciPy 1.17.1,
matplotlib 3.11.2 e joblib 1.6.0. Cada execução registra as versões efetivas.
O CI executa instalação editável e testes em Linux e Windows/Python 3.11.

```powershell
python -m pip install -e .
python -m unittest discover -s tests -v
python -m sagapep --help
python -m sagapep --version
git diff --check
```

O Windows sandbox pode bloquear substituições atômicas nos diretórios temporários
do sistema. Na auditoria v0.6.0, `TMP` e `TEMP` apontaram para `results/test-tmp`,
dentro do workspace, preservando checkpoints e asserções. Um teste de links foi
ignorado por falta de privilégio; ele não é contado como aprovado.

## Consolidação de publicação v0.7.0 — Complete Thesis Baseline (26/10/2026)

O [PR #8](https://github.com/amaurywalbert/sagapep_framework/pull/8) consolida a
branch `codex/external-validation-complete` em `main`. O estado inicial foi
reconfirmado no GitHub: base `84f0a9abcec6e62d54ef1fb8ca905443eb35d784`, candidata
`650e9deb6a780083c36639b9d1e6bb3579b3f1e7`, três commits, sem conflitos ou revisões
obrigatórias pendentes. Tag/release v0.7.0 ausentes; v0.3.0–v0.6.0 preservadas.

Esta estabilização modifica somente README, CHANGELOG e os sete documentos
architecture, static_baseline, thesis_baseline, external_validation,
docking_repository, interactive e validation. Não modifica código, dependências,
testes, dados, modelos ou parâmetros em relação à candidata auditada.

| Verificação desta publicação | Resultado e alcance |
| --- | --- |
| Instalação editável | `python -m pip install -e .` concluído na .venv existente, sem atualizar bibliotecas científicas. Build isolado obtém setuptools>=68; o setuptools instalado no ambiente de execução é 65.5.0. |
| Suíte completa local | 212 testes em 115,727 s: 211 aprovados, um ignorado por WinError 1314 (links simbólicos), zero falhas. Nenhum teste desativado. |
| Ambiente local | Windows/Python 3.11.9; NumPy 2.4.6, pandas 3.0.5, scikit-learn 1.9.1, SciPy 1.17.1, matplotlib 3.11.2, joblib 1.6.0, tabulate 0.10.0. |
| Versão e smoke tests | Pacote instalado, CLI e metadados em 0.7.0; `--help`, `validate-external --help` e subprocesso real `interactive` com entrada `0` concluídos. |
| Contratos científicos | 14 módulos byte a byte idênticos à v0.6.0: dados, descritores, configuração, surrogates, treinamento, catálogo, AG, domínio, otimização, experimento, SQLite/esquema/serviços e importador. AST de `predictive_metrics` idêntica. |
| Comparações determinísticas | A suíte exige previsões persistidas e trajetórias com seeds preservadas, oito matrizes históricas, CSVs/figuras exatos entre arquivos/SQLite/menu/CLI e métricas formais iguais entre strict/exploratory com protocolo sintético. Não foi executado novo treinamento comparativo por `compare_static_baseline.py`. |
| Preservação de artefatos | 3.258 arquivos preexistentes em data, examples, storage, results e tests/fixtures, total de 2.823.805.163 bytes: SHA-256 idênticos e nenhum ausente ao final dos testes. Inclui bancos, bundles e resultados históricos. |
| Estrutura e distribuição | src/tests/docs/data/scripts presentes; results/storage ignorados, assim como caches, logs, SQLite/sidecars/backups. Nenhum desses artefatos operacionais está rastreado. Fixtures e dados versionados preservados. |
| Documentação | 85 links relativos válidos antes da inclusão desta referência; verificação final registrada no manifesto. README distingue exploração de métricas formais; documento da tese identifica v0.7.0 e preserva a v0.6.0 histórica. |
| CI da candidata inicial, histórico | Run [40035317059](https://github.com/amaurywalbert/sagapep_framework/actions/runs/40035317059), head `650e9de`: 212 testes aprovados em cada sistema. Não substitui o CI do novo commit documental. |
| CI do head final do PR | [40380538991](https://github.com/amaurywalbert/sagapep_framework/actions/runs/40380538991), `4086bb7c147bd5dbd8e30e314520d6cb0650a3b0`: 212 aprovados em Linux e 212 em Windows/Python 3.11, sem falhas/ignorados; instalação, help, versão e diff aprovados. |
| CI do merge | [40382756573](https://github.com/amaurywalbert/sagapep_framework/actions/runs/40382756573), `b925d3a50b2c10c149372f54c04756aafaf62ec3`: 212 aprovados por sistema, Linux/Windows Python 3.11; zero falhas/ignorados. |
| Publicação confirmada | [Release estável v0.7.0](https://github.com/amaurywalbert/sagapep_framework/releases/tag/v0.7.0), `published_at=2026-10-26T19:04:32Z` (16:04:32 Brasília). Tag anotada no commit integrado `b925d3a50b2c10c149372f54c04756aafaf62ec3`; manifesto externo confirma identidade, CI e hashes. |

Evidências locais em `results/release_v070_audit_20261026/`: `full-tests.log`,
`install-authorized.log`, `environment.json`, `scientific-contracts.json`,
`protected-before.json`, `preservation-check.json`, `documentation-check.json`,
ajuda da CLI e `interactive-smoke.txt`. O manifesto e um pacote compacto de
evidências são anexados à release, sem bancos, modelos ou resultados volumosos.
A falha inicial de instalação foi acesso bloqueado ao PyPI; a instalação foi
repetida com rede autorizada. TMP/TEMP ficaram na pasta nova da auditoria.

O fechamento do changelog e o registro literal da publicação foram feitos em `main`
após a confirmação no GitHub, na mesma entrega de consolidação. A tag permanece
no commit integrado e não é movida para incorporar esse registro posterior.
Os hashes desses commits e a igualdade do código ficam no manifesto.

Não houve novo treinamento científico, docking, pipeline quick/alternative,
calibração ou alteração adaptativa. Ajustes reduzidos e dados sintéticos internos
à suíte validam software; não reproduzem a grade experimental integral. As
comparações reais e suas contagens de 23/10 abaixo continuam evidências históricas.
Nenhum resultado exploratório comprova comparabilidade, afinidade ou atividade
biológica. Modelos persistidos exigem a versão de scikit-learn do treinamento;
a auditoria real anterior usou 1.8.0, distinta da suíte local 1.9.1.

## Auditoria de publicação v0.6.0 — Thesis Static Baseline

Referência histórica: tag `v0.6.0` e seu documento `docs/thesis_baseline.md`.
A referência completa atual está em [thesis_baseline.md](thesis_baseline.md). Auditoria local de
21/10/2026, Windows/Python 3.11.9. Saídas novas em
`results/thesis_v060_audit_20261021/`, sem substituir resultados anteriores.

| Verificação | Resultado e evidência local |
| --- | --- |
| Estado inicial | `main` e v0.5.0 em `621fdf86ac2e0f56ff666e9dd9b8221c5be02430`; branch limpa/sincronizada em `9949957`; oito commits pendentes no PR #7. |
| Auditoria do método | Dados, descritores, configurações, treinamento, catálogo, AG, domínio e otimização idênticos à v0.5.0. Revisados contratos do importador, SQLite, métricas, menu e planejamento. |
| Suíte antes do incremento | 179 executados em 99,360 s; 178 aprovados, um ignorado, zero falhas; `pre-version-tests.log`. |
| Suíte final da candidata | 179 executados em 95,721 s; 178 aprovados, um ignorado, zero falhas; `final-tests.log`. |
| Comparação determinística | v0.5.0 contra implementação da release: igualdade exata em 11 tabelas e previsões persistidas de BR/RF/KNN/SVM/MLP; `comparison/comparison.json`. |
| Smoke quick real de software | `examples/quick.json`, saída nova: oito modelos treinados, quatro selecionados e AG reduzido; `smoke-quick.log`. |
| Smoke alternativo | `examples/alternative.json`, dez modelos, maximização, alvo sintético e AG reduzido; `smoke-alternative.log`. |
| Integração pós-AG | Bundles quick reais; três observações **sintéticas**; estados PLANNED → SUBMITTED → COMPLETED, reimportação idempotente, backup/exportação, FASTA único e quatro TXT não vazios; `smoke-summary.json`. |
| Validação congelada | Igualdade exata dos CSVs e hashes das figuras entre arquivos e SQLite; chamadas a treino/previsão proibidas durante essa etapa; snapshot preservado; `release-smoke.log`. |
| Pacote HPEPDOCK versionado | Auditoria de um pacote real: 10 sequências, 10 avaliações e 1.000 poses; integridade e reimportação idempotente; `docking-audit.log` e `docking_audit/*/audit.json`. Não é novo docking. |
| TXT sem pendências | Dez testes específicos incluem zero/um/vários modelos, ausência de arquivos vazios/pasta, ordem, hashes e preservação das execuções anteriores. |
| Interface | Suíte e smoke de subprocesso real percorrem sete opções, modos do menu 6, oito operações do 7 e ajuda/retorno/cancelamento; `interactive-smoke.txt`. CLI e menu compartilham serviços. |
| Instalação e versão | `pip install -e .` concluído; pacote instalado, CLI e novos metadados identificam 0.6.0; `install-v060.log` e metadados dos smoke tests. |
| Artefatos protegidos | Inventário de 316 arquivos (aproximadamente 597 MiB): 306 permanecem nos caminhos originais; dez TXT históricos removidos intencionalmente pelo responsável foram recuperados em pasta separada com SHA-256 idêntico ao inventário. Conteúdo integral preservado; `preservation-check.json` e `recovery-manifest.json`. |

Logs locais são ignorados pelo Git. O manifesto anexado à release registra o
commit integrado, a tag, a data efetiva, versões, dados, resultados e URLs do CI
do PR e da `main`. O CI executa a suíte completa em Linux e Windows/Python 3.11;
somente resultados concluídos satisfatoriamente autorizam a publicação.

A instalação inicial no sandbox não alcançou o PyPI; a instalação editável foi
repetida com acesso de rede autorizado. O teste local ignorado é
`test_directory_links_do_not_import_outside_files`, por WinError 1314; os demais
178 passaram. Dependências numéricas não foram atualizadas para contornar testes.

Os dez TXT pertencem a um planejamento local anterior, ignorado pelo Git. As
cópias recuperadas ficam em `recovered_historical_txt/` dentro da pasta de
auditoria. O responsável confirmou que a remoção foi intencional e determinou
preservar as cópias recuperadas separadamente, sem restaurar os caminhos originais.
Essa decisão de organização local não muda o código, os dados versionados ou o
conteúdo recuperado, conferido pelos hashes anteriores; não há pendência de preservação.

Nenhuma grade científica integral ou novo docking foi executado. A comparação
determinística é AAC/CV 2×1 com orçamentos reduzidos documentados no script;
quick/alternative também são smoke tests reduzidos. A auditoria histórica de seis
pacotes/60 sequências/6.000 poses não foi reapresentada como nova execução.
As limitações de amostragem, homologia, AD e interpretação biológica continuam
em [static_baseline.md](static_baseline.md).

## Cronologia das evidências

| Data/estado | Tipo | Evidência |
| --- | --- | --- |
| 16–17/10/2026, arquitetura modular inicial | Automatizados e integração | 28 testes; grade de 72 modelos com CV reduzida; quatro guias com CV 10×10 comparados aos resultados anteriores. [Registro completo](history/validation_2026-10-16_20.md). |
| 20/10/2026, v0.3.0 | Baseline e comparação determinística | 41 testes; checkpoints; preservação de sequências distintas; scores/fitness/trajetórias iguais antes/depois; mudança esperada dos rankings por remoção de aliases. [Registro](history/static_baseline_v0.3.0.md). |
| 20/10/2026, v0.4.0 | Importação nativa e integração | 51 testes; pacote de referência com 10 sequências/1.000 poses; igualdade de métricas com CSV auditado. [Registro](history/validation_hpepdock_v0.4.0.md). |
| 20–21/10/2026, interfaces antes desta consolidação | Automatizados | 60, depois 68 e 76 testes nas etapas do menu e descoberta automática; igualdade exata de CSVs/figuras entre menu avançado e CLI. Commits 68c9be9, 58d44e9 e acfd9bb. |
| 21/10/2026, resultados locais existentes | Auditoria externa | 50 modelos, 5.000 folds, 500 AGs, sete retornos, 7.000 poses/70 peptídeos; 239 fontes com SHA-256 preservado. [Diagnóstico](hpepdock_diagnostico_2026-10-21.md). Não foi novo treinamento ou docking. |
| 21/10/2026, v0.5.0 | Automatizados e integração | 85 testes aprovados em 50,681 s; 11 tabelas/previsões exatamente iguais à v0.4.0 no ensaio reduzido; smoke quick e alternativo concluídos. [Evidências e limites](consolidation.md). |
| 21/10/2026, v0.6.0 | Consolidação da referência da tese | 179 testes (178 aprovados e um ignorado localmente), comparação exata com v0.5.0, smoke quick/alternativo e fluxo arquivo/SQLite; auditoria acima e [referência oficial](thesis_baseline.md). |

## Cobertura automatizada atual

- Oito matrizes históricas, exemplos das equações, dimensões e ordem dos descritores.
- Limpeza/auditoria, conflitos, integridade de cache e preservação de literais `NA`/`NaN`.
- Cinco algoritmos, normalização por dobra, separação de teste, persistência exata e compatibilidade.
- Histórico/checkpoints, interrupções e preservação de resultados existentes.
- Sementes, guard original, minimização/maximização, parada, domínio e rankings completos.
- Preservação de sequências distintas com scores/atributos idênticos.
- HPEPDOCK nativo, arquivos malformados, redundâncias, duplicatas e mapeamento de escopo.
- Rank 1, fórmulas/indefinições de métricas e separação de rejeitados.
- Sete opções principais, três modos do menu 6, oito operações do 7, seleção
  2+2/IDs/todos, caminhos, correções, cancelamento e equivalência CLI/menu.
- SQLite: protocolos/campanhas, transações, idempotência, referências, submissões,
  snapshots, backup e planejamento sem escrita; TXT apenas para modelos pendentes.

Testes reduzidos de RF/MLP alteram seus orçamentos somente nas fixtures. As
integrações externas sintéticas verificam o software; seus scores não medem
desempenho científico de modelos em docking real.

## Comparação determinística da consolidação

O script versionado `scripts/compare_static_baseline.py` executa duas árvores de
código confiáveis no mesmo ambiente, com a base original, AAC e os cinco algoritmos,
CV 2×1, seed 42 e dois AGs de população 12/torneio 2/três gerações por modelo.
RF usa quatro árvores e MLP quatro unidades/duas épocas apenas nesse ensaio.

```powershell
git archive v0.4.0 --output results/consolidation_reference.zip
python -m zipfile -e results/consolidation_reference.zip results/consolidation_reference
python scripts/compare_static_baseline.py --reference-source results/consolidation_reference/src --output results/consolidation_comparison
```

Use uma pasta de saída ainda inexistente. O script compara métricas/folds/previsões
de CV, inferência persistida, histórico do AG, avaliações, fitness, populações,
rankings, domínio e métricas externas com observações **sintéticas**. IDs variáveis
são normalizados pela configuração; tempos de ajuste não são comparados.
Novas colunas explicativas são mantidas, comparando-se todos os valores anteriores.
As evidências e limitações efetivamente obtidas ficam no relatório de consolidação.

## Limites

A grade integral 72 modelos × CV 10×10 × dez AGs de 50 gerações não é repetida
para consolidar documentação/interfaces. Os smoke tests reduzidos e comparações
determinísticas não substituem essa reprodução integral. Não há novas evidências
de docking, síntese ou atividade biológica. As limitações de homologia, seleção,
AD e amostragem externa permanecem descritas na [baseline estática](static_baseline.md).
## Candidata 0.7.0 — exploração externa (23/10/2026)

Registro histórico da candidata em 23/10/2026, então sem merge/tag/release;
a baseline oficial naquele momento era a v0.6.0. O diagnóstico confirmou que
`comparable` bloqueava simultaneamente erros,
métricas e figuras. A extensão separa os cálculos em colunas `exploratory_*`,
preservando o contrato formal e o padrão strict da CLI; o menu oferece exploração.

Evidências locais ignoradas pelo Git: `results/exploratory_v070_audit_20261023/`.
Nenhum banco operacional, modelo ou resultado volumoso foi adicionado ao Git.

| Verificação | Resultado e alcance |
| --- | --- |
| Suíte completa | 199 testes: 198 aprovados, um ignorado por privilégio de links simbólicos no Windows; zero falhas. Inclui 20 regressões novas. |
| Ambientes | Testes: Python 3.11.9, NumPy 2.4.6, pandas 3.0.5, scikit-learn 1.9.1. Integração real: Python 3.11.9, NumPy 2.4.1, pandas 3.0.0, scikit-learn 1.8.0, compatível com os bundles originais. |
| Banco atual | 510 sequências, 530 avaliações e 52.977 poses; não se presumiram os totais do relatório anterior. |
| Referências elegíveis do experimento | `optimization_20261021T111142_c2f50525ac13`: 483 sequências, 48.277 poses e 570 pares em 50 modelos. |
| Exploração real | RMSE exploratório definido para todos os 50 modelos; 500 pares no Top 10 final; 3.654 métricas/estatísticas definidas e 346 indefinidas nos dois conjuntos, com motivos. 561 pares no domínio; nove previsões brutas fora do domínio identificadas. |
| Figuras reais | 407 PNGs: oito por modelo e sete agregados. Cinco modelos com previsão constante mantêm diagnósticos válidos; correlações não são artificialmente preenchidas. Amostras de figuras foram inspecionadas visualmente. |
| Comparação estrita real | Mesmas entradas SQLite e código da tag v0.6.0: igualdade exata dos campos anteriores nos quatro CSVs (peptídeos, poses, métricas e jobs) e das 54 figuras. Protocolo real UNVERIFIED, zero pares formalmente comparáveis. |
| Comparação estrita numérica | Fixture explicitamente sintética com contrato de equivalência documentado: dois modelos, três pares por modelo; igualdade exata dos campos anteriores em quatro CSVs e de oito PNGs contra a v0.6.0. Não declara comparabilidade do docking real. |
| Preservação real | SHA-256 de 157 arquivos (banco, experimento, modelos e dataset) idênticos antes/depois. Guardas impedem fit, predict, ajuste do AD e execução do AG. Protocolo e referências preservados. |
| Interfaces/fontes | Testes verificam equivalência dos CSVs e PNGs arquivo/SQLite, seleção exploratória padrão do menu e mesmo backend da CLI; cancelamentos e escopo explícito de modelo preservados. |

`real-summary.json`, `confirmed-equivalence.json`, `protected-before.json` e os
logs documentam essas conferências; o relatório real fica na subpasta
`exploratory/external_validation_20261023T144339_345bb4c18d65/` do diretório de
auditoria. Esses arquivos locais não são necessários para executar a suíte
versionada e não são distribuídos como dados científicos novos.

A execução inicial dos testes no sandbox encontrou WinError 5 em substituições
atômicas nos temporários do Windows. A suíte foi repetida com TMP/TEMP em uma
subpasta de auditoria, sem desativar testes. Uma instalação sem isolamento de build
não encontrou wheel; a instalação editável normal com build isolado foi concluída,
mantendo as bibliotecas científicas existentes.

O primeiro CI da candidata instalou pandas 3.1.0 e detectou dois erros nas rotinas
históricas de leitura de sequências ausentes/literais (TypeError em `len()` sobre
float). A dependência foi limitada a `pandas>=2.1,<3.1`, preservando essas rotinas
e seus testes. Suporte à nova série exige auditoria própria; não foi contornado
o CI nem alterado o tratamento científico para aprovar esta entrega.

Na integração com pandas 3, um snapshot extenso em `DataFrame.attrs` era copiado
repetidamente durante agrupamentos. A proveniência foi separada da tabela
numérica e preservada integralmente no manifesto/snapshot. Uma regressão proíbe
cópias profundas repetidas desse objeto. No harness de comparação da tag antiga,
somente a cópia em memória desse atributo de auditoria foi compartilhada para
viabilizar a execução; o código da tag, os dados e as fórmulas não foram alterados.

Nenhuma análise desta entrega retreina modelos, gera previsões ou executa docking.
Scores brutos e rank 1 permanecem intactos. Diferenças exploratórias não validam
equivalência de escala, generalização, degradação temporal ou atividade biológica.
R²/correlações, desvio amostral, Precision@K e concordância Top-K podem permanecer
indefinidos pelas condições documentadas em [external_validation.md](external_validation.md).
