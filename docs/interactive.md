# Menu interativo: navegação e revisão de usabilidade

Na baseline **1.1.0**, como introduzido no desenvolvimento 0.10.0, a opção **2 → 3 — ESM-2 8M** prepara embeddings com ou
sem scores, preservando IDs, posições e duplicatas. Os modos 1 (todos os
descritores tradicionais) e 2 (seleção existente) permanecem disponíveis.
CPU/lote/cache têm padrões visíveis, com personalização opcional. A conclusão
informa shape, cache e a pasta diretamente utilizável em `train --prepared`.
Veja o [roteiro completo, artefatos e navegação](artifacts_and_preparation.md).

Na versão 0.8.2, o menu 4 mostra Python/scikit-learn ativos, modelos
cadastrados/associados/compatíveis, IDs aptos e motivos dos incompatíveis. A
opção 3 permite escolher o treinamento se houver mais de um compatível. A
seleção 2+2 e a seleção por IDs mantêm suas regras; a prévia e a execução usam
ModelCatalog. [Diagnóstico de base_lhs e ambiente correto](model_selection.md).

Desde o desenvolvimento 0.8.1, a opção 2 preserva monômeros admitidos com a política
zero_vector em AAL/CKSNAP/CKSAAGP, mantendo AAC normal. A mensagem e o resumo
mostram contagem e política; representações padrão e híbridas funcionam sem
selecionar apenas AAC. Veja o [passo a passo de base_lhs](singleton_policy.md).

No desenvolvimento 0.8.0 foi acrescentado **8 — Construir e gerenciar datasets**:
gerar, listar, consultar status, exportar pendentes, finalizar, planejar avaliações
e importar resultados. Formulários de escrita exibem resumo e confirmação negativa
por padrão; cancelamento e correção de campos usam os mesmos serviços da CLI.
Métodos disponíveis: lhs/random; preset article-296 ou custom. Quantidades,
comprimentos, seed, alocação JSON, raiz, banco e protocolo são configuráveis.
Os formulários científicos listam CSVs válidos de data/ e data/datasets/ e
continuam aceitando qualquer caminho explícito. As opções 1–7 são preservadas.
Menu 7 → 8 solicita destino do backup antes de migrar um banco antigo.
Detalhes e limites: [Dataset Builder](dataset_builder.md).

Execute `python -m sagapep interactive`. A CLI continua disponível integralmente
para automação; o menu apresenta escolhas e encaminha às mesmas operações.
Interface consolidada na **v0.7.0 — Complete Thesis Baseline**, preservando os
fluxos introduzidos na v0.6.0 e incluindo os modos strict/exploratory, descrita em
[thesis_baseline.md](thesis_baseline.md). Os registros de desenvolvimento abaixo
conservam versões, contagens e limitações da época, sem representar nova execução.

No planejamento 7 → 3, FASTA e CSVs permanecem globais; TXT é adicional e só é
gerado para modelos com docking realmente pendente. Sem pendências não há pasta
de TXT. Os detalhes e os hashes estão no [manual do banco](docking_repository.md).

## Diagnóstico e cobertura das operações

A inspeção inicial encontrou validação SQLite em dois lugares (6 → 3 e 7 → 5),
encerramento do Python após tarefas, ausência de saída principal explícita,
IDs solicitados antes de mostrar registros, consulta extensa em JSON, parâmetros
avançados sempre solicitados no fluxo por arquivos e importação/SQLite com opções
relevantes da CLI inacessíveis. O rótulo “Atualizar estado” escondia registro de
envios e escolha de referência; a inicialização não tinha entrada no menu.

A matriz abaixo registra o diagnóstico usado na implementação. Banco padrão:
`storage/docking_registry.sqlite`; operações SQLite aceitam outro caminho.

| Operação / CLI | Caminho anterior → atual | Dados indispensáveis | Opcionais relevantes e descoberta | Ajuste |
| --- | --- | --- | --- | --- |
| Pipeline / `pipeline` | 1 → 1 | CSV, colunas, objetivo, modelos e descritores | Defaults da biblioteca; AG, runs/seed; saída e JSON base/CV/hiperparâmetros em etapa avançada | Resumo e confirmação; todos os modelos escolhidos pelo usuário, como no pipeline personalizado anterior. |
| Preparação / `prepare` | 2 → 2 | CSV e colunas | Dataset preparado, representações, saída/JSON base | Confirma antes de gravar cache. |
| Treinamento / `train` | 3 → 3 | Dados, algoritmos e representações | Preparado, saída, JSON base, CV, fração de teste, hiperparâmetros, seed | Mantém parâmetros complementares opcionais. |
| Catálogo / `models` | 4 → 4 | Catálogo | Local padrão; IDs/metadados já persistidos | Exibe modelos antes da seleção. |
| AG / `ga` | 4 → 4 | Dados e catálogo compatível | 2+2, IDs ou todos; preparado, saída, runs/seed e AG avançado | Prévia usa o catálogo existente e pasta temporária; confirmação antes da busca. |
| Experimento padrão / `pipeline` | 5 → 5 | Dados e colunas | Defaults reais; saída/JSON base e ajustes explícitos opcionais | Informa processamento e pede confirmação. |
| Validação rápida / `validate-external --files` | 6 → 1 mantido | Retorno HPEPDOCK | Descoberta por sequências exatas e seleção explícita em ambiguidades | Exibe experimento e limite descritivo antes de confirmar. |
| Validação avançada / `validate-external --files` | 6 → 2 mantido | Experimento e arquivos | Mapeamento, protocolo, catálogo, poses, K, limiar e saída | Etapa avançada opcional; correção de um campo preserva os outros. |
| Validação SQLite / `validate-external --database` | 6 → 3 e 7 → 5 → somente 6 → 3 | Banco, experimento e protocolo | Experimentos/protocolos listados; catálogo, poses, K, limiar e saída opcionais | Mostra cobertura e revisão antes de confirmar; remove duplicação. |
| Consulta / `docking-info` | 7 → 1 mantido | Banco existente | Sequência, alvo, protocolo, estado e exportação da consulta | Resumo legível primeiro; detalhes/proveniência são escolha explícita. |
| Importação / `docking-import` | 7 → 2 mantido | Arquivos ou diretórios, banco e protocolo | Pastas incluem subpastas; protocolos cadastrados/JSON; mapeamento e poses esperadas | Lista expandida, quantidade de arquivos, idempotência e confirmação antes de escrever. |
| Planejamento / `docking-plan` | 7 → 3 mantido | Experimento e protocolo; caminho do banco | Seleção por número/caminho, saída | Exibe contagens e FASTA; nunca registra envio. |
| Registro / `docking-submit` | Oculto em 7 → 4 → 7 → 4 próprio | Sequências ou Top 10, protocolo, PLANNED/SUBMITTED, justificativa | Experimento preserva proveniência; subset explícito e job opcional | Separa registrar de atualizar; explica envio manual. |
| Atualização / `docking-status` | Agrupada em 7 → 4 → 7 → 5 | Submissão, estado e justificativa | Lista sequência, alvo, job, estado e data; job opcional | Mostra registro atual e mudança; COMPLETED continua condicionado ao serviço. |
| Referência / `docking-select-reference` | Oculta em 7 → 4 → 7 → 6 | Par sequência/protocolo, avaliação e justificativa | Exibe todas as avaliações, scores, poses, datas e escolha atual | Sem ID padrão nem escolha por melhor score; mantém histórico. |
| Backup / `docking-backup` | 7 → 6 → 7 → 7, modo 1 | Banco e destino | Nova pasta exclusiva; API de backup existente | Explica cópia restaurável e confirma destino. |
| Exportação / `docking-export` | 7 → 6 → 7 → 7, modo 2 | Banco e destino | Tabelas CSV e manifesto existentes | Distingue análise de restauração; não sobrescreve resultados. |
| Inicialização / `docking-init` | Sem acesso → 7 → 8 | Caminho de destino | Verificação de integridade se já existir | Banco válido é verificado somente leitura; criar/migrar exige confirmação. |

Não há um interpretador genérico de flags no menu. Opções históricas de reprodução
(`legacy_main`, como `--skip-cv`) continuam na CLI e não ganham uma segunda rota
interativa. Flags especializadas não expostas, como políticas de limpeza, podem
ser configuradas em JSON nos módulos que aceitam essa base ou usadas diretamente
na CLI. O JSON base não substitui os campos escolhidos explicitamente no assistente.

## Estrutura final

```text
SAGAPEP — Framework de Descoberta de Peptídeos
1 — Executar pipeline completo
2 — Preparar dados e descritores
3 — Treinar modelos surrogate
4 — Executar AG com modelos treinados
5 — Experimento padrão
6 — Validar surrogates (HPEPDOCK, CSV ou SQLite)
7 — Gerenciar banco de peptídeos e docking
8 — Construir e gerenciar datasets
0 — Sair
? — Ajuda

6 — Validação externa dos surrogates
1 — Validar com arquivo HPEPDOCK (modo rápido)
2 — Validar com arquivos HPEPDOCK/CSV (modo avançado)
3 — Validar usando o banco SQLite
0 — Voltar
? — Ajuda

7 — Banco de peptídeos e docking
1 — Consultar banco e estatísticas
2 — Importar resultados HPEPDOCK/CSV
3 — Planejar novas submissões
4 — Registrar peptídeos planejados ou enviados
5 — Consultar e atualizar submissões
6 — Selecionar avaliação de referência
7 — Backup e exportação
8 — Inicializar ou verificar banco
0 — Voltar
? — Ajuda
```

O menu principal reaparece após as tarefas. Enter encerra no principal e retorna
na tela de modos após uma validação; não repete a operação anterior. Na primeira
entrada de validação, o modo rápido continua sendo o padrão. `0` volta nas listas
ou sai no principal; em campos, use `voltar`/`cancelar` para abandonar a operação.
`sair` encerra de qualquer pergunta. EOF e Ctrl+C encerram sem iniciar nova tarefa.
Um processamento já confirmado pode ter produzido artefatos ou concluído arquivos
anteriores: cancelar não desfaz transações já confirmadas pelo serviço.

`?` explica a operação atual, dados, resultado e se há escrita. Confirmações têm
resposta padrão **não**. Parâmetros avançados só aparecem quando solicitados.
Após erro da CLI, o resumo permite corrigir um campo sem descartar os demais.

## Escolhas contextuais e cuidados científicos

Experimentos completos são listados nas raízes padrão (`FrameworkConfig.output`
e `results`), com identificação, data, modelos e pasta. Use um número, caminho
manual ou `r` para outra raiz. Cópias em `database_snapshot` não são oferecidas
como experimentos originais. Não há seleção automática pelo experimento mais recente.

Protocolos cadastrados aparecem antes da pergunta, com ID, alvo, método, função
de pontuação, status de verificação, escopo/campanha e indicação do padrão salvo.
A lista informa explicitamente quando o banco ainda não tem protocolos. Escolha
um ID, um JSON existente ou `P`; `L` reapresenta a lista e `?` explica os comandos.
IDs inexistentes recebem diagnóstico de ID, sem serem tratados como arquivos.

O padrão inicial `P` é HPEPDOCK/ITScore **UNVERIFIED**, sem receptor, alvo,
configurações ou comparabilidade presumidos. Enter o seleciona nos campos
obrigatórios. A interface pede a campanha, que pode ficar vazia: sem campanha,
resultados exigem revisão para reutilização automática. Uma campanha declarada
mantém somente o reuso permitido pelo serviço no mesmo fingerprint e escopo.
Use um JSON com os dados reais quando forem conhecidos; o padrão não documenta
configurações ausentes. Em validação com protocolo opcional (6 → 2), Enter ou `N`
mantém a ausência de declaração, mesmo havendo padrão salvo.

`D ID`, por exemplo `D 2`, propõe um protocolo cadastrado como padrão daquele
banco. Após confirmação negativa por padrão, grava apenas uma preferência de
interface em `<banco>.protocol-default.json`, fora do Git. Nas próximas operações
obrigatórias, Enter usa esse ID. Não há escolha automática por data, quantidade
de protocolos ou score. A preferência persiste independentemente da confirmação
posterior da importação, pois sua gravação tem confirmação própria. Para retornar
ao padrão inicial, remova somente esse arquivo de preferência com a sessão fechada;
`P` também pode ser usado em qualquer seleção individual.

O arquivo guarda ID, fingerprint e escopo. Se não corresponder ao banco atual ou
estiver inválido, a interface avisa e exige escolha explícita, sem trocar de
protocolo silenciosamente. Selecionar, listar ou cancelar sem confirmar `D ID`
não cria preferência, banco ou protocolo. A definição armazenada é preservada
integralmente e materializada em JSON temporário durante a chamada à CLI.
Nenhuma dessas escolhas acrescenta evidência científica ou modifica o SQLite.
O exemplo `examples/docking_protocol.json` continua disponível e requer campanha
real declarada. A CLI continua aceitando `--protocol` explicitamente.

Submissões e avaliações são mostradas antes de IDs. Selecione a linha pelo número
ou use `id:ID` para indicar o ID explicitamente. IDs numéricos fora do intervalo de
linhas também são reconhecidos quando inequívocos; conflitos exigem linha exata.
Nenhuma operação de escrita usa ID 1 fixo; um padrão de protocolo cadastrado exige
escolha e confirmação do usuário. A seleção de referência não ordena
nem escolhe automaticamente por score favorável.

A prévia SQLite conta sequências únicas do experimento e consulta `reference` no
serviço existente, sem calcular métricas ou carregar modelos. A CLI valida o
contrato completo depois da confirmação. Sem comprovação de comparabilidade,
saídas descritivas continuam possíveis, mas métricas preditivas ficam indefinidas.

## Acompanhamento da validação

Após confirmar, a validação SQLite informa seis etapas: consulta e auditoria do
docking; leitura dos artefatos e carregamento dos modelos; conferência das
previsões/domínio e associação dos scores; gravação de tabelas e hashes; figuras
e relatório; snapshot auditável. A validação por arquivos tem as cinco primeiras
etapas. Mostra também sequências/poses recuperadas, pares associados e tempo total.

Os lotes de carregamento e conferência dos modelos mostram `concluídos/total` e percentual
no máximo uma vez a cada 15 segundos, além da conclusão de cada lote. O percentual
é do lote, não uma estimativa de duração da validação inteira. Contagens avançam
somente depois de cada item terminar; uma leitura ou cálculo individual demorado
mantém a última mensagem visível até concluir. As mensagens são liberadas para
o terminal imediatamente, sem listar cada modelo, arquivo ou sequência.

O acompanhamento usa o callback `status` já existente, sem gravar tempo ou
progresso nos CSVs, figuras, métricas ou snapshots científicos. Interromper um
lote não o apresenta como concluído. O protocolo padrão permanece preservado.

## Exemplo de fluxo no terminal

```text
Operação: 4
  → informe os dados e o catálogo
  → consulte modelos; escolha 2+2, IDs ou todos do treinamento compatível
  → reveja os parâmetros e confirme o AG

Operação: 7 → 3
  → escolha banco, experimento e protocolo
  → confirme o planejamento somente leitura
  → consulte AVAILABLE / SUBMITTED / NEW / OTHER_PROTOCOL / REVIEW_REQUIRED
  → abra o docking_pending.fasta indicado e faça a submissão manual

Operação: 7 → 4
  → escolha as sequências e o protocolo
  → declare SUBMITTED, informe o job e justifique
  → confirme somente se o envio manual já ocorreu

Operação: 7 → 2
  → informe um arquivo ou a pasta dos retornos (inclui subpastas)
  → confira a lista de arquivos compatíveis e selecione o protocolo
  → use parâmetros avançados somente se necessário
  → confirme a importação e confira o resumo

Operação: 7 → 1
  → consulte estatísticas e avaliações
Operação: 7 → 6
  → se houver réplicas, compare as avaliações e selecione uma com justificativa

Operação: 6 → 3
  → escolha banco, experimento e protocolo
  → confira a cobertura prévia e confirme a validação
  → consulte relatório e snapshot na nova pasta de saída
Operação: 0
```

Detalhes dos serviços, estados e backup: [docking_repository.md](docking_repository.md).
Contratos científicos e comparabilidade: [external_validation.md](external_validation.md).

## Evidências e limites da revisão

Antes das mudanças: **116 testes aprovados**, em 67,994 s no Windows/Python 3.11,
registrados em `results/menu-ux-baseline-tests.log`. A branch estava limpa e
sincronizada com `origin/codex/docking-registry`, no commit `1bfe7e2`.

Na revisão integral do menu: **144 testes executados e aprovados**, em 78,056 s, incluindo
28 novos testes de usabilidade. Log: `results/menu-ux-full-tests.log`.
`python -m sagapep --help`, `--version` (SAGAPEP 0.5.0), compilação dos módulos,
conferência dos links locais dos seis documentos e `git diff --check` concluídos.
O teste de subprocesso exercita a entrada real de terminal; os demais testes de
interação usam mocks ou SQLite temporário para evitar novo processamento científico.

Arquivos de interface: `interactive.py`, novos `interactive_context.py`,
`interactive_workflows.py` e `interactive_docking.py`. Testes atualizados:
`test_consolidation.py`, `test_docking_repository.py`, `test_external_discovery.py`,
`test_interactive_catalog.py` e `test_interactive_validation.py`; novos
`test_interactive_ux.py` e `interactive_test_support.py`. Documentos: README,
arquitetura, manual do banco, validação externa, este guia e CHANGELOG.

Os roteiros antigos foram atualizados nas expectativas de navegação, confirmação,
opções avançadas, saída e encaminhamento pela CLI. As verificações numéricas de
métricas/figuras foram mantidas. A prévia de catálogo usa preparação temporária, com testes
que exigem remoção da pasta e impedem cache persistente em cancelamentos.

A suíte nova testa subprocesso de terminal real, sete entradas, três modos de
validação, ausência de duplicação no banco, ajuda, retorno, EOF/Ctrl+C, escolhas
por número/caminho, protocolos completos, submissões, referências, cancelamentos,
correção parcial, parâmetros avançados e equivalência CLI/menu com SQLite temporário.
As comparações exigem igualdade de CSV científicos e hashes das figuras, preservação
dos modelos e ausência de novas chamadas a treinamento/previsão na validação.

Nenhuma fórmula, regra de protocolo/reuso, transação, esquema, algoritmo ou default
científico foi alterado. Não houve novo docking nem treinamento científico integral.
Dados externos às raízes configuradas exigem caminho manual ou outra raiz; o menu
não tenta descobrir arquivos em todo o computador nem certificar declarações científicas.

Na importação **7 → 2**, pastas são expandidas recursivamente para os formatos
suportados antes da confirmação. Arquivos não relacionados são ignorados pela
extensão; arquivos com extensão compatível ainda precisam passar pelo parser.
Detalhes e comportamento em erros: [docking_repository.md](docking_repository.md).

A extensão para diretórios acrescenta nove testes de descoberta, ordem, caminhos
sobrepostos, formatos, erros recuperáveis, importação em lote, idempotência e
cancelamento. Execução local: 153 testes, 152 aprovados e um ignorado porque a
conta Windows não pode criar links simbólicos; sem falhas. Esse teste permanece
disponível para ambientes com a permissão necessária. Log:
`results/directory-import-full-tests.log` (72,572 s). CLI, versão, compilação e
`git diff --check` também conferidos. Parser, protocolo e transações não mudaram.

A seleção de protocolos acrescenta 13 regressões em `test_interactive_protocols.py`:
padrão inicial, lista e IDs, JSON com espaços, confirmação/persistência por banco,
preferência inválida ou obsoleta, cancelamento, seleção opcional e falha de escrita.
A importação confirmada pelo padrão conserva UNVERIFIED, REVIEW_REQUIRED sem
campanha e separação entre campanhas declaradas. A suíte completa executou
**166 testes em 78,841 s: 165 aprovados e um ignorado** pela falta de privilégio
Windows para criar links simbólicos, sem falhas. Log:
`results/protocol-default-full-tests.log`. É validação de software e preservação
dos contratos existentes; não documenta um novo protocolo experimental nem nova
evidência de comparabilidade.

O acompanhamento por etapas e contagens dos modelos executou **169 testes em
78,083 s: 168 aprovados e um ignorado**, pela mesma restrição de links simbólicos
no Windows. Log: `results/validation-progress-only-full-tests.log`; arquivos
temporários em `results/test-tmp`, dentro do isolamento. Três testes do progresso
conferem limite de mensagens em lotes rápidos, contagens periódicas em lotes
demorados e ausência de conclusão falsa após interrupção. As regressões de
validação conferem cinco/seis etapas e conservam equivalência exata dos CSVs e
figuras entre arquivos, SQLite, CLI e menu. Protocolo padrão, exemplo JSON e
testes de protocolos permanecem iguais ao commit `f0865e6`. Compilação, versão
0.5.0 e `git diff --check` conferidos. Sem nova execução de docking ou estudo
experimental.

## Análise externa exploratória — 0.7.0

Os três caminhos do menu 6 apresentam a escolha do modo: **1 — Exploratória
completa (padrão)** ou **2 — Validação científica confirmada**. Enter escolhe 1;
0 retorna. A opção 6 → 3 mostra banco, experimento e protocolos antes da escolha;
um único protocolo cadastrado pode ser reutilizado com Enter sem alterar seus
campos/evidências. A prévia informa sequências, modelos e pares recuperáveis.
Parâmetros avançados continuam opcionais (K, limiar explícito e saída).

Exploração calcula diferenças numéricas, rankings e gráficos mesmo sem prova de
comparabilidade. As colunas oficiais continuam exigindo o contrato científico.
O terminal informa métricas/estatísticas definidas e indefinidas dos conjuntos
completo e Top 10, número de figuras e caminhos. Nenhum modo executa novo docking,
treinamento ou inferência. A CLI mantém **strict** como padrão; scripts que queiram
explorar precisam informar `--analysis-mode exploratory` explicitamente.

Detalhes: [validação externa](external_validation.md). O comportamento descritivo
histórico acima corresponde à baseline v0.6.0 ou à escolha strict.

## Nova base auditada na baseline 1.1.0

Os menus 2 e 3 listam `base_uesb_296`, estado `EXTERNAL_WITH_DUPLICATES`,
e mostram o aviso antes da confirmação. O CSV conserva 296 linhas;
o treinamento usa as 295 sequências após a auditoria existente. A extração
bruta ESM-2 mantém todas as 296 posições. [Detalhes](datasets/base_uesb_296.md).
A seleção de BR, RF, KNN, SVM/SVR e MLP permanece livre.
