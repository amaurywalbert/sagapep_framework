# Histórico de versões

Cada versão publicada corresponde a uma tag Git imutável e uma release no GitHub.

## Unreleased

Desenvolvimento em `codex/interactive-validation`, a partir da main v0.4.0.
Esta etapa mantém a versão 0.4.0; consolidação, merge, tag e release dependem de
solicitação posterior explícita.

- Acrescenta `6 — Validação externa (HPEPDOCK / CSV)` ao menu interativo, mantendo
  as cinco opções anteriores e encaminhando argumentos à CLI existente.
- Solicita experimento já realizado, um arquivo por vez, protocolo opcional,
  mapeamento, catálogo, poses esperadas, K, relevância e saída. Preserva espaços
  nos caminhos e os defaults da CLI, sem presumir 100 poses ou comparabilidade.
- Apresenta resumo e confirmação; permite cancelar sem executar e corrigir
  caminhos/parâmetros. Falhas da CLI permanecem visíveis e permitem editar a
  configuração sem repetir os campos que não precisam de correção.
- Exibe pasta de resultados e relatório ao concluir a validação pela CLI/menu.
- Testes de interação cobrem encaminhamento, cancelamento, erros, defaults e
  preservação das opções anteriores; integração verifica igualdade exata de CSVs
  e figuras com a CLI, sem treinamento, novas previsões ou execução do AG/docking.
- Preserva importador, validação científica, métricas, modelos e artefatos anteriores.
- Validação local: `python -m unittest discover -s tests -v` — 60 testes aprovados
  (51 anteriores e 9 novos); equivalência exata entre CSVs/figuras da CLI e do menu.

## 0.4.0 — 2026-10-20

Suporte nativo aos pacotes de resultados do HPEPDOCK, mantendo os cálculos e
contratos científicos da Static Baseline v0.3.0.

- Reconhece `.out` de cinco colunas sem cabeçalho, com múltiplos peptídeos/poses e
  sequências explícitas; importa `.tar.gz` e nomes de download `.tar(1).gz` diretamente.
- Prioriza `hpepdock_all.out`, compara cópias redundantes e rejeita divergências;
  PDBs e FASTA ficam identificados na proveniência sem duplicar avaliações.
- Valida IDs, ligantes, sequências, ranks, contagem de poses e conflitos entre jobs;
  mantém limites de leitura e proteção contra pacotes inseguros/malformados.
- Registra `HPEPDOCK`/`ITScore`, jobs e auditoria de importação no manifesto. A
  comparabilidade com o treinamento continua exigindo protocolo documentado.
- Inclui o pacote de referência fornecido e fixtures sintéticas para regressão,
  equivalência com CSV auditado e produção das mesmas métricas/figuras.
- 51 testes aprovados, incluindo os 41 anteriores. Pacote real: 10 sequências,
  1.000 poses, ranks 1–100 e scores de referência confirmados; métricas idênticas
  às da conversão auditada, com previsões congeladas de teste.
- Não modifica treinamento, surrogates, descritores, AG, domínio, previsões ou
  fórmulas das métricas. A tag `v0.3.0` permanece preservada.

## 0.3.0 — 2026-10-20

SAGAPEP Static Baseline: consolidação da arquitetura modular e infraestrutura de
validação externa, preservando a metodologia experimental.

- Preparação e extração independentes, treinamento/persistência e catálogo de
  modelos, AG independente e pipeline integrado.
- `trained_models.csv` com 12 campos dos metadados persistidos, na ordem do
  treinamento, com checkpoints para modelos concluídos.
- Rankings com unicidade por sequência exata, preservando sequências distintas
  com descritores ou previsões iguais e mantendo o filtro de domínio.
- CLI `validate-external`, importação auditada de poses, métricas, relatórios,
  figuras e proveniência em pasta independente, sem treinamento ou docking.
- Remoção da condensação de aliases por descritores e seus campos/imports obsoletos.
- Documentação dos contratos científicos e limites de interpretação.
- 41 testes aprovados; comparação determinística preserva CV, previsões, fitness,
  trajetória do AG e populações finais. Testes externos usam dados artificiais.

O protocolo integral padrão não foi repetido nesta consolidação. Não foram
disponibilizados arquivos reais do HPEPDOCK2 para verificar outros layouts.

Código anterior de referência: `266e426d19bff676216bca4f16cbbc7272d0a309`.
