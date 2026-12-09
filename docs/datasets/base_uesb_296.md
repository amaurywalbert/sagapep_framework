# Base UESB 296 — entrada preservada

| Campo | Valor verificado |
| --- | --- |
| Identificação | `base_uesb_296` |
| Arquivo | `data/base_uesb_296.csv` |
| Formato | CSV UTF-8, vírgula, cabeçalho, CRLF, sem BOM |
| Tamanho | 7.862 bytes |
| Registros | 296; 295 sequências distintas |
| Sequência | `peptide_fasta_sequence` |
| Alvo | `best_docking_score`; 296 valores numéricos finitos |
| Intervalo dos valores | −230,308 a −126,06 |
| Comprimentos | 7 a 46 resíduos; alfabeto canônico de 20 aminoácidos |
| SHA-256 | `fa5d6210eea9d74c35402828ee554b328058dd4c3d785c207dec8db651a873ac` |

O arquivo foi fornecido pelo responsável na pasta `data`. Origem científica,
método de geração, alvo biológico e protocolo de docking não foram informados.
O nome da coluna indica scores de docking fornecidos; não certifica método,
unidade, campanha ou equivalência com outra base. Esses dados ausentes estão
explicitados em `data/base_uesb_296.metadata.json`.

## Auditoria e seleção

As linhas CSV **140 e 141** (cabeçalho = linha 1) repetem exatamente
`QGVNDNEEGFFSAR`, score `-164.226`. O original conserva as duas linhas.
Não há valores ausentes, sequências inválidas ou scores conflitantes.
A preparação supervisionada existente conserva a primeira ocorrência e registra
a linha 141 em `validation_log.csv`, motivo `duplicate_sequence_and_target`:
296 entradas, 295 preparadas, uma exclusão auditada. Esse comportamento não mudou.

A extração bruta ESM-2 conserva as **296 posições**, inclusive a duplicata;
a associação supervisionada utiliza 295 sequências. Não foram preenchidos scores,
renumeradas linhas de origem ou alterados valores. `.gitattributes` desativa
conversão de finais de linha apenas para este CSV, preservando seu hash em Linux
e Windows.

Nos menus **2 — Preparar** e **3 — Treinar**, escolha `base_uesb_296` na lista
ou informe o caminho. O estado `EXTERNAL_WITH_DUPLICATES` e o aviso aparecem
antes da confirmação. A CLI também aceita o caminho diretamente:

```powershell
python -m sagapep dataset-list --include-duplicates
python -m sagapep prepare --config examples/base_uesb_296_smoke.json --representations AAC --output results/uesb296_preparacao
python -m sagapep train --config examples/base_uesb_296_smoke.json --output results/uesb296_treino
# Opcional: matriz bruta congelada, CPU, sem treinamento:
python -m sagapep prepare --data data/base_uesb_296.csv --dataset-id base_uesb_296 --representations esm2_vinicius --esm-device cpu --output results/uesb296_esm2
```

O exemplo BR/AAC, CV 2×1 e teste 20% é somente um ensaio de engenharia.
Todos os cinco regressores continuam disponíveis; nenhuma seleção do AG mudou.
O catálogo estrito continua rejeitando duplicatas por padrão; o sinalizador
permite somente duplicatas idênticas com auditoria. Conflitos e inválidos
continuam rejeitados. A base padrão permanece `data/base_uesb.csv`.

O fingerprint inclui a fonte e sua configuração: não presuma que modelos de
`base_uesb` sejam compatíveis por terem sequências semelhantes. Use o diagnóstico
do catálogo e preserve as versões de ambiente registradas nos bundles.
