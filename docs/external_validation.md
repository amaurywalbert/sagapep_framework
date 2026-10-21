# Validação externa dos surrogates estáticos

`validate-external` usa uma execução existente de `ga` ou `pipeline`. Lê
`experiment.json`, `selected_surrogates.csv`, `ga_evaluations.csv`, `ga_history.csv`,
`applicability_domain.csv` e bundles do catálogo, verificando integridade e contratos.
Não ajusta modelos/domínio, não recalcula previsões e não executa docking.
O catálogo padrão é `PASTA_PAI_DO_EXPERIMENTO/models`; use `--catalog` para outro local.
Joblib exige modelos locais confiáveis e a versão de scikit-learn do treinamento.

## Menu interativo — desenvolvimento Unreleased

Esta integração pertence à branch `codex/interactive-validation`. A versão do
projeto permanece 0.4.0; main, tags e releases não são alteradas nesta etapa.

A ampliação do modo simples passou por 76 testes e pela importação dos sete
retornos locais; consulte [o diagnóstico e as evidências](hpepdock_diagnostico_2026-10-21.md).

```powershell
python -m sagapep interactive
# Escolher: 6 — Validação externa (HPEPDOCK / CSV)
```

O menu monta uma lista de argumentos e chama a mesma entrada `cli.main` do comando
`validate-external`; não executa comandos por shell nem duplica importação,
comparabilidade, domínio, métricas, relatórios ou figuras. O modo simples reutiliza
o importador e a descoberta do backend para mostrar os experimentos possíveis.

### Modo 1 — somente o retorno (padrão)

Após escolher a opção 6, pressione Enter e indique apenas o arquivo `.tar.gz`.
O catálogo padrão continua sendo `models` ao lado do experimento. O menu busca
em `results` todas as pastas completas de AG/pipeline com avaliações para cada
sequência exata do retorno; IDs explícitos, quando presentes, restringem a busca.
Não são usados o nome do pacote nem o horário para inferir a origem. Com uma
correspondência, executa; com várias, apresenta uma lista para escolha ou cancelamento.
Sem correspondência, oferece outro arquivo, modo avançado ou encerramento.
CSV/OUT/PDB autossuficientes também podem usar esse modo.

Na CLI, o mesmo backend é acessível com:

```powershell
python -m sagapep validate-external --files "results/hpepdock/BR_AAL.tar.gz"
python -m sagapep validate-external --files "retorno.tar.gz" --search-root "OUTRA_RAIZ"
```

A CLI exige `--experiment` se houver ambiguidade; não escolhe o mais recente.
Todos os arquivos de uma chamada devem corresponder a um mesmo experimento.
Experimentos incompletos, ilegíveis ou com IDs inconsistentes são excluídos da
descoberta; `--experiment` permite obter o diagnóstico detalhado do backend.

O retorno nativo contém sequência, poses e scores, mas não comprova equivalência
de receptor/preparação/protocolo com o alvo do treinamento. Sem protocolo, o fluxo
gera relatório útil com scores, previsões registradas, domínio, associações,
contagens por fonte e gráficos descritivos de docking. Não habilita RMSE/erros,
correlações ou melhoria frente ao treino automaticamente. Nenhum JSON de evidência
é fabricado. Para habilitar essas métricas com comprovação, use o modo avançado.

### Modo 2 — configuração avançada

1. **Experimento:** informe manualmente a pasta de um AG/pipeline já realizado.
   O menu confere a pasta, `experiment.json` como objeto JSON e os cinco arquivos
   exigidos: `experiment.json`, `selected_surrogates.csv`, `ga_evaluations.csv`,
   `ga_history.csv` e `applicability_domain.csv`. Os contratos científicos são
   verificados pela CLI original.
2. **Docking:** informe um caminho por vez e responda se deseja adicionar outro.
   Espaços internos são preservados, com ou sem aspas externas. A importação nativa
   do pacote HPEPDOCK funciona diretamente; CSV/OUT/PDB seguem os contratos abaixo.
3. **Protocolo:** informe opcionalmente um JSON existente. Sintaxe inválida ou
   conteúdo que não seja objeto permitem corrigir o campo. A validação científica
   da comparabilidade continua no módulo original. Sem protocolo é apresentado:
   “O docking será importado e auditado, mas métricas dependentes da comprovação
   de comparabilidade com o treinamento permanecerão indefinidas.” É permitido
   continuar; o menu não cria declarações de comparabilidade.
4. **Opcionais:** mapeamento CSV, catálogo, poses esperadas (1–100 quando informado),
   K positivo, relevância finita e diretório de saída. Vazio omite a opção da lista
   de argumentos, respeitando a CLI: catálogo ao lado do experimento, poses e
   relevância não especificadas, K=10 e saída `results/external_validations`.
   Não se presume que todos os pacotes tenham 100 poses. Para valores decimais
   de relevância, o menu aceita ponto ou vírgula.
5. **Confirmação:** revise experimento, arquivos e parâmetros. `s` executa e `n`
   cancela; a opção padrão é cancelar. Antes da confirmação, o menu apenas lê e
   confere caminhos/JSON, sem criar pastas nem alterar artefatos.

Erros de caminho/número repetem somente a pergunta correspondente. Se a CLI
interromper por erro, sua mensagem original permanece visível. O menu permite
corrigir experimento, arquivos, protocolo ou opcionais, mantendo os demais campos,
e exige nova confirmação. É possível encerrar sem mascarar inconsistências nem
forçar resultados. Mapeamento inválido, sequências sem correspondência e falhas
de pacote seguem as mesmas validações e mensagens da execução direta.

Ao concluir, CLI e menu mostram a pasta de resultados e o caminho do relatório.
Os mesmos dados/parâmetros produzem os mesmos CSVs e figuras; identificadores de
validação e timestamps podem variar entre execuções. As opções 1–5 não foram
reordenadas ou modificadas.

Validação local desta integração: `python -m unittest discover -s tests -v` —
**60 testes aprovados**, em 54,021 s (Windows, `.venv` do projeto, 20/10/2026).
Os 51 testes anteriores foram mantidos; os 9 novos testes em
`tests/test_interactive_validation.py` cobrem menu, rotas 1–5, caminhos com espaços,
múltiplos arquivos, defaults, ausência de protocolo, cancelamento, correção de
entradas e mensagens da CLI. A integração usa o pacote HPEPDOCK de referência
com previsões congeladas sintéticas e verifica igualdade exata dos três CSVs e
dos quatro PNGs entre menu e CLI. Ajustes de modelos/domínio, novas previsões,
pipeline, AG e preparação são bloqueados nesse teste; hashes das fontes permanecem
inalterados. O teste não avalia a qualidade científica de um surrogate real.

## Entrada estruturada

Uma linha por pose; `sequence` também é aceito no lugar de `peptide`:

```csv
peptide,rank,docking_score
AAG,1,-180.2
AAG,2,-175.8
GAA,1,-179.4
GAA,2,-173.6
```

Sem `rank`, cada sequência deve ter exatamente uma linha e significa rank 1.
As sequências devem ser exatas, em maiúsculas, sem normalização silenciosa.
Não há arredondamento, média entre repetições de docking nem deduplicação silenciosa.
Ranks devem ser inteiros contíguos desde 1, até 100. Duplicatas `(peptide,rank)`,
scores ausentes/não finitos, arquivos ausentes e sequências sem avaliação no AG
interrompem a importação antes de criar a pasta de validação.

Campos opcionais: `model_id`, `experiment_id`, `method`, `scoring_function` e
`expected_poses`. Sem `model_id`, um docking é associado a cada modelo que avaliou
a sequência. Com ID, restringe-se àquele modelo e exige-se correspondência exata.
Uma sequência pode aparecer uma vez por modelo na avaliação, mas suas poses ficam
em uma tabela separada sem multiplicação por modelo; `matched_model_ids` registra
as associações. Campos de proveniência/escopo devem coincidir entre poses.
Não misture campanhas, receptores ou protocolos diferentes na mesma validação.

Use `--expected-poses 100` se foram solicitadas 100 poses: qualquer divergência
gera erro. É possível declarar `expected_poses` por peptídeo no CSV/mapeamento.
Sem contagem esperada, menos de 100 poses gera aviso; não se presume perda de dados
apenas porque o servidor permite entregar um número menor de poses.

Para IDs externos, forneça `peptide_id,rank,docking_score` e `--mapping mapa.csv`:

```csv
peptide_id,peptide
job_001,AAG
job_002,GAA
```

## Saídas originais e mapeamento

### Pacote nativo HPEPDOCK — desde v0.4.0

O arquivo real de referência é `examples/hpepdock/BR_AAL.tar.gz`. Não é necessário
extrair, converter para CSV ou informar mapeamento quando a sequência está explícita:

```text
6ad6b2794b3d6/
  hpepdock_all.out
  hpepdock_6ad6b2794b3d6.out
  hpepdock_all.fasta
  hpepdock_all.pdb
  rec_6ad6b2794b3d6.pdb
  model_1.pdb ... model_100.pdb
```

O `.out` é reconhecido automaticamente pelas cinco colunas sem cabeçalho, separadas
por espaços/tabulações:

```text
1  1  peptide_1.pdb  -242.056  PYRYFRYFPF
1  2  peptide_1.pdb  -239.555  PYRYFRYFPF
1  3  peptide_1.pdb  -237.054  PYRYFRYFPF
```

| Coluna | Destino e significado |
| --- | --- |
| 1 | `hpepdock_peptide_id`: ID numérico positivo dentro do job. |
| 2 | `rank`: posição da pose daquele peptídeo, de 1 a 100. |
| 3 | `ligand_file`: nome original do ligante. Quando `peptide_N.pdb`, N deve coincidir com o ID. |
| 4 | `docking_score`: ITScore observado neste formato HPEPDOCK. |
| 5 | `peptide`: sequência canônica explícita, comparada exatamente aos registros do AG. |

São preservados `job_id` (pasta do job), fonte do `.out`, `method=HPEPDOCK` e
`scoring_function=ITScore`. Não são inferidos receptor, preparação, versão do
servidor, parâmetros experimentais, `model_id` nem identidade a partir de `BR_AAL`.
No `.out` avulso, a pasta de origem é registrada como contexto do job.

`hpepdock_all.out` tem prioridade dentro de cada pasta/job. Outros `.out` nativos
na mesma pasta devem conter os mesmos IDs, sequências, ligantes, ranks e scores;
espaçamento e ordem das linhas podem variar. Divergência relevante, inclusive
truncamento de uma das cópias, gera erro; não se escolhe silenciosamente uma delas.
Uma única tabela por job entra no processamento. Sem `hpepdock_all.out`, outra
tabela nativa válida é suficiente.

Arquivos PDB/FASTA e demais membros não usados nos scores ficam identificados em
`external_validation.json`, na lista `import_audit`, junto com arquivos redundantes,
fontes usadas e contagens de jobs/peptídeos/poses. Os PDBs de poses não identificam
dez novos peptídeos nem geram avaliações extras. A estrutura não é avaliada.

```powershell
python -m sagapep validate-external --experiment CAMINHO_DO_EXPERIMENTO --files "examples/hpepdock/BR_AAL.tar.gz" --expected-poses 100
python -m sagapep validate-external --experiment CAMINHO_DO_EXPERIMENTO --files "jobA.tar.gz" "jobB.tar.gz" --expected-poses 100 --protocol protocolo_verificado.json
```

Também se aceita o nome de download `BR_AAL.tar(1).gz`. A leitura ocorre em memória,
sem extração arbitrária. Limites continuam em 20 MiB por arquivo, 100 MiB de conteúdo
e 5.000 membros por pacote; links, caminhos inseguros, membros duplicados, arquivos
esparsos, gzip inválido/truncado e limites excedidos são rejeitados.

IDs, ligantes e sequências devem ser consistentes dentro de cada job, inclusive
entre pacotes que declaram a mesma pasta/job. Ranks devem ser únicos e contíguos
desde 1. `--expected-poses 100` exige 100 por sequência. Não se exige monotonicidade
dos scores: o score de rank 1 permanece a referência mesmo se outro rank for menor.

Vários pacotes de jobs com sequências distintas são aceitos. Se dois jobs/arquivos
repetirem a mesma sequência/rank, a validação é recusada mesmo com scores iguais;
campanhas sobrepostas devem ser validadas separadamente. Essa política conserva o
contrato de uma observação de docking por sequência, sem médias entre campanhas,
sem escolher arbitrariamente um job e sem alterar métricas ou contar réplicas como
observações independentes. Correspondências ausentes com o AG continuam gerando erro.

### Formatos anteriores preservados

Os formatos da v0.3.0 continuam disponíveis; tabelas sem identidade explícita
exigem mapeamento. Formatos desconhecidos exigem exportação auditada para CSV;
números arbitrários de um arquivo não são tratados automaticamente como scores.

- `.out`: cabeçalho explícito `rank score` ou `rank docking_score`, seguido de
  duas colunas rank/score, separadas por espaços ou vírgulas. Comentários `#`
  após o cabeçalho são permitidos.
- `.pdb`: uma linha `REMARK DOCKING SCORE -180.2` e uma linha `REMARK RANK 1`.
  O rank também pode vir do mapeamento se ausente. Arquivos de coordenadas sem
  score explícito não fornecem score inferido nem identidade por nome/cadeia.
- `.tar.gz` sem tabela nativa: mantém os formatos anteriores e CSV, inclusive
  mapeamento para OUT/PDB. Se não houver fonte interpretável nem identidade/score
  explícitos, é produzido erro explicativo. Não se inferem scores das coordenadas.

Arquivos brutos sem sequência explícita exigem mapeamento `source,peptide`, com caminho absoluto exato.
Membros de pacote usam `CAMINHO_ABSOLUTO_DO_PACOTE!caminho/interno.out`:

```csv
source,peptide,expected_poses
C:\docking\job1.out,AAG,100
C:\docking\job2.tar.gz!job/poses.out,GAA,100
```

Esse mapeamento é uma declaração de identidade fornecida pelo responsável,
comparada com as sequências exatas registradas no AG. O programa não certifica
que uma estrutura corresponda fisicamente ao peptídeo declarado.

```powershell
python -m sagapep validate-external --experiment results/modular/optimization_ID --files C:\docking\job1.out C:\docking\job2.tar.gz --mapping mapa.csv --protocol protocolo_verificado.json --output results/external_validations
```

## Compatibilidade do alvo e proveniência

O nome `best_docking_score` não comprova equivalência de método, receptor, função
de pontuação ou referência. Para calcular erros e comparações, forneça `--protocol`
com JSON cuja declaração foi verificada por quem produziu o docking:

```json
{
  "method": "HPEPDOCK",
  "scoring_function": "ITScore",
  "target_column": "best_docking_score",
  "objective": "minimize",
  "reference_definition": "rank1",
  "comparable_to_training": true,
  "comparability_evidence": "IDENTIFICAR receptor, preparação, versão, função e comprovação de que o alvo de treino usa rank 1"
}
```

O campo de evidência deve ser substituído por informações reais verificadas.
O exemplo de método/função corresponde ao formato nativo suportado; para outros
formatos, informe os valores confirmados na execução. É permitido
acrescentar campos como receptor, job ID, data e versão. O JSON completo e seus
hashes ficam preservados no manifesto. Não se atribui automaticamente uma função
de pontuação a formatos desconhecidos do HPEPDOCK. Reconhecer o ITScore do formato
nativo não declara equivalência com o alvo do treinamento. Sem os campos explícitos e compatíveis
com o modelo, os scores são importados, mas as métricas dependentes de
comparabilidade ficam NaN. Divergências entre método/função no CSV e no protocolo
geram erro. A declaração documentada não substitui auditoria metodológica humana.

O [artigo primário do HPEPDOCK](https://doi.org/10.1093/nar/gky357) descreve
modelos ranqueados e disponibilização de múltiplas poses; não estabelece sozinho
a definição do alvo armazenado neste dataset nem valida o formato de toda versão
do servidor. O importador conserva a proveniência específica fornecida.

## Estatísticas e métricas

O score de referência é o da pose de **rank 1**, sem trocar automaticamente pelo
mínimo/máximo numérico nem pela média das 100 poses. A tabela de peptídeos registra
quantidade de poses, melhor/pior score segundo o objetivo, média, desvio padrão
amostral (ddof=1), médias dos 5/10 melhores scores e rank1 menos essas médias.
Top5/top10 ficam NaN com poses insuficientes; desvio padrão fica NaN com uma pose.

Uma sequência conta uma vez por modelo. Os scores brutos de candidatos rejeitados
pelo domínio são preservados como `rejected_raw_prediction`; `fitness_used` não
substitui `predicted_score`. Apenas previsões aceitas e docking comparável entram
nas métricas/figuras principais. Erros individuais de rejeitados comparáveis
permanecem disponíveis, identificados, para diagnóstico posterior.

| Campo | Definição/condição |
| --- | --- |
| RMSE, MAE | Raiz do erro quadrático médio e erro absoluto médio, nas unidades do score. |
| Bias | Média de `predicted_score - observed_docking_score`. |
| R² | `1 - SSE/SST`; exige n≥2 e alvo não constante. Pode ser negativo. |
| Pearson, Spearman, Kendall | Exigem n≥2 e ambos os vetores não constantes. Sem p-valores ou alegação de significância; n=2 é apenas descritivo. |
| Selection regret | Minimização: docking do melhor previsto menos melhor docking disponível; maximização: melhor docking menos docking do melhor previsto. |
| Precision@K | Proporção relevante nos K melhores previstos; exige n≥K e `--relevance-threshold` finito. Relevante: docking ≤ limiar (min) ou ≥ limiar (max). |
| Proporção melhor que treino | Fração com docking estritamente melhor que o melhor alvo observado no bundle, no sentido do objetivo. |
| RMSE externo/CV | Diferença e razão descritivas; razão indefinida se RMSE de CV ausente ou zero. |

Empates previstos usam sequência em ordem lexicográfica para seleção e regret;
correlações/figura de ranks tratam empates com as definições estatísticas usuais.
Não se completa Precision@K com K menor que o solicitado. NaN e explicações em
`undefined_metrics` substituem métricas indefinidas, nunca zeros artificiais.
Regret e Precision@K se referem somente ao subconjunto com docking e elegível
de cada modelo; não conhecem o ótimo entre candidatos ainda não avaliados.

## Domínio, gerações e limites científicos

Os CSVs conservam representação, algoritmo, IDs de modelo/treinamento/experimento,
fingerprint, comprimento, distância, percentil empírico [0,1], limiar, margem até
o domínio, score previsto e execuções. Associações de erro absoluto com esses
campos são Spearman exploratório (n≥3 e vetores não constantes).

`ga_history.csv` permite localizar gerações nas quais uma sequência era a melhor,
registradas como `run_generation_as_best`. Isso não identifica sua primeira
avaliação. O atual `ga_evaluations.csv` registra uma avaliação por sequência e
execução, sem geração individual. `first_recorded_generation` só é preenchida
se esse campo existir na fonte, sem reconstruções por suposição.

Docking apenas do Top 10 permite medir erro nos selecionados; não permite concluir
degradação temporal. Mesmo cobertura parcial fora do Top 10 exige um desenho de
avaliação distribuído ao longo da evolução. RMSE externo de amostras selecionadas
pelo AG não é uma estimativa em amostra aleatória independente; diferença frente
à CV pode refletir seleção e distribuição distintas. Repetições do mesmo peptídeo
em gerações/execuções não são novas observações independentes de docking.

Os scores não são energia livre experimental em kcal/mol. Coordenadas são evidência
estrutural a examinar, não comprovação de atividade. Nenhum resultado autoriza
atribuir afinidade experimental, eficácia ou atividade biológica aos candidatos.

## Saída independente

Cada chamada cria `external_validation_<UTC>_<ID>/` com:

- `external_validation_peptides.csv`: um par modelo/sequência por linha.
- Campos adicionais: `association_basis` (ID explícito ou sequência registrada),
  `matched_model_count` e `is_top10_candidate`. Uma sequência avaliada por vários
  modelos permanece em vários pares; isso não certifica qual originou a submissão.
- `external_validation_poses.csv`: uma pose por sequência/rank, sem replicação por modelo.
- `external_validation_metrics.csv`: métricas e condições de indefinição por modelo.
- `n_docked` conta pares associados, `n_in_domain` conta os aceitos no domínio e
  `n` conta os elegíveis comparáveis. `validation_status` distingue `protocol_required`,
  `no_matching_docking`, `outside_domain` e `comparable`; NaN nunca significa zero.
- `external_validation_jobs.csv`: contagens, intervalo dos scores de rank 1,
  modelos correspondentes e sobreposição com o Top 10 por fonte. Sobreposição,
  mesmo integral, não certifica origem nem usa o nome do arquivo como prova.
- `external_validation_report.md`: análise, limites, tabelas e links de figuras.
- `external_validation.json`: parâmetros, protocolo, avisos e hashes das fontes/modelos.
- O manifesto também contém `import_audit`: fontes interpretadas, redundâncias,
  membros ignorados e contagens de peptídeos/poses, sem mudar o cálculo de métricas.
- `figures/`: previsão/docking, resíduos, ranks e erro/distância, quando suficientes.
- Sem comparabilidade: `docking_N_rank1.png` mostra até 20 sequências por fonte,
  somente scores observados, sem subtrair previsões nem presumir escalas iguais.
- O relatório destaca os modelos com correspondência e apresenta scores lado a
  lado para auditoria. O CSV conserva também os modelos sem docking. O manifesto
  registra modo de resolução do experimento, contagens, busca e hash do Top 10
  quando disponível. As fórmulas científicas existentes não foram alteradas.

Saídas dentro das pastas originais de experimento, modelos, treino ou dataset são
recusadas. As fontes não são alteradas. Use uma pasta separada, como
`results/external_validations`, para preservar comparações futuras.

## Validação do suporte nativo — v0.4.0

Comando: `python -m unittest discover -s tests -v` — **51 testes aprovados**,
incluindo os 41 testes da baseline. O pacote real foi validado em
`tests/test_hpepdock_import.py`: 10 sequências, 1.000 poses, ranks de 1 a 100 e
scores de rank 1 `PYRYFRYFPF=-242.056` e `PYRYFRYFGF=-251.078`.

A conversão para CSV foi feita independentemente do parser nativo; scores,
estatísticas e métricas coincidiram exatamente. A integração gera os três CSVs,
manifesto, relatório e quatro figuras, bloqueando ajuste de modelos/domínio e
novo cálculo de previsão. Os hashes das fontes permanecem iguais. As previsões
dessa integração são fixtures sintéticas: o teste não estima a qualidade real de
um surrogate nem comprova comparabilidade entre o pacote e o treino original.

Fixtures pequenas cobrem inversões de score, cópias redundantes, ausência do
`hpepdock_all.out`, múltiplos jobs, IDs/ligantes/sequências divergentes, ranks
ausentes/duplicados, scores inválidos, truncamento e pacotes malformados/inseguros.
Os formatos CSV, OUT com cabeçalho e PDB mapeado da v0.3.0 continuam testados.

Treinamento, surrogates, descritores, AG, domínio e implementação das métricas
permanecem iguais aos de `v0.3.0`. A integração só acrescenta `import_audit` ao
manifesto já existente; as três versões declaradas passam conjuntamente a 0.4.0.
