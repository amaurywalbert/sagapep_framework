# Histórico de versões

Cada versão publicada corresponde a uma tag Git imutável e uma release no GitHub.

## Unreleased — candidata 0.5.0

Consolidação preparada em `codex/interactive-validation`, a partir de v0.4.0.
A versão do pacote, da CLI e dos novos metadados é 0.5.0; integração e publicação
dependem do PR. Nenhuma tag/release anterior foi movida. Após integrar, esta
entrada deve receber a versão e a data efetiva de publicação.

- Integra validação externa ao menu (opção 6), com modo simples por retorno
  HPEPDOCK, descoberta por sequências/IDs exatos e escolha explícita em ambiguidades.
  CLI aceita `--files` sem experimento e `--search-root`; mantém modo avançado,
  múltiplos arquivos, protocolo, resumo, confirmação e correção de erros.
- Amplia AG com catálogo (opção 4): seleção 2+2, IDs normalizados ou todos do
  treinamento compatível mais recente via `--all-trained`, com preview e confirmação.
- Relatórios externos mostram scores, previsões congeladas, domínio, fontes,
  sobreposição com Top 10, associações múltiplas e gráficos descritivos sem protocolo.
  Métricas comparativas continuam condicionadas à comprovação de comparabilidade.
- Identifica métricas pendentes por status e Top 10 ausente como indisponível;
  aplica escopo e contagem declarados no mapeamento CSV, rejeitando conflitos.
- Corrige índices inválidos, aspas de caminhos, navegação/mensagens e diagnóstico
  de JSON não-objeto; reutiliza constantes existentes em vez de duplicar definições.
- Preserva literais canônicos NA/NaN nos dados/cache. Somente fontes afetadas
  recebem revisão 2 de limpeza; a base UESB conserva sua identidade anterior.
- Explicita previsão bruta, fitness e domínio na população final com colunas
  adicionais, mantendo os valores e nomes históricos para compatibilidade.
- Corrige sobreposição de cabeçalhos nas figuras com vários modelos, sem mudar
  os dados plotados ou resultados numéricos.
- Vetoriza a conferência entre execuções, restringe agrupamentos aos pares
  associados e calcula hashes em blocos, preservando os valores científicos.
- Reorganiza README e documentos por finalidade; preserva registros anteriores
  em docs/history e diferencia testes, smoke tests e evidências científicas.
- Acrescenta comparação reproduzível com v0.4.0 e CI em Linux/Windows Python 3.11.
  Dados versionados, descritores, modelos, defaults, operadores, AD, seeds,
  rankings por sequência exata e fórmulas das métricas permanecem preservados.

Evidências e limites: [relatório de consolidação](docs/consolidation.md) e
[registro de validação](docs/validation.md). A grade experimental integral e novo
docking não foram executados nesta revisão. A auditoria anterior dos sete retornos
permanece identificada como registro histórico, sem declarar repetição nesta etapa.
Validação local: 85 testes aprovados, 11 tabelas/previsões equivalentes à v0.4.0
no ensaio reduzido, smoke quick/alternativo e CLI concluídos, links/diff conferidos.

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
