# Histórico de versões

Cada versão publicada corresponde a uma tag Git imutável e uma release no GitHub.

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
