# Preparação ESM-2 e nomes de artefatos — candidata 0.10.1

Entrega candidata para validação do responsável, na branch
`codex/esm2-menu-artifact-names`. O PR e as notas de release permanecem em
rascunho; não houve merge, auto-merge, tag ou publicação definitiva.
As alterações locais das candidatas 0.9.0/0.9.1 e seus materiais foram preservadas.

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

| Papel contratual | Conteúdo |
| --- | --- |
| `embeddings.npz` | Arrays `embeddings` float32 N×320, `positions`, `sequences`, `identifiers`; sem pickle e sem scaler. |
| `sequence_rows.csv` | `matrix_position` (zero inicial), `source_row` (linha CSV, cabeçalho=1), `sequence_id`, `original_sequence`, `sequence`, `target`. |
| `preparation.json` | Origem/hash, colunas, shape, cache, contrato ESM, versões, runtime e vínculo ao dataset supervisionado, quando disponível. |
| `artifact_manifest.json` | Localizador estável do índice de nomes identificados, funções, origens e hashes. |
| `_artifacts/` | Exportações com os nomes padronizados descritos abaixo. |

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

## Política central de nomes

`artifact_names.py` é a única regra de formatação e publicação. Novas execuções
mantêm os caminhos contratuais e publicam nomes identificados em `_artifacts/`:

```text
{base}__{algoritmo}__{representacao}__{etapa}__{detalhes}__{run_curto}-{hash_identidade}.{extensao}
```

O hash curto considera contexto e configuração, inclusive diferenças de caixa
que colidiriam no Windows. Componentes são ASCII, têm tamanho limitado, evitam
nomes reservados e caracteres inválidos. UTC usa o formato sem dois-pontos.
Os metadados preservam os valores completos, sem depender de decodificar o nome.
`SVM` é apresentado como `SVR` apenas no nome humano; os metadados não são alterados.

ESM-2 aparece como `ESM2-8M`. Etapas sem modelo usam `sem_modelo`; geração de
datasets pode mostrar o método Random/LHS efetivamente usado. Agregados usam
`multibase`, `multimodelo` ou `multidescritor` e listas exatas no manifesto.
Arquivos individuais de modelo e seus testes recebem algoritmo/representação
específicos. Tabelas de CV e AG agregam folds/execuções em colunas, em vez de
inventar um único número de fold/run no nome. Seed aparece quando aplicável.

Exemplos estruturais, com hashes/IDs produzidos na execução:

```text
base_uesb__sem_modelo__ESM2-8M__preparacao__embeddings-<hash>__<run>-<hash>.npz
base_lhs__BR__ESM2-8M__treinamento__seed42-model-<hash>__<run>-<hash>.joblib
base_random__SVR__AAC__avaliacao__seed42-<detalhes>__<run>-<hash>.csv
base_lhs__AG-BR__ESM2-8M__otimizacao__seed42-<detalhes>__<run>-<hash>.csv
compartilhado__sem_modelo__ESM2-8M__cache__<chave_curta>__<contrato>-<hash>.npz
```

Os exemplos com `<...>` são abreviações explicativas, não nomes literais de
arquivos. Nomes reais do smoke e seus caminhos constam em [validation.md](validation.md).

| Produtor/etapa | Publicação e preservação |
| --- | --- |
| Preparação supervisionada/descritores | `data.py`: dados auditados, sidecars e caches novos; leitura de cache não regrava o índice. |
| Embeddings e cache compartilhado | `embedding_preparation.py`: NPZ/tabela, contrato e views compartilhadas. Não cria um cache por base. |
| Treino, CV, hold-out, modelos/checkpoints | `training.py`, `registry.py`: pipeline, métricas, previsões, histórico e relatórios; contexto específico por modelo. |
| Pipeline/AG | `workflow.py`, `optimization.py`: run correlacionado entre pipeline, treinamento e modelos; origens, seeds, domínio, candidatos e figuras. |
| Análise e validação externa | `external_validation.py`/`external_analysis.py`: índice de todas as tabelas, relatórios, figuras e snapshots, com protocolo e fontes. |
| Docking e Dataset Builder | Geração, importações preservadas, finalização, exportações, planos, TXT por modelo, backups e consultas; associações e hashes permanecem intactos. |
| Ferramentas analíticas históricas | Fontes preservadas em `scripts/analysis/`; não regeneradas nesta entrega. Novos produtos externos ao fluxo podem ser publicados explicitamente pelo comando `artifacts`. |

Os pesos do Hugging Face mantêm o layout nativo exigido pela biblioteca; sua
identidade é checkpoint + revisão efetiva no contrato. O SQLite operacional
mantém o caminho estável; cópias consistentes de backup/exportação recebem índice.
FASTA, TXT, `.out` e arquivos compactados preservam extensões, cabeçalhos e bytes
exigidos pelos consumidores externos. Não há nova submissão de docking.

## Manifestos, links e compatibilidade

O localizador é `artifact_manifest.json` na pasta da execução. Seu conteúdo inclui:

- `run_id`, data/versões, etapa e correlação `parent_run_id`/origens;
- listas exatas de bases, algoritmos e representações;
- configuração/hash, fonte/fingerprint, divisão desenvolvimento/teste, seeds,
  protocolo, IDs/origens dos modelos e contrato ESM-2 quando aplicável;
- `artifacts`: papel lógico, caminho identificado, caminho compatível, hashes
  do original/exportação, tamanho e contexto específico do arquivo;
- `children`: snapshots imutáveis dos índices de etapas filhas, seus hashes,
  localizadores e bases de resolução; atualizações posteriores de cache não
  invalidam o snapshot da execução concluída.

As configurações experimentais e matrizes/previsões de CV continuam nos arquivos
existentes referenciados pelo índice, permitindo reconstruir os folds. Manifestos
de domínio, docking, fontes e datasets continuam exercendo seus contratos próprios.
Uma cópia identificada do manifesto também fica em `_artifacts/`.

Os caminhos relativos são interpretados a partir da pasta que contém o localizador.
Arquivos Markdown identificados ajustam links relativos para a nova posição;
seus originais permanecem byte a byte inalterados. Por isso o índice distingue
`sha256` da exportação e `source_sha256`. Matrizes/modelos usam hardlinks quando
disponíveis; documentos mutáveis usam cópias para preservar snapshots. O cache
é compartilhado por sequência/contrato, independentemente do nome da base.

`artifact_path` procura primeiro o caminho contratual e, se ausente, resolve o
papel no manifesto com verificação do hash. Dataset, catálogo, descoberta de
experimentos, validação externa e menus usam esse resolvedor. Resultados antigos
sem o índice continuam legíveis pelos caminhos originais. Não remova nomes curtos
manualmente: scripts históricos e links preservados continuam podendo usá-los.
Nenhum resultado existente foi renomeado, movido ou sobrescrito automaticamente.

Para auditar/publicar nomes de uma análise externa, a simulação é padrão:

```powershell
# Somente inspeciona e exibe o plano; não grava arquivos
python -m sagapep artifacts --directory results/minha_analise --dataset UESB,LHS --algorithm BR,RF --representation AAC,esm2_vinicius --stage analise --run-id revisao_01
# Publicação adicional explicitamente solicitada; originais permanecem
python -m sagapep artifacts --directory results/minha_analise --dataset UESB,LHS --algorithm BR,RF --representation AAC,esm2_vinicius --stage analise --run-id revisao_01 --apply
```

`--configuration arquivo.json` acrescenta parâmetros exatos, composição e fontes.
Não há migração destrutiva. Uma pasta inexistente deve ser criada pela operação
produtora; a simulação não a cria.

## `.gitignore` baseado no inventário

A pasta real é `analises/`, sem acento e no plural. `analise/` e `análise/` não
existiam no inventário; seus nomes alternativos também foram cobertos por escopo
de diretório. Foram acrescentadas somente estas regras:

```gitignore
/analises/
/análise/
/analise/
.env.*
!.env.example
!.env.template
```

Ambientes, caches Python/testes, `results/`, `storage/` (incluindo pesos e cache
ESM-2), datasets operacionais e logs já estavam cobertos. Não foram adicionadas
regras globais para CSV, JSON, pickle ou checkpoints. Fontes e exemplos continuam
visíveis ao Git.

O inventário encontrou **81 arquivos rastreados em `analises/`**, nove matrizes
de referência em `data/processed/` e o CSV UESB, e nenhum modelo/checkpoint em
`results/`/`storage/` no índice. Esses materiais científicos históricos foram
preservados. **Nenhum arquivo foi retirado do rastreamento.** Ignorar a pasta
não altera arquivos já rastreados.

As **28 fontes próprias** de análise foram preservadas em `scripts/analysis/`,
com ajustes de localização e sem incluir dependências de `node_modules`.
[sources.json](../scripts/analysis/sources.json) mapeia origens e hashes. As cópias
originais continuam no disco e as duas fontes históricas já rastreadas permanecem
como registros da entrega anterior. Não se confundiu código com produtos gerados.

## Verificações e limites

```powershell
python -m unittest discover -s tests -v
python scripts/smoke_menu_preparation.py
git diff --check
```

O smoke usa pesos reais CPU e scores sintéticos explicitamente identificados,
13 linhas/12 sequências distintas, CV 2×1, hold-out 25%, RF 3 árvores, KNN 2
vizinhos, MLP 4 unidades/2 épocas e AG de uma geração, população 4. É teste de
software. O segundo preparo sem labels reaproveita duas sequências em cache.
`--download-weights` permite o primeiro download se o cache local não existir.

A implementação não modifica encoder/pooling, dados originais, descritores,
defaults dos regressores, operadores/fitness/AD, protocolo experimental ou
comparabilidade externa. Não implementa tuning nem reproduz integralmente o
artigo. Recompilação das apresentações/LaTeX históricos depende de seus runtimes
registrados e não foi executada. Evidências efetivas e limitações de ambiente
ficam em [validation.md](validation.md).
