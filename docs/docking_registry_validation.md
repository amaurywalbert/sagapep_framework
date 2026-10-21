# Validação do repositório de docking — desenvolvimento

Registro histórico anterior à publicação da v0.6.0. As versões, contagens e
referências Git abaixo descrevem aquele estágio de desenvolvimento. A auditoria
de publicação e a referência vigente estão em [thesis_baseline.md](thesis_baseline.md)
e [validation.md](validation.md), sem substituir estas evidências anteriores.

Registro de 21/10/2026, branch `codex/docking-registry`, pacote/CLI/metadados 0.5.0.
Mudanças em Unreleased; não constitui publicação de 0.6.0. A referência `main` e
o commit da tag `v0.5.0` permanecem `621fdf86ac2e0f56ff666e9dd9b8221c5be02430`.

## Contratos reaproveitados e preservação científica

Foram revisados importador, validação externa, otimização, catálogo de modelos,
CLI, menu, utilitários de artefatos, testes e documentação antes da implementação.
`external_import.import_poses` permanece o parser único; `separate_jobs=True`
acrescenta isolamento de avaliações na persistência. O padrão continua rejeitando
campanhas sobrepostas. `external_validation.validate_external` recebe o mesmo
DataFrame das duas fontes e mantém fórmulas, previsões registradas, relatórios e
figuras. `artifacts` fornece hashes, datas e pastas exclusivas.

Os módulos de preparação, descritores, treinamento, catálogo, domínio, AG e
otimização não receberam alterações. Não foram modificados dados originais,
modelos persistidos, defaults ou protocolo científico. A versão continua 0.5.0
por solicitação explícita durante desenvolvimento e testes; o incremento MINOR
fica para depois da aprovação, conforme CONTRIBUTING.md.

## Testes automatizados

Execução local concluída: **116 testes executados, 116 aprovados**, em 60,086 s
no Windows/Python 3.11. Inclui 31 testes novos do repositório e 85 regressões.
`python -m sagapep --help`, `--version` (SAGAPEP 0.5.0), compilação dos módulos
e `git diff --check` também concluídos. Log local: `results/docking-full-tests.log`.

A suíte nova usa bancos temporários e cobre criação/reabertura, integridade,
foreign keys, sequências exatas (incluindo NA, AAG e GAA), protocolos, ranks,
scores finitos, jobs, réplicas, escolha de referência e seus históricos,
rollback integral de arquivo conflitante, SHA-256 e reempacotamentos, planejamento
somente leitura, proveniência por modelo, estados, cancelamentos e roteamento do menu.

Também testa backup online com uma escrita não confirmada em outra conexão,
restauração integral por tabela, exportação/hashes, cobertura parcial, comparabilidade
indefinida e ausência de resultados. Alterações de score armazenado são detectadas
antes da validação. Um teste determinístico compara as saídas do AG com a mesma seed
antes/depois de operações no banco. As regressões anteriores continuam na suíte.

No Windows, a primeira execução no sandbox bloqueou substituições atômicas dos
testes existentes. As execuções completas seguintes usam o mesmo Python 3.11 do
ambiente `.venv`, fora do sandbox, sem alterar o código de treinamento por causa
dessa restrição. Os testes também identificaram e corrigiram fechamento explícito
de conexão no backup, necessário para liberar arquivos no Windows.

## Pacote real e equivalência das fontes

`examples/hpepdock/BR_AAL.tar.gz`: 10 sequências, 10 avaliações, 1.000 poses,
ranks 1–100. Referências confirmadas: PYRYFRYFPF = -242.056;
PYRYFRYFGF = -251.078. Reimportar o mesmo conteúdo, inclusive com outro nome,
não altera peptídeos, avaliações ou poses.

O teste de equivalência usa esse pacote real e previsões/bundles congelados de
fixture. Não afirma comparabilidade do protocolo real com o treinamento original.
Sob um contrato sintético explícito, compara exatamente todas as colunas dos
CSV de peptídeos, métricas e jobs, as colunas comuns de poses e os hashes PNG de
todas as figuras. Inclui correlações, regret, Precision@K, ranks e estatísticas de
poses pelo código existente. Proíbe chamadas a previsão e treinamento via mocks.
O arquivo original é removido da pasta temporária antes da consulta SQLite,
confirmando independência dos tar.gz. Modelos de fixture e artefatos originais
permanecem intactos. Mudanças posteriores de avaliação/referência preservam os
hashes de todos os arquivos da validação anterior e do snapshot.

## Importação adicional dos seis pacotes históricos

Pacotes encontrados na pasta histórica externa ao checkout. Auditoria executada
por `scripts/audit_docking_registry.py`, com protocolo UNVERIFIED e campanha
exclusiva de auditoria, sem declarar comparabilidade com o treino.

| Pacote | Sequências | Poses | SHA-256 |
| --- | ---: | ---: | --- |
| BR_AAL | 10 | 1.000 | a1fd4c37cd5707b5fbbef442817cff8453e0c660c90374064af5ca991982c43e |
| BR_AAL_CKSAAGP_k1 | 10 | 1.000 | c0c02650f7971bbec4e65c074dc3eb4aaaa59dee2b922961dbdc51ab17767457 |
| BR_AAL_CKSNAP_k5 | 10 | 1.000 | f547531a94f42c84d08fa6565294a91050bbef25be9788204736f1f47337c7d4 |
| RF_AAC | 10 | 1.000 | 9097552eddc637d7c18cdd20a2e38739c04124d6108d06136a44ebc514fb303a |
| RF_AAC_AAL | 10 | 1.000 | 11620f155e90cfb339308750a82e99d3739cc97a4d5cd6ba78e3b311764bced9 |
| RF_AAC_CKSAAGP_k1 | 10 | 1.000 | 3272500f14b30b3c8af43526684d52882302b20e96a5bce5eab7d3ebc64820a3 |

Resultado efetivo: **60 sequências distintas, 6 jobs, 60 avaliações, 6.000 poses**.
Não houve duplicata exata entre esses seis pacotes. Reimportação dos seis gerou
seis tentativas DUPLICATE, sem mudar os registros científicos. `integrity_check=ok`,
nenhuma violação de chave estrangeira e hashes dos originais preservados.

O manifesto local está em
`results/docking_audits/docking_audit_20261021T151652_002d6d5c6cbc/audit.json`.
Banco e saídas operacionais não são versionados; o script e os hashes permitem
repetir a auditoria quando os arquivos históricos estiverem disponíveis:

```powershell
python scripts/audit_docking_registry.py --files BR_AAL.tar.gz BR_AAL_CKSAAGP_k1.tar.gz BR_AAL_CKSNAP_k5.tar.gz RF_AAC.tar.gz RF_AAC_AAL.tar.gz RF_AAC_CKSAAGP_k1.tar.gz
```

## Limitações

Não foi repetido treinamento científico integral nem realizado novo docking.
As comparações automáticas com métricas usam fixtures de previsões congeladas;
os seis pacotes históricos foram auditados como dados observados, sem inventar
o protocolo experimental ausente. A aplicação verifica declarações de protocolo,
mas não certifica sua veracidade. O SQLite não arquiva todas as coordenadas dos
tar.gz, que precisam de preservação externa. Novas migrações terão de ser testadas
quando existir uma versão de esquema posterior à 1.
