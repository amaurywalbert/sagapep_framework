# Plano técnico — candidata 0.8.0

Auditoria inicial (26/10/2026), anterior à implementação: HEAD
c055e1675fbdb13dfab4cc36398ac8c6424cace8, versão 0.7.1; main remota
365686c16e528a5c5f872703b0298f9929abf41a. Branch codex/dataset-builder-lhs,
preservando os dois commits locais posteriores. Baseline imutável v0.7.0.

## Auditoria dos consumidores

- data.py/DataConfig: limpeza, leitura literal NA/NAN, fingerprint; mínimo dois.
- descriptors.py: AAC suporta monômeros; pares exigem dois. Hash do arquivo
  governa caches/modelos: mantê-lo intacto, delimitar incompatibilidade de pares.
- training.py, workflow.py, optimization.py, registry.py: recebem PreparedDataset,
  compartilham features e selecionam modelos pelo fingerprint. Sem modificar AG,
  estimadores, parâmetros científicos, domínio ou catálogo histórico.
- external_import.py: parser único de CSV/nativo/pacotes; extensão opt-in de
  comprimento mínimo preserva padrão dois, identidades exatas, ranks e auditoria.
- docking_repository.py/docking_schema.py: reutilizar import_file, reference,
  selected_poses, select_reference, protocolos/campanhas e históricos. Migração v2
  incremental de peptides sem editar v1; exigir backup consistente antes da
  migração de bancos existentes e testar IDs/relações com banco populado.
- docking_services.py/docking_cli.py: preservar Top 10 e comandos; planejamento
  independente por sequências no builder, sem registrar envios fictícios.
- cli.py, interactive.py, interactive_workflows.py, interactive_context.py:
  acrescentar comandos/menu 8 e mostrar CSVs válidos, preservando formulários 1–7.
- Testes existentes cobrem preparação, persistência, baseline, docking e UX.
  compare_static_baseline.py permite comparar árvores no mesmo ambiente.

## Componentes previstos

1. dataset_sampling.py: cotas/capacidade, Random uniforme sem reposição,
   LHS força 1, scramble=True, optimization=None, floor(20*u). Colisões LHS:
   rejeitar/regenerar bloco completo, tentativas limitadas e registradas.
2. dataset_builder.py: geração exclusiva, CSV/FASTA/TXT, manifesto/hashes,
   relatório; descoberta somente em data/ e data/datasets/ com auditoria.
3. dataset_finalize.py: identidade/protocolo/campanha, importação incremental
   pelos serviços existentes, fontes preservadas, snapshot e finalização completa.
4. dataset_cli.py/interactive_datasets.py: gerar/listar/status/exportar,
   planejar/importar/finalizar, confirmação e correção por campos no menu.
5. DataConfig: opt-in de monômeros omitido do fingerprint quando desativado;
   erro prévio para pares. Manifestos READY vinculam protocolo às novas identidades.

## Riscos e validação

Validar antes de escrever, IDs seguros, escrita exclusiva, hashes/cobertura
integral. LHS denso pode esgotar tentativas mesmo viável: erro sem publicar arquivos,
sem reposição Random. Testar cotas, discretização, sementes, unicidade, inviabilidade,
monômeros, literais, adulteração, estados, referências/réplicas/protocolos,
importação incremental/idempotente, migração populada e interfaces. Executar suíte
completa, ajuda/versão, smoke treino/AG e comparação determinística v0.7.0,
git diff --check; CI Windows/Linux Python 3.11.

Escopo somente Random/LHS. Sem ESM-2, propriedades físico-químicas, dependências
novas, docking automático ou novos surrogates. Preservar dados, modelos e tags.
article-296 reproduz o procedimento metodológico informado, sem afirmar identidade
de sequências dos autores ou superioridade entre métodos.
