# Preparação e artefatos canônicos — candidata 1.0.0

A candidata 1.0.1 mantém este contrato de nomes e corrige a publicação incremental
do cache compartilhado. [Diagnóstico, progresso e recuperação de lotes](ga_cache_progress.md).
O índice dos vetores novos é confirmado por lote; checkpoints comuns continuam
imediatos. Não há migração automática nem mudança do contrato científico.

Entrega candidata na branch `codex/canonical-artifact-names`, derivada da
candidata 0.11.0 (`716e1e2b2261fbc2c74d9e6b88a53a660fa8ca08`). Sem merge,
auto-merge, tag ou release definitiva. Os PRs anteriores continuam preservados.
A mudança é de identificação/persistência; os protocolos e a escolha de todos
os algoritmos continuam disponíveis. MAJOR porque consumidores externos de
nomes físicos curtos precisam consultar o manifesto nas novas execuções.

## Menu principal → 2 → ESM-2

Execute `python -m sagapep interactive`, escolha **2 — Preparar dados e
descritores**, selecione um CSV da lista ou informe seu caminho e confirme as
colunas/identificação da base. UESB, LHS e Random aparecem quando disponíveis;
sequências PENDING/PARTIAL do Dataset Builder também podem ser usadas para
extração sem scores. Isso não autoriza seu uso supervisionado antes dos rótulos.

A seleção de representações oferece:

1. Todos os descritores tradicionais, mantendo o padrão anterior.
2. Selecionar representações pelo submenu existente, incluindo ESM-2 individual.
3. ESM-2 8M, com ou sem scores.
0. Voltar ao menu principal. `voltar`/`cancelar` abandona o formulário; `sair`
   encerra. Erros permitem corrigir um campo sem perder os demais.

Ao escolher ESM-2, o menu mostra checkpoint, CPU, lote, caches e política fixa.
Enter mantém CPU, lote 32, cache compartilhado `storage/esm2_embeddings` e pesos
em `storage/esm2_weights`. A personalização oferece `cpu`, `auto`, `cuda` ou
`cuda:N`, tamanho de lote positivo, diretórios e uso exclusivo de pesos locais.
Parâmetros avançados preservam seleção de raiz de saída, JSON base, preparação
existente e sintaxe manual de representações. A prévia exibe base, quantidade,
matriz esperada N×320 e destinos. A geração começa somente após a confirmação.

O encoder, sua assinatura e o pooling não foram modificados. O contrato continua
`facebook/esm2_t6_8M_UR50D`, congelado, última camada, float32, padding de 50
**tokens**, sem truncamento, inferência/eval e média pela máscara. Padding tem
peso zero; especiais com máscara 1 participam conforme a decisão documentada em
[esm2.md](esm2.md). Nada é ajustado com `StandardScaler` durante a preparação.

## Entrada e associação das linhas

Para ESM-2 sozinho, o comando `prepare` usa o mesmo serviço do menu e aceita CSV
sem coluna-alvo. A matriz preserva todas as posições, IDs, duplicatas e scores
originais, quando presentes. Caixa e espaços nas extremidades são normalizados
como antes; sequências vazias, caracteres inválidos e excesso de tokens geram
erro explicativo, sem corte silencioso. Campos de label vazios não viram scores.

Os resultados ficam em `OUTPUT/preparations/preparation_<UTC>_<id>/`:

| Papel lógico (não é o nome físico novo) | Conteúdo |
| --- | --- |
| `embeddings.npz` | Arrays `embeddings` float32 N×320, `positions`, `sequences`, `identifiers`; sem pickle e sem scaler. |
| `sequence_rows.csv` | `matrix_position` (zero inicial), `source_row` (linha CSV, cabeçalho=1), `sequence_id`, `original_sequence`, `sequence`, `target`. |
| `preparation.json` | Origem/hash, colunas, shape, cache, contrato ESM, versões, runtime e vínculo ao dataset supervisionado, quando disponível. |
| `*__manifesto__*.json` | Índice canônico identificado; `manifest_path()` encontra seu caminho. |

IDs são autodetectados em `sequence_id`, `peptide_id`, `id` ou `identifier`.
`prepare --id-column COLUNA` ou o campo avançado de identificador no menu 2 escolhe
outra coluna. Sem coluna de ID, usa-se hash
da fonte + número da linha; a posição sempre desambigua IDs repetidos.

Com pelo menos dois scores finitos em sequências distintas, o serviço reutiliza
`prepare_data` para criar o dataset supervisionado. A limpeza, remoção de
duplicatas, conflitos, monômeros e auditoria seguem os contratos existentes.
Portanto, N da matriz pode ser maior que o número de observações do treino:
nenhuma associação original é descartada da matriz/tabela de linhas.

Conflitos ou políticas supervisionadas estritas podem impedir esse vínculo, mas
não impedem a extração. `supervised_preparation_error` registra a causa. Sem
rótulos suficientes/válidos, `train --prepared` explica a pendência e não inventa
alvos. Após obter scores reais, prepare o CSV READY/supervisionado novamente;
os embeddings compartilhados serão reaproveitados, sem editar ou renomear o NPZ.

## Treino e AG diretamente a partir da preparação

`PreparedDataset.load(PASTA_PREPARACAO)` verifica hashes, dimensão, finitude,
posição, IDs, sequências, fingerprint e vínculo ao dataset de treino.
`features(('esm2_vinicius',))` lê a matriz persistida e alinha as sequências do
dataset supervisionado, sem executar o encoder. A pipeline usa somente os dados
de treino de cada fold/divisão para ajustar seu scaler. Scaler, regressor,
contrato e origem da preparação ficam no bundle. O AG aplica o mesmo contrato
aos candidatos novos e consulta o cache compartilhado antes do encoder.

Sem `--config` ou `--representations` explícitos, `train --prepared` reconhece
uma preparação tipada ESM-2 e seleciona essa representação. Configurações
explicitamente fornecidas prevalecem. CSVs e preparados históricos mantêm a
grade tradicional padrão; a escolha não é aplicada retroativamente a eles.

Roteiro curto com UESB ou outra base com scores observados:

```powershell
python -m pip install -e ".[esm2]"
python -m sagapep interactive
# 2 → selecionar base/colunas → 3 (ESM-2) → padrões operacionais → confirmar
# Copiar exatamente a pasta --prepared exibida na conclusão:
$prep = Read-Host "Pasta da preparação ESM-2 exibida pelo menu"
python -m sagapep train --prepared "$prep" --algorithms BR --cv-splits 2 --cv-repeats 1 --test-fraction 0.2 --output results/teste_interface
python -m sagapep models --catalog results/teste_interface/models
python -m sagapep ga --prepared "$prep" --catalog results/teste_interface/models --output results/teste_interface --all-trained --runs 1 --generations 1 --population-size 4 --tournament-size 2
```

É uma configuração reduzida de teste de software, não reprodução experimental
integral. A CV exige ao menos duas observações por dobra e o teste ao menos duas.
Para extração pela CLI, com ou sem labels:

```powershell
python -m sagapep prepare --data data/base_uesb.csv --representations esm2_vinicius --output results/preparacao_uesb --esm-local-files-only
python -m sagapep prepare --data data/pending/base_lhs/sequences.csv --dataset-id lhs_sem_scores --representations esm2_vinicius --output results/preparacao_sem_scores --esm-local-files-only
```

O segundo caminho existe apenas quando esse ID foi gerado; informe o CSV real
da lista do menu. Omita `--esm-local-files-only` no primeiro download de pesos.

## Convenção central

```text
{base}__{algoritmo}__{representacao}__{etapa}__{conteudo}__{detalhes}__{execucao}.{extensao}
```

`src/sagapep/artifact_names.py` continua sendo a única implementação de nomes.
Cada saída nova tem **um arquivo físico canônico**. Os nomes curtos das APIs
são funções lógicas, como `model.joblib` e `surrogate_cv_summary.csv`, não aliases
físicos. O manifesto mapeia cada função ao caminho e SHA-256 efetivamente usados.
Novas execuções não criam `_artifacts/` nem uma cópia genérica paralela.

- Sem modelo: `SEM_MODELO`; sem representação aplicável: `SEM_REPRESENTACAO`.
  Geração LHS/Random registra o método na configuração, sem inventar um regressor.
- Híbridos incluem os descritores e parâmetros: `AAC-AAL`,
  `CKSNAP-k5-CKSAAGP-k1`; ESM-2 é `ESM2-8M`. `SVM` aparece como `SVR` no
  nome; configuração e identidade científicas conservam seus valores originais.
- Agregados usam `MULTIBASE`, `MULTIALGORITMO`, `MULTIREPRESENTACAO`; o índice
  registra as listas exatas. Saídas individuais de modelo/teste/figura recebem
  algoritmo e representação específicos. Arquivos que reúnem folds, repetições
  ou AGs mantêm essas distinções em suas colunas; não recebem um fold fictício.
- Execução contém ID e hash do contexto/configuração. Etapas do mesmo pipeline
  compartilham `artifact_run_id`; IDs próprios e `parent_run_id` registram os
  vínculos. Cache de dataset usa fingerprint, e vetores usam contrato + sequência.
  Checkpoints são reservados antes da primeira escrita e conservam o caminho.
  Caminhos canônicos retornados são absolutos e resolvidos, inclusive quando a
  entrada usa alias curto 8.3 do Windows; arquivos históricos não são movidos.
- Componentes ASCII, nomes reservados do Windows e caracteres inválidos são
  normalizados. Diferenças de caixa/configuração entram no hash. Nomes completos,
  fontes e configuração permanecem no índice. Componentes têm limites individuais;
  não se promete que uma raiz arbitrariamente longa caiba em Windows sem long paths.
  Recomenda-se uma raiz curta. Não há timestamp com dois-pontos.

## Produção, leitura e integridade

```python
from sagapep.artifact_names import begin_artifacts, artifact_path, publish_artifacts

begin_artifacts(output, dataset='UESB', algorithm='BR', representation='AAC',
                stage='avaliacao', run_id=run_id, configuration={'seed': 42})
metrics.to_csv(artifact_path(output, 'metrics.csv', write=True), index=False)
publish_artifacts(output, dataset='UESB', stage='avaliacao')
metrics = pd.read_csv(artifact_path(output, 'metrics.csv'))  # verifica o hash
```

`begin_artifacts` abre o contexto antes da escrita. `artifact_path(..., write=True)`
reserva o nome e registra a função. O índice schema 2 também tem nome canônico,
localizado por `manifest_path`; não existe localizador genérico novo. Leitores
por função aceitam caminhos de subetapas e índices históricos schema 1. Descoberta
usa `artifact_directories`/`experiment_directories`, sem supor nomes genéricos.

O índice contém versões, listas completas, origem, configuração/hash, estado,
funções, nomes originais, caminhos relativos, hashes, tamanho e relacionamentos.
O contexto inicial e `write_context` preservam as fases de um pipeline composto.
Índices filhos recebem snapshots de proveniência em `_provenance/`, com hash,
localizador e base de resolução: são registros de auditoria, não aliases de
matrizes/modelos. Um cache atualizado depois não altera um snapshot concluído.
Referências explícitas permitem ao pipeline usar o mesmo CSV da etapa filha,
sem copiá-lo. Referências só podem permanecer dentro do mesmo estudo.

Links Markdown são resolvidos antes do cálculo de hashes pelos relatórios.
Rótulos de funções lógicas em texto continuam sendo identificadores válidos.
Caminhos e hashes de figuras/snapshots da validação externa apontam aos arquivos
reais. Mudança de conteúdo gera erro de integridade no leitor; os comandos de
escrita usam acesso explícito para atualizar checkpoints. Não foi adicionado
bloqueio transacional entre processos: use um produtor por pasta de execução.

## Consumidores e pontos de escrita revisados

| Etapa | Produtores e consumidores alterados |
| --- | --- |
| Dados/auditoria | `data.py`, `dataset_builder.py`, `dataset_finalize.py`, `experiment.py`; descoberta READY/PENDING, metadados e sidecars resolvidos por função. |
| Representações | `data.py`, `embedding_preparation.py`, costura de cache de `esm2.py`; NPZ, associação de linhas, contratos e cache tradicional. |
| Tuning/treino/teste | `training.py`, `tuned_training.py`, `registry.py`, `reporting.py`; tentativas/checkpoints desde a primeira escrita, tabelas, bundles e recarga. |
| Pipeline/AG | `workflow.py`, `optimization.py`, `figures.py`, `reporting.py`, `legacy.py`; configurações, históricos, rankings, domínio, relatórios e referências entre etapas. |
| Docking | `docking_inputs.py`, `docking_repository.py`, `docking_services.py`, `docking_cli.py`; TXT/FASTA, importações preservadas, planos, snapshots, backup/exportação e banco. |
| Validação externa | `external_validation.py`, `external_analysis.py`; métricas STRICT/EXPLORATORY, figuras individuais/agregadas, snapshots e relatórios. |
| Interfaces | `cli.py`, `interactive.py`, `interactive_context.py`, `interactive_workflows.py`, `interactive_protocols.py`; descoberta, prévias, preferências, diagnóstico e caminhos apresentados. |
| Utilitários ativos | `scripts/smoke_*.py`, `compare_static_baseline.py`, `demo_dataset_builder.py`, `audit_docking_registry.py`; evidências/fixtures novas também usam o contexto central. |

O inventário estático é reproduzível:

```powershell
python scripts/audit_artifact_writers.py > results/inventario_escritas.json
python -m sagapep artifacts --directory results/EXECUCAO --dataset BASE --audit
```

O primeiro lista chamadas candidatas, inclusive wrappers, cópias e fontes
históricas; não prova cobertura por si só. A revisão dos chamadores é combinada
com a auditoria dinâmica: arquivos não registrados, ausentes, hashes divergentes
e nomes fora da convenção são problemas. A auditoria é somente leitura e retorna
status 1 se detectar problemas. `historical_files`, `declared_inputs`,
`temporary_files` e `operational_files` explicitam as categorias de exceção;
um arquivo desconhecido não é presumido como entrada automaticamente.

## Caches, operações estáveis e exceções

| Caso | Política |
| --- | --- |
| Embeddings por sequência | Base `COMPARTILHADA`, sem duplicar por dataset. Mesmo contrato/sequência reutiliza o mesmo vetor; NPZ bruto e matriz por preparação têm funções distintas. |
| Pesos/tokenizer Hugging Face | Layout nativo em `storage/esm2_weights`, identidade checkpoint/revisão no contrato. Arquivos internos exigidos pela biblioteca não são renomeados. |
| Banco incremental | Nome estável com `COMPARTILHADA`, etapa docking e conteúdo banco, construído pela função central. Se `storage/docking_registry.sqlite` existe, permanece o default histórico. Caminho explícito do usuário prevalece. Sem timestamp novo a cada acesso. |
| Preferência de protocolo | Ponteiro operacional estável, escopo por caminho do banco; identidade/fingerprint continuam verificados. Sidecar histórico existente é lido no lugar. |
| SQLite journals/temporários | `-wal`, `-shm`, `-journal`, arquivos atômicos `.tmp`/locks e JSON transitório do menu são operacionais. O JSON transitório é removido ao encerrar a chamada. |
| Entradas/fontes | CSVs, modelos válidos e resultados externos existentes não são renomeados. Importações preservadas/snapshots novos recebem identificação, mantendo bytes originais e hashes. |
| Evidência de comparação histórica | O worker que carrega a fonte anterior usa seu layout original deliberadamente; o worker candidato usa nomes canônicos. Logs de validação redirecionados pelo operador são arquivos escolhidos explicitamente, não logs de execução criados pelo framework. |
| Fontes históricas de análise | As 28 fontes em `scripts/analysis/` e seus hashes em `sources.json` permanecem intactos; scripts MJS/PowerShell/LaTeX mantêm convenções de ferramentas/campanhas arquivadas. Não foram regenerados nem convertidos nesta entrega. Esta é uma exceção de escopo explícita, não cobertura total dos utilitários históricos. |

A alteração de I/O em `esm2.py` muda o SHA físico do módulo. A assinatura
científica normaliza **somente** a importação e as duas chamadas auditadas de
resolução de caminho/assinatura para sua grafia anterior; todo o restante dos
bytes continua participando do hash. Assim, contratos e caches anteriores
permanecem válidos sem permitir mudanças silenciosas no encoder/pooling.
O teste de alteração da dimensão confirma a invalidação. O SHA físico dos
artefatos/fontes continua registrado separadamente.

## Compatibilidade histórica e exportação explícita

Resultados sem manifesto, e resultados schema 1 com exportações identificadas,
continuam sendo lidos. Abrir resultados antigos não os migra, renomeia, move ou
exclui. Em pastas antigas, `begin_artifacts` registra os arquivos preexistentes
como históricos; somente novas funções recebem nomes novos. Não reutilize a
pasta de um experimento concluído para iniciar outro experimento.

A antiga operação `artifacts` sem `--audit` continua oferecendo **exportação
adicional de legados**, não uma migração para schema 2:

```powershell
# Simulação; não altera arquivos nem cria uma pasta inexistente
python -m sagapep artifacts --directory results/LEGADO --dataset UESB --stage analise
# Somente se desejar uma vista adicional de compatibilidade
python -m sagapep artifacts --directory results/LEGADO --dataset UESB --stage analise --apply
```

Nesse modo explícito, os originais ficam no lugar e o schema 1 pode manter
`_artifacts/` e seu localizador antigo. Essa exceção tem finalidade de compatibilidade;
nenhum fluxo novo do framework depende dela. Não existe migração destrutiva
nesta entrega. Para scripts externos novos, use `artifact_path` ou o índice;
concatenação direta com `model.joblib` só serve para os formatos históricos.

## Exemplos reais por etapa

Nomes observados nos smokes locais; mapeamento completo em
`results/canonical_names_validation/real_canonical_names.json`. Os IDs abaixo
não são placeholders; configurações reduzidas e alvos sintéticos.

| Etapa | Nome físico observado |
| --- | --- |
| Preparação ESM-2 | `synthetic_targets__SEM_MODELO__ESM2-8M__preparacao__embeddings__c5a72c694f__preparati-4f24e226-bb130d1b.npz` |
| Cache compartilhado | `COMPARTILHADA__SEM_MODELO__ESM2-8M__cache__embeddings_brutos__vetor-071d7b2eb159__7eb84aca8-980660ae-52af9497.npz` |
| Cache tradicional | `synthetic-ebdca6c9__SEM_MODELO__AAC__cache_descritores__atributos__9e8224e6c3__dataset_2-995ccd38-33a08794.csv` |
| Tuning / tentativa | `synthetic-ebdca6c9__BR__AAC__tuning__tentativa__trial_000001-se-83b3f346__training_-46f4c2e3-a6534c36.json` |
| Treinamento / pipeline | `synthetic-ebdca6c9__BR__AAC__treinamento__pipeline__seed42-18fb9fa0b9__training_-46f4c2e3-8c6e2dae.joblib` |
| Avaliação / CV | `synthetic-ebdca6c9__MULTIALGORITMO__MULTIREPRESENTACAO__avaliacao__cv_folds__seed42-ad64c22cba__training_-46f4c2e3-300ded2e.csv` |
| Teste reservado | `synthetic-ebdca6c9__BR__AAC__avaliacao__predicoes_teste__seed42-304b7aeff9__training_-46f4c2e3-16a07ee2.csv` |
| AG / histórico | `synthetic-ebdca6c9__AG-BR__AAC__otimizacao__ga_history__seed42-19fe00fbcd__experimen-77fddee4-e19ab65a.csv` |
| Validação externa | `base_uesb__MULTIALGORITMO__AAC__validacao_externa__metrics__5f6475f824__external_-3f60abac-66a744dc.csv` |
| Dataset / sequências | `demo_synthetic__SEM_MODELO__sequencias__geracao_dataset__pending__12adac54ac__demo_synthetic-e9e5773d.fasta` |
| Docking / TXT por modelo | `base_uesb__BR__AAC__docking_plano__pendentes_modelo__model_2026-909a2047e0__docking_p-2d75caf0-6ef09650.txt` |
| Docking / backup | `COMPARTILHADA__SEM_MODELO__SEM_REPRESENTACAO__docking_backup__docking_registry__5bdc9433f3__docking_b-9f280510-db66774b.sqlite` |
| Evidência agregada | `synthetic-ebdca6c9__MULTIALGORITMO__MULTIREPRESENTACAO__smoke__smoke_evidence__6bccc84833__synthetic-057a26a3-977b7371.json` |

## Validação e limites

Os ensaios usam alvos sintéticos e configurações reduzidas; não executam docking
nem reproduzem a campanha científica integral. Valores, previsões e seleção de
modelos são comparados com a candidata 0.11.0 no mesmo ambiente. O módulo do AG,
fitness/domínio, descritores, amostragem, busca e defaults científicos permanecem
preservados. Todos os algoritmos e modalidades atuais de escolha continuam disponíveis.
Veja números, evidências, exemplos reais e limitações em [validation.md](validation.md).
