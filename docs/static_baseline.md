# SAGAPEP Static Baseline

A **v0.7.0 — Complete Thesis Baseline** preserva estes contratos científicos da
**v0.6.0 — Thesis Static Baseline**, mantida como referência histórica, e consolida
a infraestrutura operacional e a análise externa exploratória. A
[referência da tese](thesis_baseline.md) reúne instalação,
identidade da tag, dados e evidências; este documento detalha a metodologia.

A baseline estática é a referência computacional para comparar futuras estratégias
adaptativas. O estimador final e seu Domínio de Aplicabilidade (AD) permanecem
congelados durante o AG; a validação externa não retroalimenta o modelo.

`v0.3.0` identifica a consolidação modular inicial; `v0.4.0` acrescenta o importador
nativo HPEPDOCK. A consolidação atual preserva esse método, reunindo interfaces,
correções de engenharia e documentação. O [registro histórico da v0.3.0](history/static_baseline_v0.3.0.md)
permanece integralmente identificado; suas contagens não são resultados de uma
nova execução desta versão.

## Dados e descritores

A cópia versionada de `data/base_uesb.csv` contém 295 observações, embora a
monografia mencione 296. Não é acrescentada uma observação artificial.
Os defaults são `peptide_fasta_sequence`, `best_docking_score` e minimização.
Outras bases, colunas e sentidos são configuráveis e recebem identidade própria.

A preparação normaliza maiúsculas/espaços externos e audita ausências, resíduos
inválidos, alvos não finitos, duplicatas e conflitos. Duplicatas idênticas são
removidas; alvos conflitantes interrompem por padrão ou são excluídos com política
explícita. Não se calcula média para resolver conflitos. Literal `NA` é sequência,
não marcador de ausência; a correção de leitura é registrada no contrato do cache.

| Representação | Definição e dimensão |
| --- | --- |
| AAC | Frequência dos 20 aminoácidos. |
| AAL | Contagem bruta dos 400 pares adjacentes ordenados. |
| CKSNAP:k | Pares de resíduos até distância k, contribuição máxima por posição inicial, normalização por N−1; 400 atributos. |
| CKSAAGP:k | Mesma regra para cinco grupos de resíduos; 25 atributos. |

Os descritores CK aceitam k de 1 a 5. Essa definição implementa as equações do
projeto; não deve ser substituída por outra fórmula homônima. A ordem dos atributos
é parte do contrato. Há oito matrizes históricas disponíveis para conferência:
AAC, AAL, CKSNAP:1–5 e CKSAAGP:1. Não há matriz externa para CKSAAGP:2–5.

## Modelos e treinamento

| Modelo surrogate | Default |
| --- | --- |
| BR | BayesianRidge com centralização e norma L2 legadas por atributo, em Pipeline. |
| RF | 200 árvores, `n_jobs=1`, seed do experimento. |
| KNN | 10 vizinhos. |
| SVM/SVR | Kernel polinomial, grau 3, C=1; os dois nomes são aceitos. |
| MLP | Camadas (100,300,500), tanh, máximo de 300 épocas. |

A CV padrão usa 10 partições × 10 repetições, seed 42, com RMSE, MAE e R² fora
da dobra. O desvio entre dobras é amostral e não é intervalo de confiança. Avisos
de convergência são registrados, sem alterar automaticamente os hiperparâmetros.
O teste reservado é opcional e desligado por padrão; quando usado, fica fora da
CV e não participa da seleção. O ajuste final para o AG utiliza toda a base.

A grade principal tem quatro representações simples e seus seis pares híbridos.
Com as varreduras de k são 18 representações únicas × BR/RF/KNN/SVM = 72 modelos.
MLP permanece disponível por escolha explícita. O menu personalizado permite
selecioná-lo; não é incluído silenciosamente na grade padrão da CLI.

A seleção padrão usa dois simples e dois híbridos do mesmo treinamento, ordenados
por RMSE médio, STD e nome. A seleção de todos usa o treinamento compatível mais
recente, preservando sua separação de outros treinamentos. Cada bundle registra
dados, atributos, AD, seeds, versões, hiperparâmetros e métricas.

## Algoritmo Genético e AD

Defaults: população 50, torneio 3, 50 gerações, cruzamento 1,0, mutação 0,30,
comprimentos 2–10, dez execuções e seed 42. A seed por configuração/finalidade/run
é derivada de assinatura estável. A inicialização usa o alfabeto canônico de 20 resíduos.

O torneio não repõe o vencedor; o cruzamento é de dois pontos; substituição de
duas posições e permutação são operadores independentes. A reinserção padrão
ordena pais e filhos. Elitismo explícito, patience, min_delta e target_fitness são
opções existentes; não foram adicionados operadores nesta consolidação.

O AD usa StandardScaler e vizinho euclidiano. O limiar é o percentil 95 das
distâncias de cada amostra ao outro vizinho mais próximo do treinamento; candidatos
são comparados ao vizinho de treinamento. Distâncias iguais ao limiar são aceitas.
Fora do AD, o fitness é penalizado no sentido da otimização, preservando o score
bruto para auditoria. Não se trata de incerteza calibrada.

## Seleção e avaliação externa

Rankings usam apenas candidatos aceitos no AD e todas as avaliações do AG.
Repetições literais são removidas por modelo; sequências distintas permanecem
distintas mesmo com os mesmos atributos/scores. O Top 10 não depende apenas da
população final. O ranking geral retém a previsão mais favorável por sequência
entre modelos, sem calcular consenso.

Docking externo é realizado fora do framework. Sequências exatas são associadas
às previsões congeladas; uma sequência pode ter sido avaliada por vários modelos.
A referência é rank 1 quando documentada como comparável ao alvo original.
Fórmulas e condições de RMSE, MAE, bias, R², correlações, regret e Precision@K estão
no [contrato de validação externa](external_validation.md).

## Limitações e interpretação

- CV aleatória por sequência não controla homologia; seleção pela mesma CV pode
  produzir otimismo. Previsões repetidas de uma observação não são amostras independentes.
- O modelo final usa toda a base; o teste opcional avalia um estimador separado.
  Não se pode apresentar o erro do ajuste final no treino como generalização.
- O AG explora o surrogate e pode favorecer extremos. O ranking entre modelos
  também é otimista; diversidade/convergência não demonstram qualidade biológica.
- AD não elimina todos os erros nem fornece incerteza calibrada. Limitações de
  descritores e representação permanecem parte da baseline, sem mudanças de método.
- Docking de candidatos selecionados é uma avaliação parcial e enviesada pela busca.
  Não permite atribuir degradação a gerações sem amostragem temporal apropriada.
- ITScore não é energia livre experimental. Scores, poses e evidência biológica
  têm papéis distintos; não foram realizados síntese ou ensaios biológicos.

Aprendizagem ativa, meta-aprendizado e atualização online pertencem a versões futuras.
As [evidências executadas](validation.md) e o [relatório de consolidação](consolidation.md)
delimitam o que foi verificado sem repetir a grade integral nesta revisão.
