# Histórico de versões

Cada versão publicada corresponde a uma tag Git imutável e uma release no GitHub.

## Unreleased

Desenvolvimento em `codex/interactive-validation`, a partir da main v0.4.0.
Esta etapa mantém a versão 0.4.0; consolidação, merge, tag e release dependem de
solicitação posterior explícita.

- Torna padrão na opção 6 informar apenas o retorno do HPEPDOCK. Descobre
  experimentos completos em `results` por sequências/IDs exatos; múltiplas
  correspondências exigem escolha. CLI aceita `--files` sem `--experiment` e
  permite `--search-root`. Nomes de pacotes e datas não determinam a origem.
- Mantém configuração avançada para experimento, vários arquivos e protocolo.
  Sem evidência de comparabilidade, gera scores, previsões registradas, domínio,
  sobreposição com Top 10 e gráficos somente de docking. Métricas comparativas
  continuam indefinidas; `validation_status` explica cada condição.
- Acrescenta tabela de fontes/jobs, contagens de pares e modelos, marcação de
  associações múltiplas e hash do Top 10; destaca modelos com docking no relatório.
  Preserva métricas, rank 1, domínio, modelos e artefatos originais.
- Vetoriza a conferência de consistência entre execuções e agrupa os runs apenas
  dos pares associados; preserva os valores e reduz a validação real de sete
  pacotes de cerca de 4min30s para 43,98 s nesta máquina.
- Validação desta etapa: 76 testes aprovados em 54,499 s; sete pacotes reais
  (7.000 poses, 70 peptídeos, 72 pares em sete modelos), igualdade exata das
  colunas preexistentes e preservação de 239 fontes por SHA-256. Auditoria dos
  50 modelos/5.000 folds e diagnóstico em docs/hpepdock_diagnostico_2026-10-21.md.

- Amplia a opção 4 (AG com catálogo) com três modos: seleção automática 2+2,
  IDs explícitos normalizados/sem repetições e todos os modelos do treinamento
  compatível mais recente via `--all-trained`, sem mistura automática de grupos.
- No modo “todos”, reutiliza preparação auditada e `ModelCatalog.select(default=False)`
  para mostrar quantidade efetiva, treinamento, catálogo e execuções por modelo;
  solicita confirmação e encaminha à CLI a mesma base via `--prepared`, sem IDs.
- Cancelamento não inicia o AG; entradas inválidas permitem nova escolha. Regras
  de compatibilidade, algoritmos, configuração científica e opção 6 são preservados.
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
- Validação local acumulada: `python -m unittest discover -s tests -v` — 68 testes
  aprovados (60 anteriores e 8 novos da opção 4). A cobertura verifica os três modos,
  IDs normalizados, confirmação/cancelamento, seleção efetiva de 50 modelos,
  exclusão de incompatíveis e ausência de mistura entre treinamentos, usando a
  seleção existente do catálogo e comparando com a CLI. A equivalência dos CSVs e
  figuras da opção 6 continua coberta pelos testes anteriores.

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
