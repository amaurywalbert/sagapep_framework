# SAGAPEP Framework

**SAGAPEP v0.8.2 — Dataset Builder and Scientific Baseline Consolidation**
consolida construção de datasets Random/LHS, política de monômeros e diagnóstico
de seleção de modelos. Identidade oficial: tag anotada `v0.8.2` e
[GitHub Release](https://github.com/amaurywalbert/sagapep_framework/releases/tag/v0.8.2).
O [contrato da baseline 0.8.2](docs/baseline_v082.md) reúne escopo, reprodução,
compatibilidade e limites. A v0.7.0 permanece como referência histórica imutável.
Consulte também o [manual do Dataset Builder](docs/dataset_builder.md).

Seleção de modelos agora mostra ambiente ativo, compatibilidade e treinamentos.
Os bundles operacionais auditados registram scikit-learn 1.8.0; um ambiente 1.9.1
é incompatível com esses bundles. Use o ambiente registrado no treinamento,
sem editar modelos ou repetir o treino. [Diagnóstico e instruções para base_lhs](docs/model_selection.md).

```powershell
python -m sagapep dataset-generate --method lhs --preset article-296 --dataset-id lhs_article --seed 42
python -m sagapep dataset-generate --method random --preset article-296 --dataset-id random_article --seed 42
python -m sagapep dataset-status --dataset-id lhs_article
python -m sagapep dataset-list
```

Ambos os presets geram 296 sequências distintas sem scores. Na preparação de
monômeros admitidos, AAC permanece normal e AAL/CKSNAP/CKSAAGP usam `zero_vector`,
conforme comunicação direta do autor fornecida pelo responsável pelo projeto.
Os híbridos também funcionam; [política e compatibilidade](docs/singleton_policy.md).
Bancos SQLite
v1 exigem backup antes da migração: `docking-init --backup-dir PASTA`.

## Baseline histórica v0.7.0

A v0.7.0 consolidou o framework completo e estático da tese. Sua
[release](https://github.com/amaurywalbert/sagapep_framework/releases/tag/v0.7.0)
foi publicada em 26/10/2026, com tag anotada no commit
`b925d3a50b2c10c149372f54c04756aafaf62ec3`; o manifesto anexo registra a auditoria.
A validação externa
oferece `--analysis-mode exploratory` para cálculos numéricos auditados mesmo sem
comparabilidade comprovada. A CLI mantém `strict` como padrão; o menu 6 oferece
exploração como primeira opção. Métricas oficiais permanecem separadas das
colunas `exploratory_*`; veja o [contrato dos modos](docs/external_validation.md).
As figuras e tabelas identificam algoritmo e atributos, mantendo os IDs para
auditoria. A exploração também gera automaticamente o gráfico e o CSV dos até
dez menores RMSE exploratórios de modelos do conjunto completo, separados do
Top 10 de peptídeos por modelo; detalhes no mesmo contrato.
Esta versão usa `pandas>=2.1,<3.1`; a série 3.1 exige auditoria de compatibilidade
das rotinas históricas de leitura de sequências antes de ser habilitada.

A **SAGAPEP v0.7.0 — Complete Thesis Baseline** preserva a referência histórica
anterior à consolidação 0.8.2 e aos mecanismos adaptativos.
A referência de reprodução é a tag anotada `v0.7.0`. O
[documento da baseline](docs/thesis_baseline.md) reúne contratos, dados, ambiente,
evidências e limites. O commit e a data efetiva de publicação são registrados nas
[notas da release](https://github.com/amaurywalbert/sagapep_framework/releases/tag/v0.7.0)
e no manifesto externo à árvore Git. A v0.6.0 permanece como baseline estática
histórica, recuperável por sua própria tag. Todas as tags publicadas são imutáveis.

O SAGAPEP é um framework científico modular para descoberta computacional de
peptídeos. Modelos surrogate de regressão estimam uma variável-alvo e orientam um
Algoritmo Genético (AG); os candidatos podem ser avaliados posteriormente por
docking molecular externo. A implementação atual usa **surrogates estáticos**:
os modelos e o Domínio de Aplicabilidade (AD) permanecem congelados durante a busca.

O framework separa os scores observados no treinamento, os scores previstos pelos
surrogates, o fitness utilizado pelo AG e os scores de docking externo. Convergência
computacional e melhora prevista não comprovam atividade biológica ou afinidade.

## Arquitetura e funcionalidades

A análise dos resultados já disponíveis e a seção científica **Resultados e
Discussão** estão em [analises/resultados_discussao](analises/resultados_discussao/README.md).
O material reúne inventário, comparação com Silva et al. (2024), cálculos
reproduzíveis, figuras, rastreabilidade e lacunas experimentais. Essa documentação
foi desenvolvida na candidata 0.7.1 e incorporada à consolidação 0.8.2. As evidências
atuais não demonstram meta-aprendizado, aprendizagem ativa ou superioridade em
orçamento equivalente, e a análise externa mantém caráter exploratório.

A revisão retrospectiva das três campanhas em `results/scientific_baseline_review/`
é trabalho local em andamento, separado da release. Não é um manuscrito validado
ou publicado; seus dados, figuras preliminares e logs não são distribuídos.

```mermaid
flowchart LR
  D[CSV: sequência e alvo observado] --> P[1. Preparação e descritores]
  P --> T[2. Treinamento e catálogo]
  T --> G[3. AG com modelos persistidos]
  G --> R[Rankings e Scientific Report]
  R --> V[4. Validação externa]
  H[Retorno HPEPDOCK ou CSV] --> V
  H --> S[Repositório SQLite e submissões]
  R --> S
  S --> V
```

Os quatro módulos funcionam separadamente. A CLI, o menu interativo e os adaptadores
históricos acessam os mesmos componentes. Estão implementados:

- Auditoria e limpeza de CSV, descritores AAC, AAL, CKSNAP e CKSAAGP e cache verificável.
- BR, RF, KNN, SVM/SVR e MLP; CV repetida, teste reservado opcional e ajuste final separado.
- Persistência de modelos/AD, histórico de treinamento e seleção por RMSE de validação.
- AG com sementes reproduzíveis, avaliação em lote, domínio e rankings por sequência exata.
- Importação nativa de retornos HPEPDOCK, métricas formais condicionadas à comparabilidade e análise numérica exploratória separada,
  relatórios, figuras e manifestos com hashes.
- Repositório SQLite incremental, planejamento de submissões e referências
  auditáveis; FASTA geral único e TXT somente para modelos com docking pendente.

Detalhes e contratos: [arquitetura](docs/architecture.md) e
[baseline estática](docs/static_baseline.md).

## Requisitos e instalação

Python 3.11 ou superior. O CI usa Python 3.11; as versões efetivas de Python e das
bibliotecas ficam registradas em cada experimento. A partir da raiz do repositório:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m sagapep --help
```

Nos exemplos seguintes, `python` representa o interpretador desse ambiente. Em
Linux/macOS use `.venv/bin/python`. Não é necessário instalar um servidor de docking.
Bundles joblib devem vir de ambiente confiável e exigem a mesma versão de
scikit-learn registrada no treinamento.

## Início rápido

```powershell
python -m sagapep pipeline --config examples/quick.json
python -m sagapep interactive
```

`quick.json` é uma demonstração reduzida: CV 2×1, oito modelos, RF com 20 árvores,
uma execução curta do AG e teste reservado de 20%. **Não reproduz o protocolo
integral**. `examples/original.json` mantém a grade padrão para uma reprodução
integral; `examples/alternative.json` demonstra outro alvo e maximização com dados
sintéticos. As configurações reduzidas não alteram os defaults da biblioteca.

## Execução dos módulos

```powershell
# 1. Preparar a base e suas representações
python -m sagapep prepare --data data/base_uesb.csv

# 2. Treinar e consultar os modelos persistidos
python -m sagapep train --config examples/quick.json
python -m sagapep models --catalog results/quick/models

# 3. Executar o AG usando o catálogo compatível
python -m sagapep ga --config examples/quick.json

# 4. Importar o retorno externo e localizar o experimento
python -m sagapep validate-external --files "results/hpepdock/BR_AAL.tar.gz"
```

`--prepared PASTA` reutiliza um dataset auditado nos módulos independentes.
`--model-ids ID1,ID2` seleciona modelos explícitos; `--all-trained` usa todos os
modelos do treinamento compatível mais recente. A seleção automática padrão usa
os dois melhores simples e dois melhores híbridos do mesmo treinamento.
Representações personalizadas podem exigir IDs ou `--all-trained`.

O objetivo salvo no dataset/modelo governa o AG; não é inferido do sinal do score.
As opções completas estão em `python -m sagapep COMANDO --help`.
O pipeline prepara a entrada e utiliza `OUTPUT/models`; `--catalog` e `--prepared`
são opções dos módulos independentes, não do pipeline.

## Menu interativo

| Opção | Ação |
| --- | --- |
| 1 | Executar pipeline completo: modelos, descritores e AG personalizados. |
| 2 | Preparar dados e descritores. |
| 3 | Treinar modelos surrogate. |
| 4 | Executar AG com modelos treinados: seleção 2+2, IDs ou todos do treinamento compatível. |
| 5 | Experimento padrão, aplicado à base informada. Pode ser demorado. |
| 6 | Validar surrogates: HPEPDOCK rápido, arquivos avançados ou SQLite. |
| 7 | Gerenciar banco: consultar, importar, planejar, registrar/atualizar envios, selecionar referências, backup e integridade. |
| 8 | Construir e gerenciar datasets: Random/LHS, listagem, status, exportação, planejamento, importação e finalização. |

Todas as operações retornam ao menu; `0` volta ou sai, `?` mostra ajuda e
`voltar`/`cancelar` abandona um formulário. `sair`, EOF e Ctrl+C encerram a sessão.
Enter na tela de retorno não repete a tarefa. Processamento e alterações persistidas
exigem confirmação, com resposta padrão negativa.

Experimentos, protocolos e registros são apresentados antes da escolha; caminhos
manuais com espaços continuam aceitos. A opção 4 apresenta os modelos antes do AG.
Na opção 6, o modo rápido procura correspondências exatas e exige escolha explícita
se houver ambiguidade. SQLite mostra cobertura prévia; parâmetros técnicos ficam
em etapas avançadas opcionais. Validação está exclusivamente no menu 6.
Veja a [navegação e os exemplos de interação](docs/interactive.md).

## Banco incremental de docking

O SQLite preserva peptídeos, poses, protocolos e proveniência dos retornos externos.
O planejamento posterior ao AG evita envios repetidos para o mesmo protocolo,
conservando as associações a todos os modelos. Réplicas exigem escolha explícita;
protocolos incompletos ficam restritos à campanha declarada. Copie
[o exemplo de protocolo](examples/docking_protocol.json) e informe sua campanha.

No menu interativo, a escolha de protocolo já mostra a lista do banco, com ID,
alvo, método, pontuação, verificação e escopo. **Enter** usa o padrão inicial
HPEPDOCK/ITScore (`UNVERIFIED`); informe a campanha quando solicitado. Use um ID
da lista ou um JSON existente para outro protocolo. `D ID` (ex.: `D 2`) permite
salvar, após confirmação, um protocolo cadastrado como padrão daquele banco;
`L` reapresenta a lista. Sem campanha declarada, resultados do padrão exigem
revisão para reutilização automática. Na validação com protocolo opcional,
Enter mantém a ausência de declaração.

Durante a validação, o terminal mostra a etapa atual, contagens de modelos
concluídos e o tempo decorrido. As contagens aparecem a cada 15 segundos
entre modelos concluídos e ao final de cada lote, sem listar cada sequência.

```powershell
python -m sagapep docking-import --files examples/hpepdock/BR_AAL.tar.gz --protocol protocolo.json
# Também aceita uma pasta inteira, incluindo subpastas
python -m sagapep docking-import --files "C:\Resultados HPEPDOCK" --protocol protocolo.json
python -m sagapep docking-plan --experiment results/modular/optimization_ID --protocol protocolo.json
python -m sagapep docking-info --database storage/docking_registry.sqlite
python -m sagapep validate-external --experiment results/modular/optimization_ID --database storage/docking_registry.sqlite --protocol protocolo.json
python -m sagapep docking-backup --output results/docking_backups
```

O padrão é `storage/docking_registry.sqlite`; `--database` altera o caminho.
Planejar/exportar não registra envio. Use `docking-submit` após a submissão manual.
A validação usa previsões congeladas e gera um snapshot auditável. Consulte o
[manual](docs/docking_repository.md) para estados, referências, backup e restauração.

## Resultados e interpretação

```text
results/modular/
  datasets/<dataset>_<hash>/       # dados auditados e atributos
  models/<model_id>/              # metadata.json e model.joblib
  training_<id>/                 # CV, trained_models.csv e relatório
  optimization_<id>/             # AG independente, rankings e figuras
  pipeline_<id>/                 # execução integrada e subpasta training/
results/external_validations/
  external_validation_<id>/      # poses, peptídeos, métricas, fontes e relatório
```

Os nomes incluem UTC e identificadores únicos. `trained_models.csv` é o histórico
cronológico dos modelos concluídos; `surrogate_cv_summary.csv` é ordenado por RMSE.
`ga_evaluations.csv` distingue previsão bruta, fitness e aceitação no AD. O Top 10
considera todos os candidatos elegíveis avaliados, não apenas a população final.
Sequências distintas permanecem distintas mesmo com descritores ou scores iguais.

Sem protocolo de comparabilidade, o modo `strict` apresenta scores, previsões,
domínio e gráficos descritivos; métricas formais ficam indefinidas. O modo
`exploratory` acrescenta diferenças, erros e correlações numericamente elegíveis
em campos próprios, sem comprovar equivalência com o treinamento. O alvo é a
pose de rank 1 quando sua equivalência com o treinamento está documentada.
ITScore não é energia livre experimental. Consulte os
[formatos, métricas e contratos de saída](docs/external_validation.md).

## Reprodutibilidade e validação

Recupere o código exato da baseline completa:

```powershell
git clone https://github.com/amaurywalbert/sagapep_framework.git
cd sagapep_framework
git checkout v0.7.0
git rev-parse 'v0.7.0^{}'
python -m pip install -e .
python -m sagapep --version
```

```powershell
python -m unittest discover -s tests -v
git diff --check
```

Preserve configurações, sementes, fonte dos dados, catálogo e versões das bibliotecas.
Hashes verificam integridade, mas não substituem a proveniência experimental.
Resultados gerados ficam em `results/`, ignorados pelo Git; dados de referência e
o pacote HPEPDOCK usado na integração são versionados intencionalmente.
Bases SQLite operacionais, outros pacotes HPEPDOCK e modelos não distribuídos
precisam ser preservados separadamente para reproduzir experimentos específicos.

O [registro de validação](docs/validation.md) diferencia testes automatizados,
smoke tests, comparações determinísticas e auditorias de resultados externos.
O [relatório da v0.5.0](docs/consolidation.md) preserva a auditoria anterior;
as evidências e a identidade atuais estão na [baseline da tese](docs/thesis_baseline.md).

## Documentação complementar

| Documento | Finalidade |
| --- | --- |
| [Complete Thesis Baseline v0.7.0](docs/thesis_baseline.md) | Referência oficial completa da tese, reprodução e identidade de publicação. |
| [Arquitetura](docs/architecture.md) | Módulos, dependências e contratos de persistência. |
| [Baseline estática](docs/static_baseline.md) | Protocolo científico atual e limitações. |
| [Validação externa](docs/external_validation.md) | Docking, comparabilidade, métricas e uso. |
| [Repositório de docking](docs/docking_repository.md) | SQLite, protocolos, planejamento, submissões e backup. |
| [Validações executadas](docs/validation.md) | Evidências e registros históricos identificados. |
| [Auditoria HPEPDOCK de 21/10/2026](docs/hpepdock_diagnostico_2026-10-21.md) | Análise dos resultados locais anteriores à consolidação. |
| [Contribuição](CONTRIBUTING.md) | Branches, PRs, preservação científica e publicações. |
| [Changelog](CHANGELOG.md) | Mudanças e versões. |

## Limitações e próximos passos

A CV por sequência não controla homologia; selecionar o melhor resultado na mesma
CV pode gerar otimismo. O AD restringe distâncias no espaço de descritores e não
fornece incerteza calibrada. O ranking geral retém a previsão elegível mais favorável
entre modelos, sem consenso. Docking dos candidatos selecionados não constitui
avaliação aleatória da população nem demonstra degradação ao longo das gerações.

Aprendizagem ativa, meta-aprendizado, atualização online e outras estratégias
adaptativas estão fora desta implementação. Futuras versões devem compará-las
com esta baseline sem alterar retrospectivamente seus dados ou protocolo.

## Histórico de versões

`v0.3.0` identifica a baseline modular inicial; `v0.4.0` acrescenta importação nativa
HPEPDOCK. A [v0.5.0](https://github.com/amaurywalbert/sagapep_framework/releases/tag/v0.5.0)
consolida as interfaces, as correções de engenharia e a documentação, preservando
as tags anteriores. A v0.6.0 integra o banco de docking, o planejamento e as
interfaces consolidadas como referência histórica da tese. A v0.7.0 consolida
todos esses módulos e a validação exploratória como baseline completa oficial.
Consulte o [CHANGELOG.md](CHANGELOG.md) e o
[relatório de consolidação](docs/consolidation.md).
