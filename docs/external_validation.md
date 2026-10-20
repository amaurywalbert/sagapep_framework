# Validação externa dos surrogates estáticos

`validate-external` usa uma execução existente de `ga` ou `pipeline`. Lê
`experiment.json`, `selected_surrogates.csv`, `ga_evaluations.csv`, `ga_history.csv`,
`applicability_domain.csv` e bundles do catálogo, verificando integridade e contratos.
Não ajusta modelos/domínio, não recalcula previsões e não executa docking.
O catálogo padrão é `PASTA_PAI_DO_EXPERIMENTO/models`; use `--catalog` para outro local.
Joblib exige modelos locais confiáveis e a versão de scikit-learn do treinamento.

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

Sem amostras reais de HPEPDOCK2 no repositório, o importador aceita apenas
estruturas explicitamente interpretáveis. Outros formatos exigem exportação
auditada para o CSV acima; números arbitrários de um arquivo não são tratados
automaticamente como scores.

- `.out`: cabeçalho explícito `rank score` ou `rank docking_score`, seguido de
  duas colunas rank/score, separadas por espaços ou vírgulas. Comentários `#`
  após o cabeçalho são permitidos.
- `.pdb`: uma linha `REMARK DOCKING SCORE -180.2` e uma linha `REMARK RANK 1`.
  O rank também pode vir do mapeamento se ausente. Arquivos de coordenadas sem
  score explícito não fornecem score inferido nem identidade por nome/cadeia.
- `.tar.gz`: membros nos formatos anteriores ou CSV. Leitura em memória, sem
  extração; links e caminhos inseguros são rejeitados. Limites: 20 MiB por arquivo,
  100 MiB de conteúdo no pacote e 5.000 membros. Membros não suportados são ignorados.
  Pacotes que repetem a mesma pose no `.out` e no `.pdb` devem ser separados antes
  da importação, pois duplicatas são rejeitadas.

Arquivos brutos exigem mapeamento `source,peptide`, com caminho absoluto exato.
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
  "method": "HPEPDOCK2",
  "scoring_function": "NOME_CONFIRMADO_NA_EXECUCAO",
  "target_column": "best_docking_score",
  "objective": "minimize",
  "reference_definition": "rank1",
  "comparable_to_training": true,
  "comparability_evidence": "IDENTIFICAR receptor, preparação, versão, função e comprovação de que o alvo de treino usa rank 1"
}
```

Os placeholders devem ser substituídos por informações reais. É permitido
acrescentar campos como receptor, job ID, data e versão. O JSON completo e seus
hashes ficam preservados no manifesto. Não se atribui automaticamente uma função
de pontuação a todas as versões do HPEPDOCK. Sem os campos explícitos e compatíveis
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
- `external_validation_poses.csv`: uma pose por sequência/rank, sem replicação por modelo.
- `external_validation_metrics.csv`: métricas e condições de indefinição por modelo.
- `external_validation_report.md`: análise, limites, tabelas e links de figuras.
- `external_validation.json`: parâmetros, protocolo, avisos e hashes das fontes/modelos.
- `figures/`: previsão/docking, resíduos, ranks e erro/distância, quando suficientes.

Saídas dentro das pastas originais de experimento, modelos, treino ou dataset são
recusadas. As fontes não são alteradas. Use uma pasta separada, como
`results/external_validations`, para preservar comparações futuras.
