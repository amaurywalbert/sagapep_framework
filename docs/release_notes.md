# v1.1.0 — baseline computacional da tese

Consolida ESM-2, treinamento e avaliação, tuning opt-in, artefatos canônicos,
cache/progresso do AG e a nova base auditada. A integração é pelo PR #16 à `main`;
a tag `v1.1.0` identifica o commit consolidado. Os registros intermediários
permanecem em `docs/history/`, sem substituir releases anteriores.

## Capacidades disponíveis

- Menu 2/CLI: ESM-2 t6/8M congelado, CPU por padrão, 320 atributos, matriz bruta
  e associação por linha/ID/sequência, inclusive entradas sem scores.
- BR, RF, KNN, SVM/SVR e MLP selecionáveis. CV repetida, hold-out, scaler por
  treino, bundles e diagnóstico de compatibilidade. Protocolo histórico padrão;
  `vinicius_random_search` opt-in com split 90/10, CV 10×10, orçamento flexível
  de 300 segundos por combinação e bundle ajustado apenas no desenvolvimento.
- Artefatos novos identificados por sete campos e manifestos schema 2;
  leitores históricos preservados. Cache compartilhado incremental e terminal
  com fases/gerações/tempo e heartbeat de 15 segundos durante avaliações do AG.
- Dataset Builder Random/LHS e importação de docking externo, sem atualização
  automática dos modelos. Operadores, fitness, domínio, defaults e liberdade
  de seleção do AG integralmente preservados nesta consolidação.

## Nova base e rastreabilidade

`data/base_uesb_296.csv`: 296 registros, 295 sequências distintas, colunas
`peptide_fasta_sequence` e `best_docking_score`, todos os scores numéricos finitos.
SHA-256: `fa5d6210eea9d74c35402828ee554b328058dd4c3d785c207dec8db651a873ac`.
O CSV original permanece intacto. A duplicata idêntica das linhas 140/141 é
avisada no menu; a preparação supervisionada existente registra a exclusão da
segunda ocorrência e usa 295 sequências. A extração bruta conserva 296 posições.
Origem científica, geração, alvo biológico e protocolo de docking não informados.
Metadados, exemplo e auditoria: `docs/datasets/base_uesb_296.md`.
A base padrão não muda.

## Instalação e reprodução

```powershell
git clone --branch v1.1.0 https://github.com/amaurywalbert/sagapep_framework.git
cd sagapep_framework
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[esm2]"
.\.venv\Scripts\python.exe -m sagapep --version
.\.venv\Scripts\python.exe -m sagapep interactive
.\.venv\Scripts\python.exe -m sagapep prepare --config examples/base_uesb_296_smoke.json --representations AAC --output results/uesb296_preparacao
```

Python 3.11 é coberto pelo CI. Instale `-e .` para uso tradicional sem ESM-2.
Pesos são obtidos no primeiro uso; não acompanham a release. No Linux, use
`.venv/bin/python`. Restrições opcionais: `requirements/constraints-tested.txt`.

## Compatibilidade, validação e limites

Versão MINOR sobre a implementação 1.0.1: descoberta auditada de base com
duplicatas idênticas e documentação consolidada. Desde a última release publicada
0.8.2, os nomes físicos novos mudaram: consumidores externos devem resolver
funções por manifesto/`artifact_path`. Não há migração automática de dados/modelos.
Preserve ambiente e versões do scikit-learn/extrator para recarregar bundles;
não contorne incompatibilidades alterando metadados.

Validação local: 340 testes (338 aprovados, duas omissões esperadas), seis novas
regressões, preparação AAC/ESM-2 real CPU da base 296, treino BR/AAC reduzido,
instalação e versão consistentes; dez módulos científicos e seleção do AG intactos.
As verificações desta consolidação e as evidências anteriores reaproveitadas
estão em `docs/validation.md`; o estado remoto final está no PR #16.
Não foi repetida campanha científica extensa, treinamento completo ou docking.
ESM-2 não é um preditor direto de docking; scores previstos, fitness e scores
observados são distintos. Sem validação biológica, fine-tuning, aprendizagem
ativa, meta-aprendizado ou coordenação adaptativa implementados nesta baseline.
Resultados, caches, pesos e bancos operacionais não são anexados à release.
