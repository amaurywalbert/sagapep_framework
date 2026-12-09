# SAGAPEP v0.7.0 — Complete Thesis Baseline (registro histórico)

A consolidação atual é a [baseline v0.8.2](../baseline_v082.md). Este documento
preserva a identidade e os contratos da publicação histórica v0.7.0.

A **SAGAPEP v0.7.0 foi a versão-base completa e oficial da tese** de doutorado em Ciência
da Computação. Implementa descoberta computacional de peptídeos com surrogates
de regressão estáticos, Algoritmo Genético (AG) e avaliação externa de docking.
Consolida todos os módulos operacionais e a validação externa exploratória,
antes da introdução de mecanismos adaptativos. A **v0.6.0 — Thesis Static Baseline**
permanece preservada como baseline estática histórica no commit
`84f0a9abcec6e62d54ef1fb8ca905443eb35d784`.
O estimador e o Domínio de Aplicabilidade (AD) permanecem congelados durante a
busca; importar docking não ajusta modelos nem retroalimenta o treinamento.

## Identidade e preservação

| Campo | Referência |
| --- | --- |
| Nome | SAGAPEP v0.7.0 — Complete Thesis Baseline |
| Tag anotada | `v0.7.0` |
| Integração | [PR #8](https://github.com/amaurywalbert/sagapep_framework/pull/8), `codex/external-validation-complete` → `main` |
| Candidato auditado inicial | `650e9deb6a780083c36639b9d1e6bb3579b3f1e7`, confirmado no GitHub em 26/10/2026; não substitui a identidade final da tag |
| Commit exato publicado | `b925d3a50b2c10c149372f54c04756aafaf62ec3`; confirme com `git rev-parse 'v0.7.0^{}'` |
| Publicação efetiva | `2026-10-26T19:04:32Z` (26/10/2026, 16:04:32 em Brasília), verificada no `published_at` da [release estável](https://github.com/amaurywalbert/sagapep_framework/releases/tag/v0.7.0) |
| CI do PR final | [40380538991](https://github.com/amaurywalbert/sagapep_framework/actions/runs/40380538991), head `4086bb7`: 212 aprovados por sistema, Linux/Windows Python 3.11 |
| CI da integração | [40382756573](https://github.com/amaurywalbert/sagapep_framework/actions/runs/40382756573), commit `b925d3a`: 212 aprovados por sistema, zero falhas/ignorados |
| Ambiente e evidências | Manifesto da release, [registro de validação](../validation.md) e seções abaixo |

Tag anotada e release estável foram confirmadas no GitHub. O hash e a data acima
foram registrados em `main` após a publicação; a tag não foi modificada.
As notas e o manifesto externo à árvore Git registram a identidade e as evidências.
Comparações futuras devem recuperar essa tag, em vez da ponta móvel de `main`.

As versões `v0.3.0`, `v0.4.0`, `v0.5.0` e `v0.6.0` permanecem preservadas. A v0.5.0 aponta
para `621fdf86ac2e0f56ff666e9dd9b8221c5be02430`; sua implementação não recebe o
código posterior com o mesmo número. A v0.6.0 reúne persistência de docking,
planejamento e interfaces, preservando o método científico anterior. A v0.7.0
acrescenta a exploração externa consolidada e a apresentação dos modelos, sem
mudar esse método. O documento histórico da v0.6.0 é recuperável por sua tag.

O manifesto externo registra a integração, o commit da tag, a publicação real,
o CI de cada commit e os hashes das evidências. A conclusão documental posterior
à publicação pode ser registrada em `main` na mesma entrega; não modifica a tag
nem o código científico publicado. O changelog da tag conserva o estado conhecido
ao congelar a árvore; o fechamento efetivo fica na release e no registro de `main`.

## Componentes e interfaces implementados

| Responsabilidade | Implementação/interface |
| --- | --- |
| Preparação, auditoria e descritores | `data.py`, `descriptors.py`; CLI `prepare` |
| Treinamento, CV e catálogo persistente | `surrogates.py`, `training.py`, `registry.py`; `train`, `models` |
| Busca genética e domínio | `ga.py`, `domain.py`, `optimization.py`; `ga` |
| Composição dos três módulos | `workflow.py`; `pipeline` |
| Importação e validação externa | `external_import.py`, `external_discovery.py`, `external_validation.py`; `validate-external` |
| SQLite, protocolos e submissões | `docking_schema.py`, `docking_repository.py`, `docking_services.py`; comandos `docking-*` |
| Operação interativa | `interactive` e seus adaptadores para a CLI; sete opções principais |

O [README](../../README.md) apresenta os comandos; a [arquitetura](../architecture.md)
detalha entradas, saídas e persistência. No menu, 6 concentra validação externa
e 7 gerencia o banco. Há ajuda, retorno, cancelamento e confirmação antes de
processamento ou escrita. CLI e menu reutilizam os mesmos serviços.

## Contratos experimentais congelados

| Contrato | Comportamento e referência |
| --- | --- |
| Dados | Sequências exatas, limpeza auditada, conflitos explícitos e identidade SHA-256. A base UESB tem 295 observações versionadas. |
| Representações | AAC, AAL, CKSNAP e CKSAAGP, com definição, dimensão e ordem próprias do projeto; [metodologia](../static_baseline.md). |
| Surrogates | BR, RF, KNN, SVM/SVR e MLP disponíveis; grade padrão BR/RF/KNN/SVM. Defaults e normalização são os anteriores. |
| Treinamento | CV padrão 10×10, seed 42, teste reservado opcional fora da seleção e ajuste final separado. Seleção usa métricas de validação. |
| AG | Defaults: população 50, torneio 3, 50 gerações, cruzamento 1,0, mutação 0,30, comprimentos 2–10, dez execuções e seed 42. |
| Domínio e rankings | Vizinho no espaço padronizado, limiar de percentil 95, fitness penalizado fora do AD e previsão bruta preservada. Top 10 usa todos os candidatos elegíveis avaliados. |
| Docking externo | Associação por sequência/escopo explícito; previsões congeladas; referência rank 1. Métricas formais dependem de comparabilidade documentada; campos `exploratory_*` permitem exploração separada; [contrato](../external_validation.md). |
| Persistência | Protocolos/campanhas, jobs, poses, fontes, referências e submissões auditáveis; [manual SQLite](../docking_repository.md). |

A descrição completa dos operadores, seeds derivadas, representações, critérios
de seleção e fórmulas das métricas está em [static_baseline.md](../static_baseline.md).
Essa referência integra o protocolo da baseline, inclusive suas limitações.

O planejamento deduplica globalmente o FASTA e mantém associações por modelo.
TXT só é gerado para modelos com candidatos `NEW` ou `OTHER_PROTOCOL`, na ordem
do rank original, sem linhas vazias ou duplicação interna. `AVAILABLE`, `SUBMITTED`
e `REVIEW_REQUIRED` não entram. Sem pendências, não há pasta de TXT. Planejar
não altera o SQLite nem registra um envio ao HPEPDOCK.

O padrão de interface HPEPDOCK/ITScore é **UNVERIFIED**, sem receptor inventado.
Reutilização de um protocolo incompleto exige a mesma campanha declarada;
isso não demonstra equivalência com o treinamento. A aplicação verifica o
contrato informado, sem certificar a veracidade científica da declaração.

A CLI mantém `--analysis-mode strict` como padrão; os três caminhos do menu 6
oferecem `exploratory`. A análise separa todos os pares modelo/sequência (A) do
Top 10 final de peptídeos (B), registra cobertura, domínio, rankings, concordância,
indefinições e gráficos individuais/agregados. O gráfico
`figures/top10_exploratory_models_rmse.png` e o arquivo
`external_validation_top10_models_rmse.csv` ordenam até dez modelos pelo RMSE
exploratório finito já calculado em A, com n>0 e desempate por config/model_id.
Não substituem a seleção do treinamento nem comprovam superioridade entre
amostras diferentes. Algoritmo, representação, configurações e hiperparâmetros
são recuperados dos metadados persistidos, mantendo IDs e fontes auditáveis.

## Dados e fixtures recuperáveis pela tag

| Arquivo | Identidade SHA-256 e alcance |
| --- | --- |
| `data/base_uesb.csv` | `a9aa325a6f5e927a63b2620b3333add6ec6a640a20fc6afb837ff79b1b26f5bc`; 295 observações, sem adicionar a 296ª mencionada na monografia. |
| `examples/alternative_peptides.csv` | `fa7491096d55a716857c7b07437eac354ca41bd9edc1896269b7eb05ff9574b8`; demonstração sintética de outro alvo e maximização. |
| `examples/hpepdock/BR_AAL.tar.gz` | `a1fd4c37cd5707b5fbbef442817cff8453e0c660c90374064af5ca991982c43e`; retorno real, 10 sequências e 1.000 poses, sem prova automática de comparabilidade. |
| `tests/fixtures/hpepdock/native.out` | `c66dd14a3082327485c8f3e30d87f22e70756706481c06e330855a254f66c91e`; fixture para contratos de importação, não experimento biológico. |

Oito matrizes em `data/processed/` permitem conferir AAC, AAL, CKSNAP:1–5 e
CKSAAGP:1. Não há matriz histórica externa para CKSAAGP:2–5. Demais fixtures
sintéticas são construídas pelos testes e identificadas como tal. Os seis
pacotes históricos descritos na [auditoria SQLite](../docking_registry_validation.md)
não estão todos versionados: sua repetição depende da preservação externa das fontes.

Modelos e resultados locais não fazem parte automaticamente da release. Para
reutilizá-los, preserve bundles, metadados, dados, configurações e versões das
bibliotecas; joblib deve vir de fonte confiável. O banco operacional pode receber
novas importações após a publicação, sem mudar o código congelado da baseline.
Use `docking-backup` e os snapshots da validação; não confunda o estado atual do
banco com o estado de um experimento anterior.

## Ambiente e reprodução

Ambiente local auditado: Windows, Python 3.11.9, NumPy 2.4.6, pandas 3.0.5,
scikit-learn 1.9.1, SciPy 1.17.1, matplotlib 3.11.2 e joblib 1.6.0. As dependências
declaradas são NumPy>=1.26, pandas>=2.1,<3.1, scikit-learn>=1.5, SciPy>=1.11,
tabulate>=0.9, matplotlib>=3.9 e joblib>=1.3. O build exige setuptools>=68.
As faixas não são ampliadas nesta consolidação; pandas 3.1 permanece excluído.
O CI valida
Linux e Windows com Python 3.11. As dependências do pacote aceitam faixas; a
reprodução numérica requer as versões registradas no manifesto de publicação e
nos artefatos, não apenas as bibliotecas mais recentes. Compatibilidade do bundle
exige a mesma versão de scikit-learn usada para persistir o modelo.

```powershell
git clone https://github.com/amaurywalbert/sagapep_framework.git
cd sagapep_framework
git fetch origin --tags
git checkout v0.7.0
git rev-parse 'v0.7.0^{}'
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m sagapep --version
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
git diff --check
```

O repositório exige acesso autorizado enquanto privado. No Linux, use
`.venv/bin/python`. Em ambientes Windows isolados que bloqueiem arquivos
temporários do sistema, direcione `TMP` e `TEMP` para uma pasta de testes em
`results/`, sem desabilitar checkpoints ou asserções. Um teste de links simbólicos
pode ser ignorado por falta de privilégio; ele deve ser contado separadamente.

Fluxos reduzidos opcionais para estudos posteriores, com saídas novas. Estes
comandos treinam modelos e **não foram executados nesta publicação**:

```powershell
python -m sagapep pipeline --config examples/quick.json --output results/thesis_quick
python -m sagapep pipeline --config examples/alternative.json --output results/thesis_alternative
python -m sagapep interactive
```

`python` representa o ambiente instalado. Quick usa CV 2×1, RF de 20 árvores e
AG curto; alternative usa dados sintéticos e maximização. Nenhum dos dois é a
grade científica integral. Para os módulos independentes, catálogo, importação,
planejamento, submissões, validação por arquivos/SQLite e backup, siga os comandos
do [README](../../README.md), do [menu](../interactive.md) e do [manual](../docking_repository.md),
substituindo os caminhos ilustrativos pelos artefatos realmente produzidos.
`examples/original.json` descreve a grade padrão, cuja execução integral exige
um estudo próprio e não foi repetida para publicar esta consolidação.

## Evidências de validação e alcance

Esta publicação executou 212 testes locais: 211 aprovados, um ignorado por
privilégio Windows de links simbólicos, zero falhas, em 115,727 s. O CI do head
final do PR e do commit integrado aprovou 212 em cada sistema, sem ignorados.
A candidata de 23/10/2026 também executou 212 testes (211 aprovados e um ignorado
localmente); o CI daquele commit aprovou 212 em cada sistema. A auditoria final
de publicação, seus smoke tests e o CI do novo commit são discriminados no
[registro de validação](../validation.md) e no manifesto da release. As contagens
anteriores são históricas; não validam automaticamente commits posteriores.
As categorias não devem ser confundidas:

- **Automatizados:** descritores, dados, defaults, CV, persistência, seeds, domínio,
  rankings, importação, transações, idempotência, referências e cancelamento.
- **Integração:** equivalência CLI/menu e arquivos/SQLite, inclusive CSVs e figuras;
  testes proíbem ajuste de modelos e novas previsões durante validação externa.
- **Comparação determinística histórica da v0.6.0:** v0.5.0 contra v0.6.0, no mesmo
  ambiente; 11 tabelas e previsões persistidas dos cinco algoritmos exatamente
  iguais. Ensaio AAC, CV 2×1, dois AGs por modelo, população 12 e três gerações;
  RF de quatro árvores e MLP de quatro unidades/duas épocas só nesse ensaio.
- **Auditorias de docking:** o pacote versionado comprova leitura de 10 sequências
  e 1.000 poses e reimportação idempotente. O registro histórico de seis pacotes
  descreve 60 sequências/6.000 poses; não representa novo docking nesta release.
- **Experimentos completos:** esta consolidação não repete a grade integral,
  não realiza novo docking, síntese ou ensaio biológico. Resultados sintéticos
  dos testes não são estimativas de desempenho científico real.

O script de comparação é `scripts/compare_static_baseline.py`. Os registros
históricos da v0.6.0 ficam em `results/thesis_v060_audit_20261021/`; as auditorias
da candidata 0.7.0 estão em `results/exploratory_v070_audit_20261023/` e
`results/external_labels_audit_20261023/`. A publicação final usa
`results/release_v070_audit_20261026/`, sem novo treinamento comparativo ou docking.
Essas pastas são ignoradas pelo Git. A release anexa uma síntese verificável, sem
incluir bancos operacionais, caches ou modelos volumosos. Os relatórios anteriores
continuam identificados em [validation.md](../validation.md) e `docs/history/`.
O registro distingue arquivos mantidos nos caminhos originais de cópias históricas
recuperadas com SHA-256 idêntico. O responsável confirmou a remoção intencional de
dez TXT e a preservação das cópias separadamente; isso não altera a identidade da tag.

## Limitações e evolução posterior

CV por sequência não controla homologia. Seleção e AG podem favorecer extremos;
o AD não fornece incerteza calibrada. A cobertura de docking é parcial e orientada
pelos candidatos selecionados, sem permitir inferência temporal de degradação.
ITScore não é energia livre experimental nem demonstra afinidade, atividade
biológica ou eficácia. Essas limitações permanecem parte da referência estática.

Não estão implementados aprendizagem ativa, meta-aprendizado, atualização
adaptativa dos surrogates, aquisição automática de dados nem docking automático.
Futuras versões poderão incorporar essas estratégias em branches e versões próprias.
As comparações futuras deverão usar `v0.7.0` como referência imutável completa,
preservando contratos ou
declarando explicitamente as diferenças experimentais. A release permanece
congelada, sem alterações retroativas de dados, modelos, tags ou resultados.

## Próximos módulos de pesquisa e fluxo de desenvolvimento

Somente planejamento futuro, sem novas classes, interfaces ou módulos nesta entrega:

- **Meta-Learning:** aproveitamento de conhecimento entre tarefas, alvos ou cenários.
- **Active Learning:** aquisição de peptídeos para avaliação externa pelo oráculo de docking.
- **Atualização adaptativa dos surrogates:** incorporação controlada de observações,
  com versões de modelos e rastreabilidade.
- **Seleção adaptativa:** informação preditiva, diversidade e incerteza quando disponível.
- **Avaliação comparativa:** estudos contra a baseline estática congelada na v0.7.0.

A `main` continua como branch principal de desenvolvimento. Cada recurso será
implementado em branch específica, com testes, documentação e versionamento
semântico próprios. Alterações metodológicas precisam ser explícitas e autorizadas.
Cada experimento registrará versão exata, dados, modelos, parâmetros, sementes e
procedimentos, preservando a rastreabilidade das comparações e a v0.6.0 histórica.
