# Arquitetura e compatibilidade científica

## Análise anterior à implementação

A análise cobriu todos os scripts de `src/sagapep`, os dois pontos de entrada,
os testes, `pyproject.toml`, a base original, os oito CSVs de descritores e os
resultados locais anteriores. Foram lidas as páginas 45–58 da numeração impressa
da monografia, incluindo a Figura 7 (página 46, página 48 do PDF), as Eqs. 8–12,
o protocolo de CV e as seções 3.3.1–3.3.7 sobre os operadores.

A Figura 7 apresenta avaliação peptídica (dados observados, extração e treinamento)
seguida de descoberta (avaliação do surrogate intercalada com operadores do AG).
Os três módulos novos tornam a extração independente, sem modificar esse fluxo.
Docking, modelagem tridimensional e avaliação por especialistas continuam externos.

Componentes preservados:

- AAC, AAL, CKSNAP e CKSAAGP: mesma implementação matemática, nomes e ordem;
  AAL usa contagem bruta; CK usa presença máxima por posição inicial e divisão
  por N−1. Não foi adotada outra definição de descritores homônimos.
- BR com normalização L2 legada, RF com 200 árvores, KNN com 10 vizinhos,
  SVM polinomial grau 3/C=1 e MLP (100,300,500)/tanh/300 épocas.
- CV repetida 10×10, métricas RMSE/MAE/R² e registro de convergência do MLP.
- Inicialização uniforme no alfabeto de 20 aminoácidos, torneio sem reposição do
  vencedor, cruzamento de dois pontos, duas mutações independentes e reinserção
  ordenada original como padrão.
- Sementes derivadas por assinatura de configuração, separadas para ajuste e AG.
- Domínio de aplicabilidade previamente adotado pelo repositório: vizinhança
  no espaço padronizado e limiar no percentil 95.
- Ranking global pela melhor previsão elegível por sequência. Na Static Baseline,
  sequências distintas permanecem distintas mesmo com descritores ou scores iguais.

Acoplamentos removidos: colunas fixas na entrada principal, treinamento obrigatório
antes de cada AG, reconstrução do domínio na inferência, duplicação da orquestração
entre execução integral e menu, e dependência da população final para os rankings.
As funções públicas antigas são adaptadores para os módulos novos.

## Responsabilidades

| Arquivo | Responsabilidade |
| --- | --- |
| `config.py` | Configurações dataclass/JSON, grade padrão e categorias legadas. |
| `data.py` | Leitura, auditoria, limpeza explícita, extração e cache com hash. |
| `descriptors.py` | Fonte única de atributos para preparação, treinamento e AG. |
| `surrogates.py` | Construção, ajuste e avaliação fora da dobra dos cinco algoritmos. |
| `training.py` | Separação desenvolvimento/teste, CV, ajuste final e persistência. |
| `registry.py` | Contrato de inferência, catálogo, compatibilidade e carregamento. |
| `domain.py` | Domínio de aplicabilidade original e API de compatibilidade. |
| `ga.py` | Operadores originais, objetivo configurável, elitismo e parada. |
| `optimization.py` | Inferência persistida, execuções do AG e rankings do histórico. |
| `reporting.py`, `figures.py` | Relatórios científicos, tabelas e figuras derivadas. |
| `workflow.py` | Composição sequencial dos três módulos e artefatos de compatibilidade. |
| `cli.py`, `interactive.py` | CLI independente e menu de terminal. |
| `experiment.py`, `legacy.py` | Grade/APIs históricas e smoke explicitamente sem CV. |
| `artifacts.py` | Identificadores, hashes, versões e serialização JSON comum. |

Não há nova interface gráfica nem novos serviços externos. A única dependência
direta declarada adicional é joblib, já dependência transitiva do scikit-learn.

## Contratos dos módulos

1. `prepare_data(DataConfig, root, descriptor_sets)` retorna `PreparedDataset`.
   Seu `dataset.json` registra fonte, colunas, objetivo, política, fingerprint e
   versões. `PreparedDataset.load(path)` valida a integridade sem exigir a fonte.
   `.features(descriptors)` calcula ou carrega atributos na ordem solicitada.
2. `train_models(dataset, TrainingConfig, ModelCatalog, output_root)` avalia cada
   configuração e registra um `ModelBundle` por modelo final. A Pipeline, domínio,
   nomes/ordem, dados de referência, hiperparâmetros, seeds e métricas seguem juntos.
3. `optimize(dataset, catalog, output_root, model_ids=..., ga_config=...)` apenas
   carrega modelos. O domínio persistido é consultado, sem novo ajuste; todas as
   sequências avaliadas pelo AG são rastreadas, mesmo que rejeitadas ou eliminadas.

`run_pipeline(FrameworkConfig)` conecta esses contratos. Cada execução cria uma
pasta única. Caches são endereçados pelo conteúdo da fonte e suas configurações;
os CSVs de atributos incluem também representação ordenada e assinatura do extrator.
Corrupção ou alterações no extrator produzem erro explícito, sem reutilização
silenciosa. Dados da mesma base com outro alvo ou sentido têm outro fingerprint.

O contrato exige scikit-learn da mesma versão para carregar modelos; a versão
de Python, NumPy e pandas também fica registrada. Hash de artefato não autentica
uma origem externa: joblib deve ser usado apenas com artefatos confiáveis.

## Avaliação e seleção

O padrão conserva o protocolo original sem holdout. Um holdout opcional é separado
antes da CV; suas linhas nunca aparecem nas previsões fora da dobra. O BR é
centralizado e normalizado em cada subconjunto de treinamento por Pipeline.
O estimador experimental de holdout usa apenas o desenvolvimento. O estimador
final é ajustado em toda a base e recebe outro papel: inferência para o AG.

A grade principal mantém quatro representações simples e seis pares híbridos.
As duas varreduras de k preservam tabelas próprias. Configurações sobrepostas
recebem uma única avaliação/modelo, compartilhada pelas famílias correspondentes:
72 modelos únicos no padrão em vez de 80 avaliações com repetições redundantes.
Não se inclui o MLP silenciosamente na grade integral, pois ela já o excluía;
o algoritmo permanece disponível na CLI/JSON/menu.

A seleção automática 2+2 usa a menor média de RMSE de validação, depois STD e nome.
O catálogo não mistura treinamentos com seeds, divisões ou protocolos diferentes.
Ele procura o treinamento compatível mais recente com dois elegíveis por categoria.
O pipeline restringe a seleção aos IDs que acabou de treinar. Variantes de k fora
das quatro representações principais e combinações com mais de dois descritores
permanecem personalizadas, disponíveis explicitamente. Pares informados em ordem
inversa continuam híbridos; sua ordem de colunas é preservada.

Usar CV para seleção também introduz otimismo na estimativa escolhida. O holdout
permite uma avaliação posterior que não participa da seleção; não foi adicionado
GridSearch ou ajuste automático de hiperparâmetros nesta refatoração.

## Busca, ranks e correções justificadas

O objetivo salvo com dataset/modelo governa torneio, reinserção, parada e ranking.
Uma penalidade ruim é construída no sentido correspondente. Não se deduz o
objetivo de scores negativos ou positivos. `elitism=null` conserva a reinserção
ordenada antiga; um número inteiro reserva explicitamente os melhores pais.

A mudança deliberada dos rankings resolve a limitação anterior de guardar apenas
dez indivíduos da população final. Agora `ga_evaluations.csv` guarda todas as
sequências avaliadas por modelo/execução, com score bruto, aptidão usada e domínio.
A filtragem do domínio ocorre antes da remoção de sequências literalmente repetidas por modelo.
`ga_candidates_by_model.csv` conserva todas as sequências elegíveis distintas por modelo; o Top 10 é recortado
depois dessa operação. `ga_final_populations.csv` conserva a saída populacional.

O ranking geral mantém a previsão mais favorável por sequência, sem ensemble ou
consenso. Essa regra otimista é declarada nos relatórios. Scores do AG são sempre
rotulados como previsão; não há inferência de afinidade real a partir deles.
Quando todos os candidatos são rejeitados, o relatório explica a ausência em vez
de selecionar incompatíveis, extrapolar ou inventar dez linhas.

Resultados anteriores não são sobrescritos. O CSV original contém 295 observações
nesta cópia do repositório; a monografia descreve 296. A implementação documenta
o arquivo efetivamente disponível e não acrescenta uma observação artificial.

Interfaces persistidas e configurações deixam pontos de extensão para futuros
algoritmos e protocolos de avaliação. Aprendizagem ativa, meta-aprendizado e
atualização online permanecem fora do escopo.


## Extensão independente: validação externa

`external_import.py` faz leitura conservadora e auditada de scores/poses externos;
`external_validation.py` associa sequências exatas a avaliações congeladas e modelos
persistidos, calcula métricas e produz artefatos em uma nova pasta. A CLI
`validate-external` não passa por preparação, treinamento ou otimização.
O contrato completo está em [external_validation.md](external_validation.md).
SciPy, já requerida pelo scikit-learn, passa a ser declarada diretamente para as
correlações de Pearson, Spearman e Kendall. Não há nova biblioteca de docking.

`ModelCatalog.table(model_ids)` projeta os mesmos metadados em ordem explícita.
O treinamento usa essa projeção para checkpoints atômicos de `trained_models.csv`;
o resumo de CV e a seleção de modelos preservam seus critérios anteriores.
A identificação desta baseline e a limpeza estão em [static_baseline.md](static_baseline.md).
