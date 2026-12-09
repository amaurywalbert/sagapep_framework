# Fontes de análises preservadas

As fontes próprias que estavam misturadas aos resultados em `analises/` foram
copiadas para este diretório antes de ignorar os produtos locais. Os originais
continuam no disco; as duas fontes históricas já rastreadas também permanecem
no registro anterior. Nenhuma dependência de `node_modules` foi incorporada.

`sources.json` mapeia as **28 fontes** originais às cópias canônicas, com SHA-256
de ambas. As cópias canônicas usam finais de linha LF, fixados em `.gitattributes`;
os hashes dos originais permanecem inalterados. Ajustes nas cópias tratam a localização da raiz, referências entre
scripts e os diretórios de compilação. Não alteram os cálculos científicos.

| Pasta | Finalidade histórica |
| --- | --- |
| `scripts_baseline/` | Inventário e análise retrospectiva de resultados salvos. |
| `resultados_discussao/` | Relatório científico e verificação da entrega histórica. |
| `figuras_tabelas_experimentos/` | Tabelas/figuras e composição LaTeX da análise. |
| `predicao_vs_otimizacao/` | Líderes preditivos, otimização e docking já registrado. |
| `comparativo_com_esm2/` | Comparativo retrospectivo da candidata documental 0.9.1. |
| `apresentacao_baseline/` | Fontes de extração/composição/renderização da apresentação. |

Esses utilitários correspondem a campanhas/datasets e evidências específicos.
Não foram executados nesta entrega, para não regenerar ou sobrescrever análises
locais existentes. Os scripts de apresentação/compilação dependem dos runtimes
indicados nos seus registros; a sintaxe Python, PowerShell e MJS foi conferida.
Eles não são necessários para preparar embeddings, treinar ou executar o AG.

Novos produtos da análise externa do framework já recebem o manifesto central.
Para outros relatórios gerados por ferramentas históricas, use a simulação
`python -m sagapep artifacts --directory PASTA --dataset BASE` antes de uma
publicação adicional explícita com `--apply`. Isso preserva nomes, hashes e
fontes originais. [Contrato, limites e comandos](../../docs/artifacts_and_preparation.md).

## Convenção de artefatos da candidata 1.0.0

Estas fontes são a exceção histórica documentada: seus hashes e convenções de
campanha/ferramentas permanecem preservados. A execução nova do framework usa
um arquivo canônico por função e schema 2; não depende da exportação adicional
schema 1 descrita acima. Consulte [o contrato atual](../../docs/artifacts_and_preparation.md).
