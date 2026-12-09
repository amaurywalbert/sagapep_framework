# AG sem progresso visível — baseline 1.1.0

A correção é de indexação e observabilidade. Não altera operadores, fitness,
domínio, seleção de modelos, seeds, descritores, embeddings ou hiperparâmetros.
Não exige retreinar modelos existentes nem apagar o cache.

## Diagnóstico do caso de 12/11/2026

O log chegou a `AG: BR_esm2_vinicius ..., execução 1/10`, seguido de um aviso
de depreciação `torch_dtype`. Esse aviso também aparece nos ensaios que concluem;
não é uma exceção que encerra a execução.

Na inspeção, o cache compartilhado continha 264.783 NPZs. Seu índice de cerca
de 21 MB declarava **264.012 caminhos históricos e 1.069 entradas registradas**,
em estado ativo. Esses números são uma fotografia de uma operação em andamento.

Havia três custos combinados:

1. Busca linear em `legacy_paths` para resolver cada arquivo; a publicação
   completa repetia essa busca para cada arquivo percorrido: custo quadrático.
2. Releitura e regravação do índice inteiro para reservar cada vetor novo.
3. O parâmetro `files` era ignorado no schema 2: mesmo uma publicação de um lote
   de vetores percorria e recalculava hashes de todo o cache compartilhado.

Além disso, `optimize` não conectava o callback de progresso já existente em
`GeneticAlgorithm.run`. O terminal só recebia uma linha no início de cada
execução, inclusive quando a população inicial ainda estava sendo avaliada.

O último relatório de treinamento citado era de `base_random`, mas o formulário
do AG selecionou explicitamente `base_uesb` e cinco IDs desse dataset. A correção
respeita essa escolha; não troca a base ou seleciona outros modelos automaticamente.

## Correções

- Índices em memória de funções, caminhos físicos e históricos; reconstruídos
  quando o manifesto é recarregado. O formato persistido continua sendo schema 2.
- Reserva dos caminhos do cache em memória e publicação atômica por lote, após
  os vetores completos terem sido escritos. Os demais checkpoints mantêm sua
  publicação imediata por padrão.
- `publish_artifacts(files=...)` publica apenas os arquivos indicados, sem
  `rglob` do cache, sem recalcular hashes de arquivos não envolvidos e sem
  regravar o índice em uma consulta inteiramente reutilizada e sem mudanças.
- Caches históricos permanecem no lugar. Um NPZ concluído antes de uma
  interrupção, mas ainda não incluído no índice do lote, pode ser reencontrado
  pelo mesmo nome determinístico, validado e registrado na utilização seguinte.
- Progresso por modelo, execução e geração; fase atual e tempo decorrido.
  Um monitor imprime a cada 15 segundos durante o trabalho demorado, inclusive
  antes da primeira geração concluída. A saída padrão usa `flush=True`.
  O monitor não acessa modelos, matrizes ou geradores aleatórios e é encerrado
  tanto na conclusão quanto em exceções/interrupções.

Exemplo de progresso durante a avaliação inicial:

```text
AG: BR_esm2_vinicius (...), execução 1/10; modelo 1/5
  ...; população inicial ainda em avaliação; calculando atributos/embeddings e atualizando cache: 50 sequências [decorrido 00:00:15]
  ...; geração concluída 0/50; geração avaliada [decorrido 00:00:22]
```

Os contadores representam trabalho concluído. Não há porcentagem de geração
inventada, timeout que aborte cálculos, mudança de threads científicas, redução
silenciosa da população ou fallback para outro modelo.

## Aplicar à sessão do terminal

Uma sessão Python que já estava executando continua com os módulos anteriores
carregados. Para usar a correção:

1. Interrompa a operação antiga com `Ctrl+C` e espere a sessão terminar.
2. Reabra o menu com o **mesmo Python do treinamento**.
3. Selecione novamente a base e os IDs desejados. O cache válido será reutilizado.

No caso reportado, o ambiente operacional usa Python 3.11 e scikit-learn 1.8.0.
A `.venv` de testes usa outra versão do scikit-learn; não a use para abrir esses
bundles. A instalação editável do SAGAPEP foi atualizada sem atualizar dependências.

```powershell
& "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe" -m sagapep --version
# SAGAPEP 1.1.0
& "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe" -m sagapep interactive
```

A geração interrompida não é retomada automaticamente. A nova execução começa
com a seed configurada e grava outra pasta; modelos e vetores completos anteriores
continuam disponíveis. A pasta da execução interrompida não é removida.
Use um produtor por pasta/cache; esta entrega não introduz transações de índices
entre processos concorrentes.

## Validação histórica da correção 1.0.1 e limites

- Suíte local: **333 testes, 331 aprovados e duas omissões esperadas**; integração
  real ESM-2 executada separadamente. Onze regressões novas cobrem custos de
  indexação, corrupção de arquivo não envolvido, recuperação após interrupção,
  progresso, encerramento do monitor e duas bases consecutivas.
- Cópia isolada do manifesto real, com 264.012 caminhos históricos: 20 vetores,
  **21 gravações do índice → uma**, **16,292 s → 1,426 s**, cerca de 11,4× nesse
  ensaio de metadados. Não é medição do AG integral nem reprodução de 264 mil
  vetores físicos. Os nomes canônicos permaneceram exatamente iguais.
- ESM-2 real em CPU: duas bases distintas, dois treinos BR e quatro execuções
  reduzidas do AG (duas gerações, população quatro), cache compartilhado e
  metadados sintéticos com 264.012 posições históricas. **127 arquivos físicos
  auditados**, sem divergências. Os slots históricos simulados não são arquivos.
- Referência 1.0.0: 11 tabelas e previsões dos cinco algoritmos tradicionais
  exatamente iguais. Nos cinco bundles ESM-2 selecionados pelo usuário, três
  previsões por modelo também ficaram exatamente iguais, no ambiente 1.8.0,
  com caches isolados; os 15 arquivos desses modelos permaneceram intactos.
- `ga.py`, domínio, descritores, ESM-2, catálogo/transformação de bundles,
  amostragem, tuning e configuração conservam os mesmos bytes da referência.

Os ensaios usam configurações reduzidas e alvos sintéticos quando há treinamento
novo. Não repetem a campanha completa do usuário nem fazem docking. Evidências
em `results/ga_progress_validation/` e no [registro de validação](validation.md).
O CI verifica Linux, Windows e pesos reais em CPU; seu estado final fica no PR.
