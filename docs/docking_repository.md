# Repositório persistente de peptídeos e docking

Na candidata 0.8.0, o esquema v2 permite sequências unitárias. Migração de banco
existente exige `docking-init --backup-dir PASTA`, com backup SQLite consistente,
hash e integridade antes de alterar tabelas. IDs e relações são preservados;
a migração v1 permanece imutável. Guarde a cópia v1 para executar a baseline antiga.
`docking-import` e `docking-submit` aceitam `--min-residues 1` explicitamente;
o padrão histórico continua dois. O [Dataset Builder](dataset_builder.md) usa
esses serviços para avaliações independentes do AG, sem banco/parser alternativo.

Serviço introduzido na **v0.6.0 — Thesis Static Baseline** e consolidado na
**v0.7.0 — Complete Thesis Baseline**. Identidade da publicação,
reprodução e limites em [thesis_baseline.md](thesis_baseline.md). O esquema SQLite
permanece na revisão 1. O banco operacional evolui separadamente do código
congelado: preserve protocolo, fontes, backup e snapshots de cada comparação.

O SQLite acumula resultados externos e evita submissões redundantes após o AG.
Não altera treinamento, descritores, modelos, AD, população, fitness, sementes ou
rankings. Não acessa o servidor HPEPDOCK. O catálogo de surrogates continua em
`registry.py`; este banco é um serviço transversal de dados de docking.

## Esquema e integridade

O padrão é `storage/docking_registry.sqlite`; todos os comandos aceitam
`--database CAMINHO`. Usa somente `sqlite3`, sem ORM ou dependências novas.

| Tabela | Responsabilidade e restrições |
| --- | --- |
| `peptides` | ID, sequência canônica exata UNIQUE, comprimento e criação UTC. AAG e GAA são distintos. |
| `docking_protocols` | Fingerprint, escopo, método, score, alvo, verificação, JSON completo e criação. UNIQUE(fingerprint,scope). |
| `docking_jobs` | Origem, ID externo, protocolo, estado e datas. UNIQUE(origem,ID externo,escopo). |
| `docking_evaluations` | Uma sequência por job; score de rank 1, número de poses e hash do conteúdo. Réplicas entre jobs permanecem independentes. |
| `docking_poses` | UNIQUE(avaliação,rank); ranks inteiros 1–100, scores finitos, ligante e JSON com todos os campos importados. |
| `import_history` | Cada tentativa, arquivo, SHA-256, estado, contagens e auditoria/erros. |
| `evaluation_sources` | Liga cada avaliação às importações de origem, inclusive reempacotamentos equivalentes. |
| `reference_selections` / `reference_history` | Referência atual e histórico de escolhas justificadas. |
| `candidate_origins` | Experimento, modelo, representação, rank Top 10, previsão e data; hashes do Top 10 e experiment.json. |
| `submissions` / `submission_history` | Sequência, protocolo, job opcional, estado e histórico de atualizações justificadas. |

Versão do esquema: 1, independente da versão do pacote. `application_id`
identifica o banco; `user_version` governa as migrações incrementais em
`docking_schema.py`. Cada migração é aplicada numa transação. Migrações futuras
devem acrescentar um número novo, manter as anteriores e exigir backup prévio.
Banco estranho, incompleto ou mais recente é rejeitado sem migração destrutiva.

Chaves estrangeiras ficam habilitadas em todas as conexões. Constraints e índices
protegem sequências, poses, protocolos, jobs e estados. Escritas usam
`BEGIN IMMEDIATE`, commit/rollback por operação e `busy_timeout=10000` ms.
Cada arquivo importado é uma operação: se o terceiro falhar, os dois anteriores
continuam válidos e a falha fica registrada; nenhuma inserção parcial do terceiro
permanece. Consultas, planejamento e snapshots usam transações de leitura.

No Windows 11, use disco local, mantenha transações curtas e feche as conexões
antes de mover/restaurar arquivos. Evite pastas sincronizadas e rede para o banco
ativo. Não há conexão global nem WAL ativado pela aplicação; conexões são fechadas
explicitamente, inclusive no backup. Ao expirar o timeout, corrija a contenção e
repita a operação. O CI cobre Windows e Linux com Python 3.11.

## Identidade dos protocolos

No menu, a lista de protocolos cadastrados precede a seleção. Enter nos campos
obrigatórios oferece HPEPDOCK/ITScore não verificado e pede a campanha. `D ID`
permite confirmar um cadastrado como padrão das próximas operações daquele banco;
salva somente uma preferência em arquivo separado do SQLite. `P` escolhe o padrão
inicial nesta operação, `L` atualiza a lista, e JSONs completos continuam aceitos.
O padrão não declara receptor nem equivalência com o treino. Veja os comandos e
a persistência da preferência em [interactive.md](interactive.md).

Copie [o exemplo incompleto](../examples/docking_protocol.json) e defina um
`campaign_id` próprio para a campanha real. Não reutilize o identificador de
exemplo entre campanhas diferentes. Os campos experimentais conhecidos ficam
no JSON: receptor e preparação, cadeia, alvo, sítio/restrições, versão, função de
pontuação, parâmetros e preparação dos peptídeos. Campos adicionais também entram
no fingerprint; documente toda configuração que altere resultados.

O fingerprint é SHA-256 de JSON UTF-8, chaves ordenadas, sem espaços, sem NaN.
Campos de controle (`verification_status`, `verification_evidence`, `campaign_id`)
e de comparação com treinamento (`comparable_to_training`, `comparability_evidence`,
`reference_definition`, `target_column`, `objective`) não definem a identidade
experimental. Todos os demais campos declarados entram, inclusive `parameters`.
Não se infere equivalência somente por receptor ou função de pontuação.

`UNVERIFIED` é o padrão. Com campanha declarada, reutiliza resultados apenas
nesse mesmo escopo e fingerprint; outra campanha não os recebe como AVAILABLE.
Sem `campaign_id`, consultas continuam possíveis, mas resultados ficam
REVIEW_REQUIRED e não entram na validação automática. Declare a campanha desde a
importação para permitir validação descritiva. Não preencha campos desconhecidos
por suposição nem reimporte o mesmo conteúdo sob outro protocolo.

Para declarar `VERIFIED`, forneça valores reais para `method`, `software_version`,
`scoring_function`, `target_name`, `receptor_sha256` (64 caracteres hexadecimais
minúsculos do receptor preparado), `receptor_chain`, `receptor_preparation`,
`binding_site`, `peptide_preparation`, `parameters` (objeto JSON) e
`verification_evidence`. Declare explicitamente quando não há restrição espacial
ou parâmetro adicional. `receptor_pdb_id` e outras configurações podem ser adicionados.
O programa verifica declarações; a evidência precisa de revisão científica humana.
Protocolos verificados têm escopo global e não provam comparabilidade com o treino.

`source_origin` opcional distingue provedores com IDs coincidentes; na ausência,
a origem é o método importado (HPEPDOCK no parser nativo). Um mesmo job da mesma
origem/escopo não pode ser atribuído a protocolos diferentes.

Comparabilidade com o treinamento continua exigindo o contrato de
[external_validation.md](external_validation.md). ITScore armazenado não autoriza
automaticamente `comparable_to_training=true`.

## Importação incremental

```powershell
python -m sagapep docking-init --database storage/docking_registry.sqlite
python -m sagapep docking-import --database storage/docking_registry.sqlite --files examples/hpepdock/BR_AAL.tar.gz --protocol protocolo.json
python -m sagapep docking-import --database storage/docking_registry.sqlite --files job2.tar.gz job3.tar.gz --protocol protocolo.json --expected-poses 100
python -m sagapep docking-import --database storage/docking_registry.sqlite --files "C:\Resultados HPEPDOCK" --protocol protocolo.json
```

`docking-import` também cria um banco novo. Reutiliza `external_import.import_poses`,
incluindo limites, caminhos seguros, CRC e identidade explícita, sem extrair arquivos.
Aceita os formatos existentes e `--mapping` quando necessário. Isola os jobs na
persistência; a validação direta conserva a rejeição de campanhas sobrepostas.

`--files` também aceita diretórios, misturados ou não com arquivos individuais.
Percorre todas as subpastas e seleciona `.tar.gz` (inclusive `.tar(1).gz`), `.out`,
`.pdb` e `.csv`, em ordem determinística. Outros formatos, links simbólicos e
junções internos são ignorados; caminhos sobrepostos não são processados duas vezes.
Uma pasta vazia ou sem formatos compatíveis gera erro antes de abrir/criar o banco.
Escolha uma pasta de resultados do mesmo protocolo; CSV/PDB continuam sujeitos
às exigências de identidade e mapeamento do importador existente.

No **menu 7 → 2**, informe a pasta em “Arquivo ou diretório de docking”. A interface
mostra todos os arquivos encontrados e sua quantidade antes da confirmação.
Cancelar não cria banco nem registra importações. A lista confirmada é enviada
como arquivos explícitos: arquivos acrescentados posteriormente à pasta não entram
silenciosamente na execução. Mantém rollback por arquivo e interrupção no primeiro
erro, preservando as importações anteriores já confirmadas.

SHA-256 identifica conteúdo idêntico com outro nome. Tentativas DUPLICATE não
adicionam avaliações/poses. Reempacotamentos do mesmo job são comparados por
sequência, ranks, scores, ligantes e demais campos estruturados; equivalentes
acrescentam somente proveniência. Mudanças de protocolo/mapeamento de conteúdo já
importado são rejeitadas. Conflitos do mesmo job revertem o arquivo novo inteiro.
Sem ID externo explícito, usa identidade sintética baseada no conteúdo.

Jobs distintos podem conter a mesma sequência. Nenhuma avaliação é sobrescrita
ou agregada. A referência principal é sempre a pose de rank 1, independentemente
do menor valor numérico ou da média. Todas as poses ficam preservadas.

## Planejamento e proveniência dos candidatos

```powershell
python -m sagapep docking-plan --experiment results/modular/optimization_ID --database storage/docking_registry.sqlite --protocol protocolo.json
```

Cada execução cria pasta própria em `results/docking_plans` (ou `--output`). Lê
o Top 10 e deduplica somente sequências exatas. `associations_json` conserva todos
os modelos, representações, ranks, previsões e hashes de origem.

| Classificação | Condição e ação |
| --- | --- |
| AVAILABLE | Avaliação única elegível ou referência explicitamente selecionada. Exporta em docking_available.csv. |
| SUBMITTED | Registro ativo SUBMITTED ou PLANNED do mesmo protocolo; submission_states distingue os estados. Não exporta como novo. |
| NEW | Sem avaliação/submissão correspondente. Entra nos pendentes. |
| OTHER_PROTOCOL | Avaliações de outro protocolo/escopo. Entra nos pendentes para o solicitado. |
| REVIEW_REQUIRED | Réplicas sem escolha, protocolo sem campanha ou submissão em revisão. Não entra nos pendentes. |

Saídas: `docking_plan.csv`, `docking_pending.csv`, `docking_pending.fasta`,
`docking_available.csv`, `docking_plan_report.md` e manifesto com protocolo,
proveniência e hashes. FASTA inclui experimento, modelos e fingerprint.
Planejar não modifica o banco nem cria banco inexistente. Não altera o AG.

O menu **7 → 3** e a CLI `docking-plan` também geram automaticamente um TXT por
`model_id` que tenha pelo menos um candidato realmente pendente, na pasta
`docking_pending_by_model/`. Cada TXT contém somente sequências pendentes daquele
modelo, uma por linha em UTF-8, sem
cabeçalho, scores, linhas em branco ou repetições. A ordem segue os ranks do Top
10 original, mesmo quando as linhas do CSV estão fora de ordem. Modelos sem
pendências, inclusive sem candidatos no Top 10, não geram arquivo. Nenhum TXT
vazio é criado. Se não houver modelos com pendências, a pasta dos TXT também não
é criada e o relatório/terminal informam: “Nenhum modelo possui peptídeos pendentes
de docking.” Reutilizar a raiz de saída cria uma nova pasta de planejamento;
arquivos de execuções anteriores permanecem preservados e não entram na saída atual.

A seleção é exatamente a do FASTA existente: apenas `NEW` e `OTHER_PROTOCOL`.
Uma sequência compartilhada aparece no TXT de cada modelo que a selecionou.
Para submeter candidatos de vários modelos juntos, use **`docking_pending.fasta`**,
que continua deduplicado globalmente. Exportar os TXT não registra submissão.

Os nomes usam o ID persistido, normalizado quando necessário para impedir
caminhos externos, nomes reservados e colisões, inclusive por diferenças de
maiúsculas no Windows. O manifesto preserva os campos anteriores e registra em
`pending_by_model` somente os TXT efetivamente gerados, com `model_id`, `path`
relativo, `n_sequences` e `sha256`. Os caminhos/hashes também entram em `files`.
O relatório inclui uma tabela com modelo, quantidade e arquivo, permitindo
identificar nomes normalizados.
Ao concluir, o terminal informa pasta, FASTA, diretório dos TXT quando existente,
quantidade real de arquivos TXT e pendentes distintos. Sem arquivos, informa que
não foi necessário gerar TXT. Até dez modelos com pendências, mostra as
contagens individuais; acima disso, indica a tabela completa do relatório.

## Registrar e acompanhar submissões

```powershell
python -m sagapep docking-submit --protocol protocolo.json --sequences AAG GAA --external-job-id JOB_REAL --reason "Envio manual confirmado"
python -m sagapep docking-submit --protocol protocolo.json --experiment results/modular/optimization_ID --sequences AAG GAA --status PLANNED --reason "Reserva explícita"
python -m sagapep docking-status --submission-id 1 --status SUBMITTED --external-job-id JOB_REAL --reason "Envio manual confirmado"
python -m sagapep docking-status --submission-id 1 --status FAILED --reason "Falha informada pelo operador"
```

Todos aceitam `--database`. `--experiment` registra a proveniência dos candidatos
escolhidos no Top 10; omitindo `--sequences`, registra todo o Top 10 deduplicado.
Revise o planejamento antes. Exportar CSV/FASTA nunca executa esse registro.
Submissões ativas duplicadas são rejeitadas; atualize pelo ID.

Estados: PLANNED, SUBMITTED, COMPLETED, FAILED, REVIEW_REQUIRED. Somente resultados
válidos do mesmo job permitem COMPLETED. A importação conclui automaticamente os
registros daquele job e sequência; não conclui outras réplicas ou outro alvo.
Sem ID externo no envio, associe-o posteriormente com docking-status e só então
registre COMPLETED, se o resultado já estiver importado. São declarações locais,
sem comunicação com o servidor.

## Consultas, réplicas e referência

```powershell
python -m sagapep docking-info --database storage/docking_registry.sqlite
python -m sagapep docking-info --sequence PYRYFRYFPF
python -m sagapep docking-info --protocol-id 1 --status SUBMITTED
python -m sagapep docking-info --target "Nome da proteína" --output results/docking_queries
python -m sagapep docking-select-reference --evaluation-id 12 --reason "Seleção após revisão documentada"
```

O JSON contém contagens, integridade, protocolos, sequências, avaliações, estados,
origens, réplicas e importações. `--output` exporta a consulta numa pasta nova.
Réplicas exigem escolha explícita: nenhum critério favorece o melhor score, o
primeiro ou o último job. Alterar a referência exige justificativa e preserva
seu histórico e todas as avaliações originais.

## Validação externa pelo SQLite

```powershell
python -m sagapep validate-external --experiment results/modular/optimization_ID --database storage/docking_registry.sqlite --protocol protocolo.json
python -m sagapep validate-external --experiment results/modular/optimization_ID --files examples/hpepdock/BR_AAL.tar.gz --protocol protocolo.json
```

As fontes são mutuamente exclusivas. SQLite exige experimento e protocolo; não
aceita remapeamento na consulta. Recupera sequências do experimento e referências
elegíveis. Cobertura parcial é explicitada por modelo. Ausentes e réplicas
ambíguas ficam excluídas e listadas no snapshot. Sem resultado elegível, informa
ausência de dados sem gerar métricas. Use docking-info para diagnosticar réplicas.

As duas fontes convergem para o mesmo DataFrame e código de estatísticas,
métricas, associações e figuras. Usa `ga_evaluations.csv` e bundles congelados.
Sem comparabilidade documentada, métricas preditivas ficam indefinidas e saídas
descritivas continuam disponíveis para campanhas identificadas.

`database_snapshot/` congela poses, IDs das avaliações, scores, protocolo/fingerprint,
jobs, referência escolhida, arquivos de origem/hashes, data da consulta e exclusões.
Copia configuração, previsões e tabelas do experimento e protocolo da validação.
`manifest.json` verifica os arquivos; `external_validation.json` identifica o
snapshot e as avaliações. Atualizar o banco não altera execuções anteriores.
As tabelas finais conservam os dados das figuras. Consultas não precisam dos tar.gz.

## Backup, exportação e restauração

```powershell
python -m sagapep docking-backup --database storage/docking_registry.sqlite --output results/docking_backups
python -m sagapep docking-export --database storage/docking_registry.sqlite --output results/docking_exports
```

Backup usa `Connection.backup`, nunca cópia direta do banco ativo. Verifica
`integrity_check` e `foreign_key_check`, contagens e SHA-256 da cópia. Exportação
congela todas as tabelas em CSV e manifesto, incluindo proveniência e históricos;
serve para auditoria/intercâmbio. Restauração operacional usa o backup SQLite.
Mantenha cópias também em outro dispositivo/local controlado pelo responsável.

Para restaurar: encerre processos que usem o destino, confira o SHA-256 do backup
com o manifesto e escolha um caminho novo, preservando o banco anterior:

```powershell
Get-FileHash -Algorithm SHA256 results/docking_backups/docking_backup_ID/docking_registry.sqlite
Copy-Item -LiteralPath results/docking_backups/docking_backup_ID/docking_registry.sqlite -Destination storage/restored_registry.sqlite
python -m sagapep docking-info --database storage/restored_registry.sqlite
```

Não sobrescreva destino existente. Compare integridade e contagens antes de usar
`--database storage/restored_registry.sqlite`. Preserve os tar.gz separadamente:
o banco armazena scores e identidade, não as estruturas moleculares completas.
Banco operacional, sidecars, logs, saídas e backups ficam fora do Git.

## Menu e limites

Opção 7 do menu reúne oito operações, pelos mesmos comandos CLI:

1. Consultar banco e estatísticas.
2. Importar resultados HPEPDOCK/CSV.
3. Planejar novas submissões.
4. Registrar peptídeos planejados ou enviados.
5. Consultar e atualizar submissões.
6. Selecionar avaliação de referência.
7. Backup e exportação.
8. Inicializar ou verificar banco.

Validação fica exclusivamente em **6 → 3** (SQLite) ou **6 → 1/2** (arquivos).
O resumo do banco é somente leitura e não cria um banco inexistente. Submissões e
avaliações são listadas antes da escolha de IDs; não há ID padrão `1` em escritas.
O protocolo integral cadastrado pode ser escolhido sem redigitação; a interface
não acrescenta evidências de comparabilidade. Inicializar requer confirmação;
verificar um banco válido não escreve. Backup e exportação têm descrições e
destinos separados. Cancelamentos não registram envios. Consulte os
[exemplos interativos](interactive.md) e as etapas avançadas opcionais.

Resultados armazenados não provam comparabilidade com o alvo original. Não há
aprendizagem ativa, retreinamento, aquisição adaptativa nem docking automático.
Evidências executadas: [docking_registry_validation.md](docking_registry_validation.md).
