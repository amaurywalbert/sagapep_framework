# 4. Resultados e Discussão

## 4.1. Abrangência das evidências experimentais

A avaliação disponível compreende uma campanha de predição e otimização com surrogates estáticos, seguida de docking externo dos candidatos selecionados. Foram examinadas 50 configurações, resultantes da combinação de cinco regressores com quatro representações individuais e seis concatenações de descritores. Cada configuração foi avaliada por validação cruzada repetida de dez folds e dez repetições e, posteriormente, empregada em dez execuções do algoritmo genético (AG), totalizando 500 trajetórias. Os modelos e seus domínios de aplicabilidade permaneceram congelados durante a busca. O acervo permite, portanto, investigar fidelidade preditiva, convergência sob avaliações aproximadas e concordância posterior com docking; não permite avaliar os mecanismos adaptativos, de meta-aprendizado ou de aprendizagem ativa previstos na proposta de tese.

A base local contém 295 sequências distintas, entre 7 e 46 resíduos, com scores de treinamento entre −230,308 e −126,060 e média −176,016. Não houve exclusão de registros na preparação dessa campanha. A diferença em relação aos 296 peptídeos e à média −175,975 relatados por Silva et al. (2024) antecede a limpeza local e não pôde ser explicada com os artefatos disponíveis. Também diferem os procedimentos de validação: o artigo descreve dez folds, enquanto a execução local registra dez repetições desse procedimento. Essas diferenças, somadas à ausência de comprovação de identidade do protocolo externo, restringem as comparações com a publicação a uma análise indireta.

O conjunto externo reúne 483 sequências únicas com referências de rank 1 provenientes de 54 jobs do HPEPDOCK. Essas sequências sustentam 570 associações modelo–sequência, das quais 500 correspondem aos dez candidatos finais de cada modelo. As associações compartilham avaliações e não são 570 consultas independentes ao oráculo. As 48.277 poses constituem alternativas conformacionais, não réplicas experimentais. O protocolo persistido está marcado como `UNVERIFIED`, com alvo `unknown`; consequentemente, nenhuma associação satisfaz os requisitos formais de comparabilidade com o treinamento. Os resultados externos apresentados a seguir são diagnósticos exploratórios de scores, sem atribuição de energia livre de ligação experimental ou de atividade antiviral.

## 4.2. Fidelidade preditiva e efeito da representação

A combinação BR+AAL+CKSNAP, com k=5, apresentou o menor RMSE médio de validação: 12,541 ± 1,812, acompanhado de MAE 9,901 e R² médio por fold 0,551. Entre as representações individuais, o melhor resultado foi BR+CKSNAP, com RMSE 13,918 ± 1,760. A diferença corresponde a uma redução descritiva interna de 9,89%, tomando o RMSE do melhor modelo simples como denominador. O resultado favorece a hipótese de que, nesta base e neste regressor, a concatenação das contagens de pares adjacentes com a representação de pares espaçados fornece informação preditiva complementar. Não demonstra, isoladamente, que representações híbridas sejam superiores em outras bases ou que essa redução se preserve após a seleção do modelo em um teste independente.

**Tabela 1. Recorte do desempenho preditivo local e valores publicados para configurações correspondentes. RMSE e MAE em unidades de score do treinamento. Média ± DP local entre 100 folds correlacionados; R² é a média por fold. Os valores publicados são de Silva et al. (2024), Tabela I, e não reproduções locais.**

| Configuração | Atributos | RMSE local | MAE local | R² local | RMSE publicado |
|---|---:|---:|---:|---:|---:|
| BR + AAL + CKSNAP k=5 | 800 | 12,541 ± 1,812 | 9,901 | 0,551 | Não avaliado |
| RF + AAC + CKSAAGP k=1 | 45 | 13,549 ± 1,794 | 10,873 | 0,479 | Não avaliado |
| BR + CKSNAP k=5 | 400 | 13,918 ± 1,760 | 11,118 | 0,449 | 14,5 ± 1,9 |
| RF + AAC | 20 | 14,025 ± 1,818 | 11,133 | 0,443 | 14,6 ± 2,0 |
| BR + AAL | 400 | 14,597 ± 2,241 | 11,374 | 0,391 | 14,1 ± 2,6 |
| SVR + AAL | 400 | 18,940 ± 2,150 | 15,089 | 0,000 | 15,6 ± 2,0 |
| MLP + AAL | 400 | 19,487 ± 2,139 | 15,627 | −0,059 | 15,9 ± 2,1 |
| KNN + CKSNAP k=5 | 400 | 20,430 ± 2,350 | 16,682 | −0,187 | 20,7 ± 2,2 |

O detalhamento das 50 configurações e das 20 correspondências publicadas está na [Tabela 1 completa](tabelas/tabela_1_cv.md). Não há equivalência suficiente para interpretar as diferenças entre as duas campanhas como ganhos relativos do framework.

![Figura 1](figuras/figura_1_cv.png)

**Figura 1.** RMSE médio das 50 configurações na validação cruzada 10×10. Valores menores indicam melhor concordância com os scores da base. As células representam configurações avaliadas nas mesmas partições, sem constituir experimentos com bases independentes.

A vantagem da concatenação não foi uniforme entre algoritmos (Figura 1). RF+AAC+CKSAAGP obteve RMSE 13,549, enquanto a concatenação AAL+CKSNAP não favoreceu RF na mesma extensão observada para BR. KNN e SVR mantiveram erros superiores aos melhores resultados de BR e RF. O contraste evidencia uma interação entre representação e indutor: ampliar a dimensionalidade pode acrescentar informação útil para um modelo e dificultar a estimação para outro. Como os hiperparâmetros foram mantidos fixos e a campanha não incluiu uma busca aninhada específica para cada representação, não é possível separar integralmente o efeito do descritor do efeito de adequação dos parâmetros do regressor.

O desempenho do MLP merece atenção particular. Os 1.000 ajustes de validação desse algoritmo atingiram o limite de iterações registrado, e as previsões OOF exibiram pequena amplitude frente à dispersão dos alvos (Figura 2). MLP+AAL apresentou R² médio negativo e RMSE 19,487, sem vantagem numérica sobre a referência adicional que prevê a média do treinamento de cada fold, cujo RMSE médio foi 19,289. Essa referência foi calculada analiticamente com as mesmas partições, sem novo treinamento de surrogate. O resultado caracteriza uma limitação da configuração efetivamente executada; não estabelece uma limitação geral de redes neurais para o problema, nem permite atribuir a discrepância com o artigo a uma causa única.

![Figura 2](figuras/figura_2_oof.png)

**Figura 2.** Scores observados e média das dez previsões fora da dobra por sequência para configurações selecionadas. Cada painel contém 295 sequências; a reta tracejada representa identidade. A agregação visual das previsões por sequência não corresponde à fórmula usada para calcular os RMSEs médios da Tabela 1.

O diagnóstico por comprimento também mostra que o erro global não representa uniformemente o espaço de sequências. Para BR+AAL+CKSNAP, os RMSEs agrupados das previsões OOF foram 13,549 nas 61 sequências de 7–10 resíduos, 11,381 nas 174 de 11–20 e 15,078 nas 60 de 21–46. Os vieses correspondentes foram −5,691, −0,878 e +5,733. Há, assim, uma mudança descritiva de calibração associada ao comprimento: scores de peptídeos curtos tendem a ser previstos como mais favoráveis, enquanto o sentido se inverte no grupo longo. Essa associação não identifica um mecanismo causal, mas é relevante porque o AG explora comprimentos de 2–10, concentrando-se no extremo curto e incluindo uma faixa ausente do treinamento.

![Figura 3](figuras/figura_3_residuos.png)

**Figura 3.** Resíduo médio OOF por sequência em função do comprimento e sua distribuição para BR+AAL+CKSNAP k=5. Resíduo é previsão menos observação; valores negativos indicam previsão mais favorável que o score de treinamento. A figura usa 295 resíduos médios, enquanto a análise por comprimento utiliza todas as previsões OOF correspondentes, conforme [cv_comprimento.csv](tabelas/cv_comprimento.csv).

As estimativas de dispersão da Tabela 1 descrevem os folds efetivamente executados. Como eles compartilham dados de treinamento e as repetições reutilizam as mesmas sequências, seu desvio-padrão não é um erro-padrão de 100 amostras independentes. Além disso, a representação vencedora foi escolhida com a própria CV reportada, sem teste reservado. Não se efetuaram testes de significância ingênuos entre folds nem se atribuíram intervalos populacionais às médias de validação. A ausência de duplicatas exatas e o ajuste do normalizador dentro de cada fold afastam duas formas específicas de contaminação, mas não eliminam o risco de dependência entre sequências próximas; foram identificados 14 pares separados por uma única edição textual na base. Uma avaliação por grupos de similaridade seria necessária para investigar a sensibilidade a esse desenho de partição.

## 4.3. Fidelidade após seleção evolutiva: reanálise do SAGAPEP original

A distinção entre validação na base e avaliação dos candidatos escolhidos pelo otimizador já aparece nos resultados publicados. A reanálise dos dez pares da Tabela II de Silva et al. (2024) produziu MAE 25,208, RMSE 30,504 e viés −23,229. As médias recalculadas foram −265,3248 para as previsões e −242,0963 para o HPEPDOCK. A linha de médias impressa na tabela omite ambos os sinais negativos; os cálculos apresentados aqui preservam os dez valores individuais e não propagam essa inconsistência editorial.

**Tabela 2. Reanálise dos dez candidatos publicados em Silva et al. (2024), Tabela II, p. 7. Estatísticas descritivas da seleção publicada, sem testes inferenciais.**

| Indicador | Resultado |
|---|---:|
| Melhor score posterior | −272,136 |
| Média dos scores posteriores | −242,0963 |
| Candidatos abaixo do melhor score da base publicada | 8 de 10 |
| MAE das previsões | 25,208 |
| RMSE das previsões | 30,504 |
| Viés, previsto − observado | −23,229 |
| Spearman entre previsão e observação | −0,236 |
| Kendall tau-b | −0,156 |
| Interseção entre os três primeiros previstos e observados | 0 de 3 |

Os pares, resíduos e ranks individuais estão em [tabela_2_sagapep.csv](tabelas/tabela_2_sagapep.csv).

![Figura 4](figuras/figura_4_sagapep.png)

**Figura 4.** Concordância e resíduos recalculados a partir da Tabela II publicada. Os identificadores Pep1–Pep10 são os do artigo, sem associação presumida a sequências locais. A reta tracejada indica identidade, e a linha horizontal indica erro nulo.

O candidato com a menor previsão, Pep4, foi apenas o quarto colocado pela avaliação posterior. Escolhê-lo em lugar do melhor dos dez implicaria uma diferença desfavorável de 24,249 unidades de score. Pep10 apresentou o maior erro absoluto, 56,420, e os três candidatos mais bem classificados pela previsão não coincidiram com os três melhores pelo docking. Esses resultados indicam que a seleção publicada obteve candidatos com scores favoráveis em relação à base, mas não preservou adequadamente a ordenação interna prevista. A capacidade de produzir candidatos promissores e a fidelidade do surrogate nos extremos são dimensões diferentes.

O RMSE após seleção é maior que o valor de CV 14,1 ± 2,6 destacado no artigo. Essa diferença não constitui um teste formal de degradação: os candidatos são escolhidos pelo próprio processo de otimização, e o conjunto de CV responde a outro mecanismo de amostragem. Uma interpretação plausível é que a busca favoreça regiões em que o erro preditivo seja otimista, fenômeno relacionado à exploração das limitações do surrogate e à *optimizer's curse*. Mudanças de distribuição e extrapolação são explicações adicionais. Como não estão disponíveis os descritores dos candidatos publicados, suas distâncias ao treinamento e avaliações de candidatos não selecionados, esses mecanismos não podem ser isolados ou considerados comprovados. A evidência sustenta a necessidade de avaliar os erros na distribuição induzida pela busca, sem demonstrar, por si só, que um mecanismo adaptativo específico os corrigiria.

## 4.4. Convergência, estabilidade e diversidade na campanha local

Os registros locais mostram redução do melhor fitness previsto ao longo das gerações, acompanhada de perda de unicidade nas populações (Figura 5). Para BR+AAL+CKSNAP, a média do melhor valor passou de −191,276 na geração inicial para −243,469 na geração final. Para BR+CKSNAP, passou de −201,883 para −253,933. A configuração de menor RMSE de CV, portanto, não foi a que produziu os scores finais previstos mais negativos. O resultado é consistente com a distinção entre ajustar melhor a distribuição de treinamento e oferecer extremos numéricos mais favoráveis para o otimizador.

**Tabela 3. Melhores scores previstos finais em dez execuções por modelo congelado. IC t de 95% para a média condicional ao modelo e à base, com nove graus de liberdade. A última coluna é a média de sequências únicas entre 50 indivíduos na geração final.**

| Configuração | Média ± DP | IC95% da média | Unicidade final |
|---|---:|---:|---:|
| BR + AAL + CKSNAP k=5 | −243,469 ± 2,790 | [−245,465; −241,473] | 2,7 |
| BR + CKSNAP k=5 | −253,933 ± 3,924 | [−256,740; −251,126] | 4,3 |
| BR + AAL | −235,427 ± 3,038 | [−237,600; −233,253] | 1,2 |
| RF + AAC | −218,400 ± 2,751 | [−220,368; −216,432] | 15,1 |
| MLP + AAL | −173,111799 ± 0,000029 | [−173,111820; −173,111778] | 1,3 |

Os resultados das 50 configurações estão na [Tabela 3 completa](tabelas/tabela_3_ag.md). Os intervalos não abrangem incerteza de treinamento em novas bases e não foram ajustados para a seleção entre configurações.

![Figura 5](figuras/figura_5_convergencia.png)

**Figura 5.** Média e DP do melhor fitness previsto por geração e média de sequências únicas nas dez execuções de configurações selecionadas. A geração zero corresponde à população inicial. As faixas descrevem a variabilidade entre sementes, sem avaliações reais intermediárias do oráculo.

![Figura 6](figuras/figura_6_execucoes.png)

**Figura 6.** Distribuição do melhor score previsto final em dez execuções por configuração. Caixas representam quartis, linha central a mediana e triângulos a média. A pequena dispersão do MLP deve ser interpretada junto à quase constância de suas previsões e ao erro de validação.

Para BR+AAL+CKSNAP, a última melhoria do melhor fitness ocorreu, em média, na geração 39,1; para BR+CKSNAP, na geração 41,3. Em RF+AAC, quatro das dez execuções não melhoraram esse valor após a geração 20. Essas observações caracterizam estabilização das trajetórias, mas não identificam ótimo global nem distinguem, sem controles adicionais, convergência suficiente de estagnação prematura. No caso do MLP+AAL, a variação entre execuções extremamente pequena coexistiu com baixo desempenho de predição; estabilidade numérica não representa robustez científica quando o avaliador oferece pouca diferenciação entre soluções.

A unicidade média final de 2,7 e 4,3 sequências para os dois modelos BR destacados mostra forte concentração populacional. Entretanto, os Top 10 são formados a partir dos candidatos elegíveis reunidos em todas as execuções, e não somente da população final. As 500 posições desses conjuntos correspondem a 480 sequências únicas. Esse resultado documenta diversidade por identidade exata, mas não equivale à cobertura uniforme do espaço de busca ou à diversidade funcional. As distâncias de Levenshtein, fornecidas em [diversidade_top10.csv](tabelas/diversidade_top10.csv), complementam a contagem, sem substituir caracterização estrutural. A mediana da distância mínima absoluta das 483 sequências externas à base foi de seis edições, e uma sequência era idêntica a um registro de treinamento; novidade textual e novidade biológica permanecem distintas.

Os modelos também induziram distribuições de comprimento diferentes. Em 43 das 500 posições dos Top 10, os peptídeos tinham menos de sete resíduos, abaixo do mínimo observado no treinamento. O caso MLP+CKSAAGP selecionou exclusivamente tripeptídeos. A aceitação desses candidatos pelo domínio geométrico evidencia que proximidade no espaço dos descritores não assegura cobertura da variável comprimento nem fidelidade na nova região. Não se pode atribuir ao AD um efeito protetor quantitativo sem uma ablação com e sem o filtro sob orçamento comparável.

## 4.5. Concordância externa e qualidade dos candidatos selecionados

A avaliação externa exploratória revelou ampla heterogeneidade entre os conjuntos selecionados. Os RMSEs dos Top 10 variaram de 6,296 a 86,608 (Tabela 4). Essa amplitude não deve ser interpretada como um ranking geral de capacidade preditiva, pois cada modelo selecionou seu próprio conjunto e, assim, foi avaliado em uma distribuição diferente. Além disso, a ausência de protocolo verificado impede decompor os resíduos em erro do surrogate, variabilidade do docking e mudança sistemática entre acervos.

**Tabela 4. Diagnósticos exploratórios em dez candidatos selecionados por modelo. Viés = previsão congelada − score externo de rank 1. As correlações indefinidas decorrem de previsões constantes. Nenhuma linha constitui comparação formal com o treinamento.**

| Configuração | RMSE | Viés | Spearman | Melhor score externo | Média externa |
|---|---:|---:|---:|---:|---:|
| RF + CKSAAGP k=1 | 6,296 | +1,179 | Indefinida | −230,354 | −217,992 |
| BR + AAL | 9,145 | −3,271 | 0,316 | −251,078 | −234,536 |
| BR + AAL + CKSNAP k=5 | 17,882 | −15,160 | −0,358 | −251,455 | −230,326 |
| BR + CKSNAP k=5 | 44,392 | −42,096 | 0,006 | −252,125 | −215,106 |
| MLP + CKSAAGP k=1 | 86,608 | −85,939 | Indefinida | −108,212 | −87,396 |

O arquivo [tabela_4_externa.csv](tabelas/tabela_4_externa.csv) também apresenta MAE, MSE, R², Kendall e resultados no conjunto completo de associações por modelo. Esse conjunto adicional inclui candidatos fora dos Top 10 e, em nove associações, rejeitados pelo domínio; suas métricas não devem ser confundidas com as desta tabela.

![Figura 7](figuras/figura_7_externa.png)

**Figura 7.** Previsões congeladas e scores externos nos Top 10 de configurações selecionadas. A reta indica identidade numérica. Os painéis usam conjuntos e escalas próprios e são exploratórios, com protocolo externo não verificado.

O menor RMSE externo, obtido por RF+CKSAAGP, coexistiu com dez previsões empatadas. Nesse subconjunto, o modelo não oferece ordenação dos candidatos; a correlação é indefinida, e desempates determinísticos não acrescentam informação preditiva. Foram identificadas previsões constantes, à precisão de nove casas decimais, nos Top 10 de nove configurações. Esse resultado demonstra uma limitação prática de interpretar o RMSE isoladamente: concordância em torno do centro de um conjunto restrito pode coexistir com incapacidade de priorizar o candidato mais favorável. No extremo oposto, os tripeptídeos de MLP+CKSAAGP receberam previsões próximas de −173,334, enquanto a média externa foi −87,396. A discrepância é substancial, mas não permite quantificar quanto decorre da extrapolação de comprimento e quanto decorre de diferenças no protocolo externo.

Para BR+AAL+CKSNAP, o RMSE exploratório dos dez selecionados foi 17,882, com viés −15,160 e Spearman −0,358. O resultado contrasta com seu menor RMSE de CV e reforça a necessidade de separar fidelidade média na base de fidelidade no conjunto induzido pela otimização. BR+CKSNAP apresentou a média prevista final mais negativa entre as configurações da Tabela 3, mas seu Top 10 teve viés exploratório −42,096 e correlação próxima de zero. Em conjunto, esses diagnósticos justificam investigar calibração e seleção sob deslocamento de distribuição; não comprovam que a atualização online, ainda não avaliada, produziria melhor desempenho.

**Tabela 5. Dez menores scores externos entre 483 sequências únicas. Valores observados no HPEPDOCK, com protocolo não verificado; menores valores são preferidos na ordenação numérica.**

| Sequência | Resíduos | Score externo |
|---|---:|---:|
| FYRFYYYRYG | 10 | −274,111 |
| YRFYGGGPY | 9 | −259,439 |
| FIYTWTYCYT | 10 | −255,048 |
| GYGYGPYRFF | 10 | −254,615 |
| FYFGYYYRYR | 10 | −253,742 |
| FYRGRFYYYY | 10 | −253,342 |
| PYFRYFSYRY | 10 | −253,022 |
| PYFRYFRYF | 9 | −252,961 |
| YFRYAFRYFR | 10 | −252,468 |
| FIYTWTYTYT | 10 | −252,150 |

As associações com modelos e previsões estão em [tabela_5_candidatos.csv](tabelas/tabela_5_candidatos.csv). Nenhuma dessas dez sequências coincide exatamente com uma sequência da base local.

O menor score observado foi −274,111 para `FYRFYYYRYG`, candidato associado a BR+AAC, cuja previsão era −248,453. A presença desse candidato no grupo de previsões empatadas ilustra que a melhor avaliação posterior pode ocorrer sem que o modelo tenha antecipado sua vantagem relativa. O valor é numericamente menor que −272,136 publicado por Silva et al. (2024), porém não constitui evidência de superioridade: o receptor atual não está confirmado, o orçamento global é diferente e os critérios de seleção não são equivalentes. A média −198,936 dos 483 scores externos também não deve ser contraposta à média −242,096 dos dez candidatos publicados, pois os conjuntos incluem números e tipos de candidatos distintos.

Uma verificação adicional foi possível para `RFGYGYGPY`, presente nos dois acervos locais: o score de treinamento foi −230,308 e o externo foi −222,372, diferença de +7,936. O resultado demonstra uma discrepância para uma sequência compartilhada, sem identificar sua causa. Uma única observação não permite estimar a variabilidade do oráculo nem justificar uma correção de escala. Sua existência torna especialmente inadequado tratar a convenção de sinais ou o nome HPEPDOCK como comprovação suficiente de equivalência entre protocolos.

## 4.6. Custos observados e ausência de evidência adaptativa

A soma dos tempos registrados nos 5.000 folds foi de 10.474,164 s; o relatório de treinamento informa 10.599,30 s de duração global, e a otimização registra 533,693 s. Os tempos por fold incluem ajuste, previsão e cálculo de métricas, não constituindo uma medida isolada de treinamento ou inferência. O MLP respondeu por 8.810,296 s dessa soma, enquanto RF respondeu por 1.599,276 s. Nesta configuração, o maior custo do MLP não se acompanhou de melhor fidelidade de validação. A observação caracteriza o custo do protocolo executado, sem permitir comparar eficiência entre máquinas, implementações ou oráculos.

Durante o AG, foram registradas 799.308 avaliações em caches por execução e 792.307 pares modelo–sequência distintos no cache compartilhado por modelo. Esses números representam o uso do surrogate, não consultas reais de docking. O acervo externo contém 483 referências selecionadas, enquanto o banco operacional contém 530 avaliações, incluindo registros adicionais e réplicas. Sem uma cronologia de consultas efetivas, contabilização completa dos envios e tempos de docking, não é possível construir uma curva válida de melhor solução confirmada por número acumulado de consultas nem estimar economia computacional ou *speedup*.

Os modelos não foram retreinados com as avaliações externas, e não há resultados longitudinais de atualização do erro, comparação com aquisição aleatória ou tarefas de adaptação com poucas amostras. A seleção por CV no catálogo antecede a otimização e não equivale à escolha dinâmica de modelos. Da mesma forma, persistência incremental em SQLite, reaproveitamento de avaliações e exportação de candidatos pendentes são mecanismos de rastreabilidade e gerenciamento operacional; não demonstram aprendizagem ativa ou meta-aprendizado. A ausência desses experimentos impede responder às hipóteses sobre eficiência de aquisição, adaptação a novos alvos e sinergia entre componentes.

## 4.7. Síntese crítica, ameaças à validade e implicações científicas

As evidências disponíveis sustentam três contribuições delimitadas: comparação reprodutível de representações e regressores sob um protocolo comum, caracterização da busca evolutiva condicional a modelos estáticos e diagnóstico rastreável da discordância entre previsões e avaliações posteriores. A contribuição empírica adicional em relação ao artigo original inclui o exame das representações híbridas e o acompanhamento de diversidade, domínio e associação entre candidatos e modelos. Não foi demonstrado um framework adaptativo integrado, e a infraestrutura de reprodução não deve ser interpretada como validação das hipóteses centrais da tese.

**Tabela 6. Estado das hipóteses e alcance das conclusões.**

| Questão | Evidência disponível | Conclusão permitida |
|---|---|---|
| Representações híbridas melhoram a fidelidade? | BR+AAL+CKSNAP com menor RMSE de CV local | Evidência descritiva favorável, dependente de algoritmo/base e de confirmação externa |
| Menor erro de CV assegura melhor busca? | Configurações vencedoras de CV e de extremo previsto diferem; concordância externa heterogênea | Não demonstrado; métricas devem ser avaliadas separadamente |
| O domínio assegura fidelidade após seleção? | Candidatos aceitos com erros exploratórios elevados e comprimentos inéditos | Garantia não sustentada; efeito causal exige ablação |
| A adaptação reduz degradação preditiva? | Ausência de modelos atualizados e de controles | Não testado |
| AL melhora eficiência de consultas? | Ausência de aquisição/controle aleatório e curva por consultas | Não testado |
| Há benefício adicional de integrar AL e meta-aprendizado? | Sem desenho fatorial ou framework online avaliado | Não testado |
| O framework supera SAGAPEP com orçamento equivalente? | Campanhas e protocolos não equivalentes | Não demonstrado |
| Diversidade e robustez são preservadas? | Forte concentração populacional; sementes condicionais; diversidade textual parcial | Não demonstrado de forma geral |

A validade interna é limitada pela escolha de configurações na mesma CV utilizada para reportar seus erros e pela ausência de ablações capazes de separar efeitos de representação, domínio e estratégia de busca. O ranking global usa a menor previsão elegível entre modelos para cada sequência, o que pode favorecer previsões excessivamente otimistas quando os erros e a calibração dos modelos diferem. Essa regra não é um ensemble calibrado, e não há experimento que quantifique seu efeito. A validação externa é condicionada à seleção dos candidatos; seu erro não estima automaticamente o erro em sequências aleatórias ou em novos alvos.

A validade de construção exige distinguir score de docking, previsão bruta e fitness penalizado pelo domínio. Igualmente, o número de poses não representa replicação independente, a unicidade textual não demonstra diversidade estrutural e scores favoráveis não comprovam afinidade experimental, inibição viral ou segurança. A validade externa permanece restrita a uma base pequena, a uma campanha histórica e a um acervo de docking de identidade estrutural incompleta. As dez sementes por configuração quantificam variabilidade estocástica da busca sob o mesmo avaliador, sem representar replicação entre bases, receptores ou condições laboratoriais.

Para avançar da baseline para a avaliação das hipóteses adaptativas, o requisito prioritário é estabelecer a identidade dos protocolos e uma avaliação externa comum, preservada da seleção. Em seguida, comparações entre surrogate estático, retreinamento convencional, gestão dinâmica, AL e meta-aprendizado precisam compartilhar orçamento real e relatar qualidade confirmada por consulta, custos de atualização e diversidade. O diagnóstico atual oferece motivação empírica para esses estudos: a qualidade de predição na base, a exploração numérica pelo otimizador e a qualidade posterior dos candidatos podem divergir substancialmente. A contribuição científica da adaptação deverá ser demonstrada pela redução dessas discrepâncias ou pelo melhor uso de consultas reais em controles adequados, e não inferida da sua necessidade conceitual.

### Referência examinada

SILVA, E. A. D. et al. *A Surrogate-Assisted Genetic Algorithm Framework to Discover Peptides Against COVID-19 Virus*. 2024 IEEE Congress on Evolutionary Computation (CEC), 2024. DOI: 10.1109/CEC60901.2024.10611783. [PDF local](../../docs/references/sagapep_cec2024.pdf).

Nota editorial: as tabelas em CSV preservam a precisão dos cálculos; o texto utiliza arredondamento. O inventário, os scripts e a rastreabilidade acompanham esta seção como material suplementar. Os resultados de meta-aprendizado e AL descritos como esperados na proposta não integram as evidências desta seção.
