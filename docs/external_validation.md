# Validação externa de modelos surrogate estáticos

Módulo consolidado na **v0.7.0 — Complete Thesis Baseline**, preservando o contrato
formal da **v0.6.0 — Thesis Static Baseline**, referência histórica.
A referência oficial da tese e as
evidências executadas estão em [thesis_baseline.md](thesis_baseline.md). Novos
retornos de docking atualizam os dados operacionais; não ajustam os modelos ou AD.

## Modos de análise: exploração e validação formal

`--analysis-mode strict` é o padrão da CLI e preserva as fórmulas e os filtros
oficiais da v0.6.0. `--analysis-mode exploratory` acrescenta cálculos numéricos
sem tratar a diferença de scores como evidência de validade preditiva.
No menu **6 → 3**, após banco, experimento e protocolo:

```text
Modo de análise:
1 — Exploratória completa (padrão)
2 — Validação científica confirmada
Escolha (0=voltar) [1]:
```

Os caminhos por arquivos também oferecem essa escolha. Um único protocolo
cadastrado pode ser selecionado com Enter no SQLite, preservando sua definição
integral. Selecioná-lo não altera `verification_status`, campanha ou evidências.
A confirmação mostra sequências com referência, modelos e pares recuperáveis;
é uma prévia, e a execução ainda audita integridade e escopo.

```powershell
python -m sagapep validate-external --experiment PASTA_DO_AG --database storage/docking_registry.sqlite --protocol protocolo.json --analysis-mode exploratory
python -m sagapep validate-external --experiment PASTA_DO_AG --files docking.csv --analysis-mode exploratory --k 5 --relevance-threshold -200
```

Um protocolo UNVERIFIED continua não verificado. A exploração exige previsão
registrada finita, score rank 1 finito, associação por sequência exata e referência
elegível pela política existente de escopo/réplicas. Inclui previsões brutas fora
do AD com sua identificação explícita; não usa fitness penalizado como previsão.
As colunas oficiais `rmse`, `mae`, `n`, `comparison_eligible` etc. continuam usando
comparabilidade documentada **e** domínio. Uma campanha não prova equivalência.

Campos novos: `analysis_mode`, `interpretation_level`, `n_exploratory`,
`n_comparable`, `exploratory_eligible`, `exploratory_eligibility_reason` e
`undefined_reasons` (objeto JSON por métrica). O rótulo sem comprovação é
**EXPLORATORY — comparabilidade com treinamento não comprovada**.
No modo strict, a análise exploratória não solicitada fica indefinida; seus
campos não substituem os oficiais. `n_in_domain` conserva a contagem do AD.

### Dois conjuntos e fórmulas adicionais

- **A:** todos os candidatos únicos modelo/sequência com docking; repetições do
  AG não multiplicam observações. `n_docked_all` e `coverage` usam a população
  distinta avaliada pelo modelo, sem imputar docking aos ausentes.
- **B:** candidatos identificados exatamente em `top10_by_model.csv`, avaliados
  somente quando há docking. `n_top10_selected`, `n_docked_top10` e
  `top10_coverage` distinguem cobertura do Top 10 da população completa. Se o
  arquivo estiver ausente, `top10_available=false`, contagens/cobertura ficam
  indisponíveis e não se infere um Top 10 vazio ou a partir do docking.

RMSE, MAE, Bias, R², Pearson, Spearman, Kendall, regret e Precision@K reutilizam
`predictive_metrics()`; seus valores exploratórios recebem prefixo `exploratory_`.
MSE é a média de `(previsto − observado)²`. O CSV por candidato acrescenta
diferença assinada, absoluta e quadrática e ranks separados.
Estatísticas de previsão, observado e diferença incluem mínimo, máximo, média,
mediana, desvio amostral (ddof=1), Q25 e Q75. Correlações erro/atributo exigem
três pares finitos e variabilidade em ambos os vetores.

Ranks e seleção Top-K respeitam o objetivo do experimento. Empates são resolvidos
por sequência lexicográfica, independentemente da ordem de entrada. Overlap é
`|TopK previsto ∩ TopK observado|`, fração = `overlap/K`, Jaccard =
`overlap/(2K−overlap)`. Exigem n≥K: K não é reduzido silenciosamente. Esses
indicadores não pressupõem equivalência numérica entre escalas. Precision@K
tradicional continua indefinida sem limiar explícito de relevância.

Previsões constantes permitem erros e R² quando o observado varia; correlações
ficam indefinidas. R² exige n≥2 e variância observada. Uma observação permite
erros descritivos, mas não correlações/desvio amostral. Nada troca NaN por zero.
O motivo específico é registrado por métrica e conjunto. Amostras n<3 recebem
aviso explícito; candidatos selecionados pelo AG não são amostra populacional.

### Relatórios e gráficos exploratórios

Além dos artefatos anteriores, `external_validation_top10_metrics.csv` separa o
conjunto B (inclusive suas métricas formais), e `external_validation_groups.csv`
resume **médias não ponderadas de métricas por modelo** por algoritmo e
representação. `n_defined_*` informa o denominador; não são métricas agrupadas
de generalização nem critérios de seleção.

Por modelo: dispersão previsto/observado, distribuição das diferenças, rankings,
resíduos, erro/distância, erro/comprimento, distribuição dos scores e scores do
Top 10 na ordem prevista. Agregados: RMSE, MAE e overlap por modelo, comparação
por algoritmo e representação, cobertura e distribuição de docking com sequências
únicas. Os títulos identificam o modo e a situação da comparabilidade; marcadores
distinguem domínio. Não se desenha linha de identidade y=x na exploração.
Uma previsão constante não impede gráficos descritivos. Figuras não construídas
têm nome/status/motivo no manifesto e no relatório, sem arquivos vazios.

O relatório começa com números exploratórios calculados; depois apresenta
Top 10, grupos, rankings, AD, distribuições, situação formal e indefinições.
A conclusão no terminal informa contagens de cálculos definidos/indefinidos
(estatísticas e métricas dos conjuntos A e B), figuras e caminhos.
Snapshots SQLite preservam entradas, referências, modo, K, limiar, poses esperadas
e hashes. Não executam treinamento, inferência nova, docking ou calibração.

## Identificação dos modelos e Top 10 por RMSE exploratório

As tabelas por modelo e os títulos/eixos das figuras usam rótulos como
`BR — AAC`, `RF — AAC+AAL` e `SVR — AAC+CKSNAP_k5`, obtidos dos metadados
persistidos. `algorithm` identifica o algoritmo; `representation` é a composição
dos atributos; `config` conserva o nome de configuração salvo no experimento ou
catálogo; `training_config` conserva a configuração do treinamento quando
disponível. Não se deduzem atributos nem hiperparâmetros do `model_id`.

Os IDs originais são mantidos. Configurações visuais repetidas recebem um
identificador distintivo; a referência dos modelos no Markdown e no JSON relaciona
nome legível, algoritmo, atributos, config, ID e hiperparâmetros/parametrização
persistida. Campos desconhecidos permanecem não informados. Fontes de docking
com vários modelos mostram as associações, sem escolher uma origem arbitrária.
O CSV de jobs mantém `matched_model_ids` e acrescenta `matched_model_labels` e
`matched_model_configs` (lista JSON com algoritmo, atributos, config e ID).
Essa apresentação também se aplica ao modo strict, sem habilitar exploração.

No modo exploratory são acrescentados automaticamente:

- `figures/top10_exploratory_models_rmse.png`: barras horizontais dos até dez
  modelos com menores RMSE exploratórios, melhor na primeira linha, valor e
  `n_exploratory` por barra, rótulos legíveis e advertência de interpretação.
- `external_validation_top10_models_rmse.csv`: `rank`, `model_id`, `algorithm`,
  `representation`, `config`, `n_exploratory`, `exploratory_rmse`, `analysis_mode`
  e `interpretation_level`, na mesma ordem da figura.

A origem é exclusivamente `external_validation_metrics.csv`, com
`evaluation_set=all` (conjunto A). Entram somente RMSEs finitos e n>0; a ordenação
é crescente por RMSE, config e model_id. A métrica não é recalculada. Se houver
menos de dez elegíveis, são usados os disponíveis; sem elegíveis, o CSV mantém
seu cabeçalho e a ausência da figura é justificada no manifesto/relatório.

O relatório contém uma seção própria com a figura, tabela e links relativos ao
PNG/CSV. O ranking de **modelos** não substitui
`external_validation_top10_metrics.csv`, que avalia os **peptídeos** do conjunto B.
Os modelos podem ter amostras de candidatos diferentes: a ordenação não comprova
superioridade preditiva geral nem altera a seleção de modelos do treinamento/AG.

## Fonte alternativa: SQLite

```powershell
python -m sagapep validate-external --experiment results/modular/optimization_ID --database storage/docking_registry.sqlite --protocol protocolo.json
```

`--database` é mutuamente exclusivo com `--files` e exige experimento e protocolo.
Recupera referências e poses armazenadas, sem reler os arquivos originais. Réplicas
ambíguas exigem `docking-select-reference`; protocolos incompletos precisam de uma
campanha explícita coincidente. Pode validar cobertura parcial: exclusões ficam
registradas, cobertura por modelo é explícita e ausência total gera mensagem sem
métricas artificiais. O contrato de comparabilidade abaixo permanece obrigatório
para as métricas oficiais; não bloqueia os cálculos exploratórios separados.

As duas fontes usam exatamente as mesmas previsões salvas, métricas e figuras.
`database_snapshot/` inclui seleção de avaliações, poses, protocolo/fingerprint,
fontes, configuração e tabelas originais do experimento, data e manifesto de hashes.
`external_validation.json` identifica o snapshot. Alterar referências no banco não
modifica validações anteriores. Consulte o [manual do banco](docking_repository.md).
O modo `--files` descrito a seguir permanece disponível integralmente.

Este módulo importa docking já realizado e associa seus scores às previsões
registradas em um experimento do AG/pipeline. Não executa docking, não ajusta
modelos/AD e não recalcula previsões. Um score observado por docking tem papel
distinto do score previsto e do fitness penalizado do AG.

## Execução pelo menu e pela CLI

```powershell
python -m sagapep interactive
# Opção 6 → 1 (modo rápido) → retorno .tar.gz → conferir experimento → confirmar

python -m sagapep validate-external --files "results/hpepdock/BR_AAL.tar.gz"
```

O modo rápido recebe o arquivo, procura em `results` pastas completas com
avaliações para todas as sequências/IDs exatos e usa o catálogo `models` ao lado
do experimento. O nome do pacote não determina o modelo. Com várias correspondências,
o menu permite escolha/cancelamento; a CLI exige `--experiment`. Nunca se escolhe
o experimento mais recente por suposição. `--search-root OUTRA_RAIZ` muda a busca na CLI.

O modo avançado do menu permite experimento explícito, um ou vários arquivos,
protocolo, mapeamento e parâmetros. Mostra resumo e exige confirmação, cancelando
por padrão. Caminhos Windows com espaços e aspas externas são aceitos. Erros
permitem corrigir um campo mantendo os demais. Parâmetros técnicos ficam em etapa
avançada opcional. O modo rápido exige confirmação após mostrar o experimento;
não exige preenchimento de parâmetros opcionais e explicita os limites descritivos.

O modo **6 → 3** solicita banco, experimento e protocolo e apresenta a quantidade
de sequências com referência recuperável, sem executar a validação completa.
Réplicas ambíguas são identificadas para escolha no **7 → 6**; nunca se escolhe
o melhor score. Catálogo, poses esperadas, K, limiar e saída são opcionais também
no SQLite. Protocolos cadastrados conservam sua definição integral; não se cria
evidência de comparabilidade. A CLI mantém a conferência completa dos contratos.

Após uma operação, `0` retorna ao menu principal. `?` mostra ajuda; `voltar` ou
`cancelar` abandona o formulário. Todas as fontes de validação ficam no menu 6;
o banco (menu 7) não possui mais um caminho duplicado. Veja [interactive.md](interactive.md).

```powershell
python -m sagapep validate-external --experiment results/modular/optimization_ID --files jobA.tar.gz jobB.tar.gz --protocol protocolo_verificado.json --expected-poses 100
python -m sagapep validate-external --experiment PASTA_DO_AG --files docking.csv --mapping mapa.csv --catalog OUTRO_CATALOGO --output results/external_validations --k 10
```

Não misture receptores, protocolos ou campanhas sobrepostas na mesma chamada.
Todos os arquivos devem corresponder ao mesmo experimento. Repetições de docking
da mesma sequência devem ser validadas separadamente; não são agregadas ou deduplicadas.

## Requisitos do experimento

São lidos `experiment.json`, `selected_surrogates.csv`, `ga_evaluations.csv`,
`ga_history.csv`, `applicability_domain.csv` e bundles do catálogo. O Top 10 salvo,
quando disponível, é usado para informar sobreposição e tem seu hash registrado.
A descoberta exclui pastas incompletas/ilegíveis ou com IDs inconsistentes;
`--experiment` permite obter o diagnóstico detalhado do backend.

O catálogo verifica integridade, atributos, metadados e a versão de scikit-learn.
Use apenas bundles locais confiáveis. A associação não substitui a documentação
da preparação do receptor ou da seleção dos peptídeos submetidos.

## Pacotes nativos HPEPDOCK

São aceitos `.tar.gz`, downloads como `.tar(1).gz` e `.out` de cinco colunas sem
cabeçalho. Cada registro contém ID numérico positivo, rank, ligante PDB, score e
sequência explícita, por exemplo:

```text
1 1 peptide_1.pdb -242.056 PYRYFRYFPF
1 2 peptide_1.pdb -237.500 PYRYFRYFPF
2 1 peptide_2.pdb -251.078 PYRYFRYFGF
2 2 peptide_2.pdb -240.000 PYRYFRYFGF
```

IDs, ligantes e sequências devem ser consistentes; ranks são contíguos de 1 até
o total observado, no máximo 100. O importador prioriza `hpepdock_all.out` e compara
cópias redundantes no mesmo job por conteúdo semântico. Divergências interrompem
a importação. Estruturas PDB, FASTA e outros membros ignorados ficam na auditoria;
não são contados como novos scores nem avaliados estruturalmente.

O pacote de referência [BR_AAL.tar.gz](../examples/hpepdock/BR_AAL.tar.gz) contém
10 sequências e 1.000 poses. Sua inclusão é intencional para integração; origem,
hash e restrições de uso estão no [registro do exemplo](../examples/hpepdock/README.md).
Não se presume que qualquer outro pacote deva conter 100 poses: `--expected-poses`
é opcional e deve estar entre 1 e 100 quando informado.

O parser registra HPEPDOCK/ITScore e IDs dos jobs. Não infere receptor, preparação,
versão ou equivalência com o alvo de treino. O arquivo é lido sem extração no disco,
com limite de 20 MiB por membro, 100 MiB no total e 5.000 membros. Links, caminhos
inseguros, membros duplicados, arquivos esparsos e gzip malformado são rejeitados.

## CSV e mapeamento de identidade

```csv
peptide,rank,docking_score
AAG,1,-180.2
AAG,2,-175.8
GAA,1,-179.4
GAA,2,-173.6
```

`sequence` é alias de `peptide`. Sem rank, cada sequência deve aparecer uma vez e
representa rank 1. Sequências são canônicas, maiúsculas e exatas; não há normalização,
arredondamento nem média entre campanhas. Scores precisam ser finitos. Duplicatas
`(peptide,rank)`, lacunas e contagens incompatíveis interrompem antes da saída.

Campos opcionais: `model_id`, `experiment_id`, `method`, `scoring_function` e
`expected_poses`. Sem model_id, o docking é associado a todos os modelos que
avaliaram a sequência; com ID, restringe-se ao modelo indicado e exige-se avaliação
correspondente. A mesma pose não é multiplicada na tabela de poses.

Um CSV pode usar `peptide_id` com mapeamento explícito:

```csv
peptide_id,peptide,model_id,experiment_id,expected_poses
p1,AAG,MODEL_ID,EXPERIMENT_ID,2
```

O mapeamento deve ter correspondência única. Sequência e campos de escopo presentes
nos dois arquivos devem coincidir; model_id, experiment_id e expected_poses são
herdados quando omitidos no CSV de poses. Campos de escopo não são inferidos dos
nomes dos arquivos. O mapeamento por fonte é apropriado a uma sequência por fonte;
não atribui um modelo a um pacote nativo com vários peptídeos automaticamente.

Para `.out` bruto, aceita-se somente tabela rotulada `rank score` ou
`rank docking_score`, com mapeamento por `source`. Um PDB bruto exige um único
`REMARK DOCKING SCORE` e rank explícito no arquivo ou mapeamento. Coordenadas
isoladas não identificam sequência pontuada, score ou função. Para layouts
desconhecidos, forneça CSV auditado; não são aceitos todos os formatos de servidores.

## Comparabilidade com o treinamento

O nome `best_docking_score` não comprova equivalência. Para habilitar as métricas
comparativas, o responsável deve documentar o protocolo em JSON:

```json
{
  "comparable_to_training": true,
  "reference_definition": "rank1",
  "target_column": "best_docking_score",
  "objective": "minimize",
  "method": "HPEPDOCK",
  "scoring_function": "ITScore",
  "comparability_evidence": "DOCUMENTAR receptor, preparação, versão, função e comprovação de que o alvo original corresponde à pose rank 1"
}
```

Esse exemplo é um esquema, não uma declaração pronta de compatibilidade. O software
confere campos, alvo, objetivo e método/função presentes nos scores; não certifica
o protocolo experimental. Campos adicionais de receptor, data e versão são preservados.

No modo strict, sem comprovação, a importação continua: scores, previsões registradas, domínio,
associações e gráficos descritivos são gerados. RMSE, erros, correlações e melhoria
frente ao treino ficam indefinidos, identificados por `protocol_required`. Isso
não significa falha de importação. Nenhuma evidência é preenchida automaticamente.

## Referência e métricas

A observação principal é sempre o score da pose de **rank 1**, inclusive se outra
pose tiver score numericamente mais favorável. Não é a média nem o mínimo escolhido
posteriormente. Estatísticas complementares incluem mínimo/máximo conforme objetivo,
média, desvio amostral (ddof=1), médias dos melhores 5/10 scores e suas diferenças
para rank 1; exigem pelo menos 5/10 poses, respectivamente.

As métricas oficiais incluem apenas pares comparáveis e aceitos no AD, uma vez
por modelo/sequência, mesmo com várias execuções do AG. Scores brutos rejeitados
continuam marcados como `rejected_raw_prediction`; fitness penalizado não é previsão.

| Métrica | Definição/condição |
| --- | --- |
| RMSE e MAE | Raiz da média dos erros quadráticos e média dos erros absolutos. |
| Bias / signed_error | Previsto − docking; positivo indica previsão numericamente maior. |
| R² | 1 − soma dos erros quadráticos / soma dos desvios observados quadráticos; exige n≥2 e observado variável. |
| Pearson, Spearman, Kendall | Exigem n≥2 e dois vetores não constantes; n=2 tem uso apenas descritivo. |
| Selection regret | Diferença orientada ao objetivo entre o docking do melhor previsto e o melhor docking disponível no subconjunto elegível; zero é melhor. Empates previstos são resolvidos pela sequência. |
| Precision@K | Proporção relevante entre os K melhores previstos; exige n≥K e limiar explícito. Relevante é docking ≤ limiar na minimização ou ≥ na maximização. |
| Comparação com CV | Diferença e razão entre RMSE externo e CV, somente quando definidos; não estimam isoladamente generalização. |
| Melhor que o treino | Proporção de pares elegíveis com docking melhor que o melhor alvo observado do treino, no sentido do objetivo. |

K padrão é 10; o limiar de relevância fica não especificado. NaN significa métrica
indefinida, nunca zero artificial. Associações Spearman entre erro absoluto e
comprimento/distância/percentil/previsão/margem são exploratórias: exigem n≥3 e
vetores não constantes. Não autorizam inferência causal.

## Artefatos de saída

Cada chamada cria `external_validation_<UTC>_<ID>/`, fora dos artefatos originais:

| Arquivo | Conteúdo |
| --- | --- |
| `external_validation_peptides.csv` | Um par modelo/sequência: previsão, docking rank 1, domínio, erros, execuções e evidência de associação. |
| `external_validation_poses.csv` | Poses sem multiplicação por modelo; `matched_model_ids` conserva as correspondências. |
| `external_validation_metrics.csv` | Conjunto A: todos os modelos, métricas oficiais e `exploratory_*` separadas, status e razões. |
| `external_validation_top10_metrics.csv` | Conjunto B e sua cobertura, com campos formais e exploratórios distintos. |
| `external_validation_groups.csv` | Somente exploração: médias por modelo, agrupadas por algoritmo/representação. |
| `external_validation_jobs.csv` | Fontes, poses, peptídeos, intervalo rank 1 e sobreposição com Top 10. |
| `external_validation.json` | Experimento, parâmetros, protocolo, versões, hashes, avisos, contagens e `import_audit`. |
| `external_validation_report.md` | Tabelas dos modelos com docking, interpretação, limites e figuras. |
| `figures/` | No modo exploratory, diagnósticos numéricos por modelo e agregados, sem exigir comparabilidade; strict conserva as figuras da baseline. |

`n_docked` conta pares associados; `n_in_domain` conta os aceitos no AD; `n` conta
os elegíveis comparáveis. `validation_status` distingue `no_matching_docking`,
`protocol_required`, `outside_domain` e `comparable`. `association_basis` informa
ID explícito ou sequência registrada; `matched_model_count` sinaliza múltiplas
associações. `is_top10_candidate` refere-se ao Top 10 salvo, não ao rank de pose.
Quando o Top 10 não está disponível, esse campo fica vazio e a sobreposição é
identificada como indisponível; não se presume ausência do candidato.

`run_generation_as_best` registra gerações como melhor indivíduo; não é a primeira
avaliação. Os registros atuais não fornecem geração de cada avaliação;
`first_recorded_generation` só é preenchida quando a fonte contém `generation`.

## Limites científicos e evidências

Sobreposição com Top 10, mesmo integral, não certifica origem da submissão. Docking
dos melhores selecionados é uma avaliação parcial e não aleatória. Para investigar
degradação ao longo da evolução, é necessária amostragem temporal e proveniência
apropriadas. Repetições do AG não criam novas observações independentes de docking.

ITScore não é energia livre experimental em kcal/mol. Estruturas importadas não
são avaliadas quanto à qualidade. Nenhum resultado demonstra atividade biológica,
afinidade experimental ou eficácia. A seleção final requer análise estrutural e
validação científica apropriadas.

Testes e limites executados estão em [validation.md](validation.md). O
[diagnóstico de 21/10/2026](hpepdock_diagnostico_2026-10-21.md) documenta os sete
retornos locais; o [registro da v0.4.0](history/validation_hpepdock_v0.4.0.md)
preserva a validação histórica do importador nativo.
