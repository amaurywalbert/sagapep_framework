# Consolidação do SAGAPEP Static Baseline — 21/10/2026

Versão: **0.5.0**, revisada em `codex/interactive-validation`.
Este relatório documenta a consolidação pelo
[PR #6](https://github.com/amaurywalbert/sagapep_framework/pull/6) e acompanha a
[release v0.5.0](https://github.com/amaurywalbert/sagapep_framework/releases/tag/v0.5.0).
A última release estável consultada no início da auditoria foi `v0.4.0`.

## A. Diagnóstico inicial

O remoto foi consultado antes das alterações. `main` apontava para `6a92221`,
`codex/interactive-validation` para `acfd9bb`; a árvore estava limpa e não havia
PR aberto. Os commits `68c9be9`, `58d44e9` e `acfd9bb` acrescentavam interfaces,
seleção de todos os modelos e descoberta/relatórios de validação externa, ainda
não integrados. Os menus recentes já estavam implementados e cobertos por 76 testes.

A auditoria percorreu todos os arquivos Python de `src/sagapep`, entradas,
configurações, dependências, CI, testes, exemplos, dados versionados e documentação.
Foram identificados índices inválidos aceitos pelo menu, tratamento desigual de
aspas em caminhos, perda de literais canônicos pelo leitor CSV, escopo de
mapeamento ignorado, diagnóstico incompleto de JSON inválido e ambiguidade de
colunas explicativas em artefatos. Os textos misturavam instruções atuais e
narrativas de implementação, repetiam comandos e omitiam o quarto módulo em
algumas descrições de arquitetura.

## B. Revisão do código e justificativas

| Arquivos | Correção/refatoração e motivo |
| --- | --- |
| `interactive.py` | Valida índices de descritores antes de indexar, permite corrigir módulo inválido, unifica aspas de caminhos e corrige “Voltar” para “Encerrar”. Reutiliza `PRIMARY_SETS` e `REQUIRED_ARTIFACTS`, removendo construção/constantes duplicadas. |
| `data.py` | Preserva `NA`/`NaN` canônicos na leitura, recarga e cache. Revisão de limpeza 2 somente para fontes afetadas; a fonte UESB mantém o fingerprint da revisão 1. Não altera fórmulas, alvos ou caches antigos. |
| `experiment.py` | Mantém literais de sequência na leitura legada e nas matrizes de referência. APIs e regras de ranking permanecem. |
| `external_import.py` | Aplica model_id, experiment_id e expected_poses do mapeamento por peptide_id ao CSV de poses e rejeita conflitos explícitos. Antes esses campos podiam ser ignorados. |
| `config.py`, `external_validation.py` | Exigem objeto JSON e apresentam erro acionável; não tentam usar `.get`/`.pop` em listas. |
| `optimization.py` | Acrescenta fitness_used, surrogate_predicted_score e aceitação do AD à população final, mantendo todas as colunas/valores históricos, inclusive predicted_score como nome legado do fitness. |
| `external_validation.py` | Top 10 ausente é indisponível, não falso/zero presumido; fórmulas, comparabilidade e elegibilidade permanecem. |
| `artifacts.py` | Calcula SHA-256 em blocos para evitar carregar CSVs/modelos grandes inteiros na memória; o digest é idêntico. |
| `domain.py`, `figures.py` | Corrige documentação, rótulo do fitness penalizado e espaço de cabeçalho em figuras com vários modelos, sem alterar domínio ou dados plotados. |
| `scripts/compare_static_baseline.py` | Disponibiliza a comparação reduzida entre duas árvores confiáveis no mesmo ambiente, sem sobrescrever saídas. |
| `.github/workflows/tests.yml` | Mantém o job Linux e acrescenta Windows/Python 3.11; verifica CLI e diff além da suíte. |
| `pyproject.toml`, `cli.py`, `artifacts.py` | Sincroniza 0.5.0 somente na etapa final, após a primeira validação da revisão e a comparação determinística. |

Não foram removidas funções/classes públicas. A análise de referências e testes
confirmou consumidores dos adaptadores `run_reproduction`, `load_data`, seleção
histórica, `DomainConstrainedPredictor`, reexports, `legacy.py` e script interativo.
A remoção limitou-se à construção duplicada da grade e seu import de combinations,
substituídos pela constante existente. Não foram adicionadas dependências.

### Cobertura da revisão por responsabilidade

| Área | Verificação |
| --- | --- |
| Preparação e descritores | Políticas, conflitos, sequência, cache/hash, oito matrizes, ordem e dimensões. `descriptors.py` permanece intacto. |
| Surrogates e treinamento | Defaults, CV, normalização por dobra, holdout separado, ajuste final e avisos. `surrogates.py` permanece intacto. |
| Catálogo e persistência | Hash, contrato, versão de scikit-learn, seleção/grupos e histórico de 12 colunas. `registry.py` permanece intacto. |
| AD e AG | Limiar, distâncias, penalidade, seeds, operadores, objetivo e parada. `ga.py` permanece intacto; em domain.py muda apenas o texto. |
| Otimização e relatórios | Cache, avaliações completas, deduplicação literal, Top 10, rankings e distinção previsão/fitness. |
| Validação externa | Arquivos nativos/brutos, escopo, poses, rank 1, ausência de comparabilidade e métricas. |
| Configuração, orquestração e interfaces | Módulos independentes, pipeline, opções 1–6, seleção 2+2/IDs/todos, cancelamentos e compatibilidade. |

Permanecem preservados: descritores, hiperparâmetros padrão, CV, splits, seeds,
ajuste final, seleção, operadores, fitness, AD, minimização/maximização, rankings
por sequência exata, referência rank 1, fórmulas e critérios de comparação externa.
Mudanças de engenharia em entradas defeituosas estão explicitadas acima, sem
reescrever resultados anteriores ou apresentar novos achados biológicos.

## C. Estrutura documental

- `README.md`: apresentação, instalação, início rápido, módulos, menu, resultados e links.
- `docs/architecture.md`: responsabilidades, contratos, dependências e compatibilidade.
- `docs/static_baseline.md`: método atual, modelos, AG, AD, avaliação e limites.
- `docs/external_validation.md`: formatos, identidade, protocolo, métricas e saídas.
- `docs/validation.md`: cronologia por tipo de evidência e procedimentos reproduzíveis.
- `docs/history/`: registros identificados da v0.3.0, validação de 16–20/10 e importação v0.4.0.
- `CONTRIBUTING.md`: estratégia de branches, versões candidatas, PR/CI e publicação.
- `CHANGELOG.md`: alterações consolidadas na versão 0.5.0, preservando versões anteriores.

As fórmulas e opções detalhadas têm fonte principal; o README não repete o manual
de docking. Narrativas antigas foram preservadas como registros históricos, não
apagadas nem apresentadas como comportamento atual. Links relativos são conferidos
após a reorganização. AGENTS.md já expressava as regras adequadas e foi preservado.

## D. Validação executada e limites

A primeira suíte após correções passou com 83 testes. A instalação editável da
versão candidata foi executada com `python -m pip install -e .`; a rodada final,
os smoke tests e o estado remoto são registrados na seção de fechamento abaixo.

A comparação com uma árvore extraída de `v0.4.0`, na mesma `.venv`, produziu
**igualdade exata em 11 tabelas e nas previsões persistidas dos cinco algoritmos**:
CV, folds, previsões fora da dobra, histórico do AG, avaliações, população final,
rankings geral/por modelo, Top 10, domínio e métricas externas sintéticas.
IDs são normalizados pela configuração e tempos de treinamento excluídos.
Novas colunas explicativas não substituem valores anteriores.

O ensaio usa AAC, base UESB, CV 2×1, seed 42, cinco algoritmos, dois AGs por modelo,
população 12, torneio 2 e três gerações. RF usa quatro árvores e MLP quatro
unidades/duas épocas somente nesse ensaio. Os defaults de produção não mudam.
Evidências locais: `results/consolidation_comparison/comparison.json`.

Foram executados os exemplos reduzidos quick e alternativo, verificando seleção,
holdout, maximização, AD e unicidade. Os testes automatizados revisam as rotas dos
seis menus; a opção 5 com a grade integral não foi executada manualmente, evitando
treinar a grade completa apenas para revisar a interface. As fixtures de equivalência
CLI/menu bloqueiam novas previsões, treinamento e ajuste do AD na validação externa.

Os resultados locais das sete campanhas analisadas anteriormente e o arquivo
`source_hashes.json` daquele diagnóstico não estavam disponíveis neste checkout.
Por isso a conferência dos 239 hashes não foi repetida nesta consolidação; ela
permanece uma evidência histórica explicitamente identificada. O pacote HPEPDOCK
versionado foi retestado. Dados, matrizes, PDF e pacote de referência não possuem
diferenças versionadas contra v0.4.0; novas saídas usam diretórios próprios.

Não foram repetidos a grade integral 72 × CV 10×10 × dez AGs, docking real, síntese
ou ensaios biológicos. Resultados sintéticos não são avaliação de atividade.
Limitações de homologia, otimismo de seleção, AD e amostragem externa permanecem.

## E. GitHub e política de integração

A revisão utilizou `codex/interactive-validation`, reunindo os três commits
de interface anteriores e a consolidação no PR #6, com base em `main`.
A integração exige CI aprovado em Linux e Windows. A publicação identifica o
commit integrado com a nova tag `v0.5.0` e uma release própria, sem reescrever
histórico ou mover tags anteriores. PR, tag e release permitem rastrear a entrega.

### Branches históricas

`codex/applicability-domain-guard`, `codex/hpepdock-native-import`,
`codex/modular-framework` e `codex/rmse-selection-and-figures` são ancestrais de
main e podem ser arquivadas após conferência humana de suas referências.
`codex/fix-experiment-consistency-report` e `codex/interactive-experiments-audit`
mantêm commits de merge que não constam como ancestrais, mas não apresentam commits
não-merge exclusivos nem alterações de código pendentes em relação à base comum.
Preservam referências dos PRs históricos #1/#2; recomenda-se conferi-las antes de
arquivar. Nenhuma branch foi excluída por esta consolidação.

## F. Fechamento

A metodologia estática permanece utilizável como referência para pesquisas
adaptativas futuras. A documentação organiza o estado atual e separa registros
históricos. Não foram identificados problemas críticos pendentes na implementação
revisada, dentro dos limites de validação declarados. Os estados de integração
e publicação podem ser conferidos no PR e na release vinculados neste relatório.

| Verificação final | Resultado local |
| --- | --- |
| Instalação editável | `python -m pip install -e .` concluído; pacote 0.5.0 instalado. |
| Suíte | 85 testes aprovados em 50,681 s; log em `results/consolidation_final_tests.log`. |
| CLI | `--help` concluído e `--version` retornou SAGAPEP 0.5.0. |
| Comparação v0.4.0 | 11 tabelas e previsões dos cinco algoritmos exatamente iguais no ensaio reduzido. |
| Smoke quick | Oito modelos, quatro selecionados, quatro AGs, 161 avaliações e 36 linhas de Top 10. |
| Smoke alternativo | Dez modelos/AGs, 476 avaliações e 98 linhas de Top 10; maximização e domínio conferidos. |
| Figuras | Diagnóstico de treinamento e convergência inspecionados; cabeçalho com dez modelos corrigido e regenerado em pasta nova a partir dos CSVs. |
| Documentação/repositório | Zero links relativos quebrados; nenhuma mudança nos dados/matrizes/PDF/pacote de referência; nenhum resultado/log temporário versionado. |
| Integridade do diff | `git diff --check` aprovado. |

Os resultados de smoke têm quatro figuras do AG e os diagnósticos de treinamento,
relatórios, metadados e manifestos. Permanecem em `results/`, fora do Git. O CI
reexecuta a suíte completa do commit submetido ao PR em Linux e Windows; a decisão
de integração deve usar o resultado remoto desse commit.
