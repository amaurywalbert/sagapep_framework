# SAGAPEP v0.6.0 — Thesis Static Baseline

A **SAGAPEP v0.6.0 é a baseline estática oficial da tese** de doutorado em Ciência
da Computação. Implementa descoberta computacional de peptídeos com surrogates
de regressão estáticos, Algoritmo Genético (AG) e avaliação externa de docking.
O estimador e o Domínio de Aplicabilidade (AD) permanecem congelados durante a
busca; importar docking não ajusta modelos nem retroalimenta o treinamento.

## Identidade e preservação

| Campo | Referência |
| --- | --- |
| Nome | SAGAPEP v0.6.0 — Thesis Static Baseline |
| Tag anotada | `v0.6.0` |
| Integração | [PR #7](https://github.com/amaurywalbert/sagapep_framework/pull/7), `codex/docking-registry` → `main` |
| Commit exato | `git rev-parse 'v0.6.0^{}'`; também registrado no manifesto anexado à release |
| Publicação efetiva | `published_at` nas [notas da release](https://github.com/amaurywalbert/sagapep_framework/releases/tag/v0.6.0) |
| Ambiente e evidências | Manifesto da release, [registro de validação](validation.md) e seções abaixo |

Uma cópia da branch antes da existência da tag/release é uma candidata, não uma
publicação confirmada. O commit e a data efetivos ficam nas notas e no manifesto
externo à árvore Git, evitando alterar a própria tag para inserir seu hash.
Comparações futuras devem recuperar essa tag, em vez da ponta móvel de `main`.

As versões `v0.3.0`, `v0.4.0` e `v0.5.0` permanecem preservadas. A v0.5.0 aponta
para `621fdf86ac2e0f56ff666e9dd9b8221c5be02430`; sua implementação não recebe o
código posterior com o mesmo número. A v0.6.0 reúne persistência de docking,
planejamento e interfaces, preservando o método científico anterior.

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

O [README](../README.md) apresenta os comandos; a [arquitetura](architecture.md)
detalha entradas, saídas e persistência. No menu, 6 concentra validação externa
e 7 gerencia o banco. Há ajuda, retorno, cancelamento e confirmação antes de
processamento ou escrita. CLI e menu reutilizam os mesmos serviços.

## Contratos experimentais congelados

| Contrato | Comportamento e referência |
| --- | --- |
| Dados | Sequências exatas, limpeza auditada, conflitos explícitos e identidade SHA-256. A base UESB tem 295 observações versionadas. |
| Representações | AAC, AAL, CKSNAP e CKSAAGP, com definição, dimensão e ordem próprias do projeto; [metodologia](static_baseline.md). |
| Surrogates | BR, RF, KNN, SVM/SVR e MLP disponíveis; grade padrão BR/RF/KNN/SVM. Defaults e normalização são os anteriores. |
| Treinamento | CV padrão 10×10, seed 42, teste reservado opcional fora da seleção e ajuste final separado. Seleção usa métricas de validação. |
| AG | Defaults: população 50, torneio 3, 50 gerações, cruzamento 1,0, mutação 0,30, comprimentos 2–10, dez execuções e seed 42. |
| Domínio e rankings | Vizinho no espaço padronizado, limiar de percentil 95, fitness penalizado fora do AD e previsão bruta preservada. Top 10 usa todos os candidatos elegíveis avaliados. |
| Docking externo | Associação por sequência/escopo explícito; previsões congeladas; referência rank 1. Métricas dependem de comparabilidade documentada; [contrato](external_validation.md). |
| Persistência | Protocolos/campanhas, jobs, poses, fontes, referências e submissões auditáveis; [manual SQLite](docking_repository.md). |

A descrição completa dos operadores, seeds derivadas, representações, critérios
de seleção e fórmulas das métricas está em [static_baseline.md](static_baseline.md).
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
pacotes históricos descritos na [auditoria SQLite](docking_registry_validation.md)
não estão todos versionados: sua repetição depende da preservação externa das fontes.

Modelos e resultados locais não fazem parte automaticamente da release. Para
reutilizá-los, preserve bundles, metadados, dados, configurações e versões das
bibliotecas; joblib deve vir de fonte confiável. O banco operacional pode receber
novas importações após a publicação, sem mudar o código congelado da baseline.
Use `docking-backup` e os snapshots da validação; não confunda o estado atual do
banco com o estado de um experimento anterior.

## Ambiente e reprodução

Ambiente local auditado: Windows, Python 3.11.9, NumPy 2.4.6, pandas 3.0.5,
scikit-learn 1.9.1, SciPy 1.17.1, matplotlib 3.11.2 e joblib 1.6.0. O CI valida
Linux e Windows com Python 3.11. As dependências do pacote aceitam faixas; a
reprodução numérica requer as versões registradas no manifesto de publicação e
nos artefatos, não apenas as bibliotecas mais recentes. Compatibilidade do bundle
exige a mesma versão de scikit-learn usada para persistir o modelo.

```powershell
git clone https://github.com/amaurywalbert/sagapep_framework.git
cd sagapep_framework
git fetch origin --tags
git switch --detach v0.6.0
git rev-parse 'v0.6.0^{}'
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

Fluxos reduzidos, com saídas novas e sem substituir resultados anteriores:

```powershell
python -m sagapep pipeline --config examples/quick.json --output results/thesis_quick
python -m sagapep pipeline --config examples/alternative.json --output results/thesis_alternative
python -m sagapep interactive
```

`python` representa o ambiente instalado. Quick usa CV 2×1, RF de 20 árvores e
AG curto; alternative usa dados sintéticos e maximização. Nenhum dos dois é a
grade científica integral. Para os módulos independentes, catálogo, importação,
planejamento, submissões, validação por arquivos/SQLite e backup, siga os comandos
do [README](../README.md), do [menu](interactive.md) e do [manual](docking_repository.md),
substituindo os caminhos ilustrativos pelos artefatos realmente produzidos.
`examples/original.json` descreve a grade padrão, cuja execução integral exige
um estudo próprio e não foi repetida para publicar esta consolidação.

## Evidências de validação e alcance

A auditoria anterior ao incremento executou 179 testes: 178 aprovados, um ignorado
por permissão Windows e zero falhas. A rodada da candidata, os smoke tests e o CI
do commit final são discriminados no [registro de validação](validation.md) e no
manifesto da release. As categorias não devem ser confundidas:

- **Automatizados:** descritores, dados, defaults, CV, persistência, seeds, domínio,
  rankings, importação, transações, idempotência, referências e cancelamento.
- **Integração:** equivalência CLI/menu e arquivos/SQLite, inclusive CSVs e figuras;
  testes proíbem ajuste de modelos e novas previsões durante validação externa.
- **Comparação determinística:** v0.5.0 contra esta implementação, no mesmo
  ambiente; 11 tabelas e previsões persistidas dos cinco algoritmos exatamente
  iguais. Ensaio AAC, CV 2×1, dois AGs por modelo, população 12 e três gerações;
  RF de quatro árvores e MLP de quatro unidades/duas épocas só nesse ensaio.
- **Auditorias de docking:** o pacote versionado comprova leitura de 10 sequências
  e 1.000 poses e reimportação idempotente. O registro histórico de seis pacotes
  descreve 60 sequências/6.000 poses; não representa novo docking nesta release.
- **Experimentos completos:** esta consolidação não repete a grade integral,
  não realiza novo docking, síntese ou ensaio biológico. Resultados sintéticos
  dos testes não são estimativas de desempenho científico real.

O script de comparação é `scripts/compare_static_baseline.py`. Logs, configurações
dos smoke tests e manifests locais ficam em `results/thesis_v060_audit_20261021/`,
ignorados pelo Git. A release anexa uma síntese verificável das evidências, sem
incluir bancos operacionais, caches ou modelos volumosos. Os relatórios anteriores
continuam identificados em [validation.md](validation.md) e `docs/history/`.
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
Futuras versões poderão incorporar essas estratégias, seleção adaptativa,
atualização incremental e funções de aquisição em branches e versões próprias.
As comparações deverão usar `v0.6.0` como controle, preservando contratos ou
declarando explicitamente as diferenças experimentais. A release permanece
congelada, sem alterações retroativas de dados, modelos, tags ou resultados.
