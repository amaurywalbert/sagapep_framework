# Comparação científica com SAGAPEP

Referência examinada: Silva et al. (2024), *A Surrogate-Assisted Genetic Algorithm Framework to Discover Peptides Against COVID-19 Virus*, CEC, DOI 10.1109/CEC60901.2024.10611783. Fonte local: `docs/references/sagapep_cec2024.pdf`. As páginas indicadas são as páginas físicas do PDF. As pp. 6–7 foram renderizadas e conferidas visualmente, incluindo Tabelas I–II e Figuras 4–5. A proposta de tese foi usada para delimitar objetivos futuros, sem converter suas expectativas em resultados.

## 1. Protocolo e resultados publicados

A Seção III-A, p. 3, informa 296 peptídeos de 7–46 resíduos, avaliados com HPEPDOCK contra Spike/RBD de SARS-CoV-2, com scores de −230,308 a −126,060. A média −175,975 aparece na Seção V, p. 7. A identificação exata do receptor, sítio, preparação e partições não é recuperável pelos dados individuais fornecidos com este repositório.

A Seção IV-A, p. 6, descreve uma CV de dez folds, usando cada subconjunto uma vez como teste. A frase sobre repetir dez vezes refere-se ao percurso pelos dez folds; não descreve dez repetições independentes de 10-fold. Declara grid search e informa BR com normalização, RF com 200 árvores, KNN com 10 vizinhos, SVR polinomial de grau 3/C=1 e MLP tanh/(100,300,500)/300 épocas. CKSNAP usa k=5; CKSAAGP, k=1. Não há observações individuais publicadas para reconstruir testes pareados ou confirmar como a seleção de hiperparâmetros foi separada da avaliação.

**Tabela A. Transcrição integral da Tabela I, p. 6: RMSE publicado, média ± DP.**

| Modelo | AAC | AAL | CKSNAP | CKSAAGP |
|---|---:|---:|---:|---:|
| BR | 15,3 ± 2,1 | 14,1 ± 2,6 | 14,5 ± 1,9 | 16,0 ± 1,9 |
| RF | 14,6 ± 2,0 | 16,7 ± 2,4 | 15,0 ± 1,9 | 14,3 ± 1,9 |
| KNN | 17,2 ± 1,9 | 19,1 ± 2,4 | 20,7 ± 2,2 | 17,7 ± 2,5 |
| SVM | 14,5 ± 2,0 | 15,6 ± 2,0 | 14,9 ± 2,2 | 15,3 ± 2,0 |
| MLP | 19,2 ± 2,2 | 15,9 ± 2,1 | 19,2 ± 2,2 | 19,2 ± 2,2 |

Transcrição legível por máquina: [sagapep_tabela_I.csv](tabelas/sagapep_tabela_I.csv). O rótulo SVM foi preservado na transcrição; o cruzamento com a implementação local o associa a SVR.

A Seção IV-B, p. 6, descreve dez execuções do AG, população 50, torneio 3, crossover 100%, mutação 30%, 50 gerações e máximo de dez resíduos. A Seção III-B, p. 5, permite comprimentos a partir de dois resíduos. A Figura 4, p. 7, apresenta a média do melhor fitness previsto por geração; a Figura 5 ordena scores da base e dos candidatos posteriormente avaliados. Não se digitalizaram pontos das curvas para criar réplicas ou intervalos artificiais. A Figura 4 não demonstra melhora do score real a cada geração, pois a busca é guiada por surrogate estático.

## 2. Tabela II e fidelidade nos candidatos selecionados

**Tabela B. Pares originais e erros recalculados. Erro = previsão − avaliação posterior. Valores menores são preferidos.**

| Candidato | SAGAPEP publicado | HPEPDOCK publicado | Erro | Rank previsto entre 10 | Rank observado entre 10 |
|---|---:|---:|---:|---:|---:|
| Pep1 | −267,138 | −272,136 | +4,998 | 4 | 1 |
| Pep2 | −252,585 | −255,732 | +3,147 | 9 | 2 |
| Pep3 | −252,200 | −253,951 | +1,751 | 10 | 3 |
| Pep4 | −279,509 | −247,887 | −31,622 | 1 | 4 |
| Pep5 | −264,281 | −246,508 | −17,773 | 7 | 5 |
| Pep6 | −276,858 | −238,074 | −38,784 | 2 | 6 |
| Pep7 | −260,981 | −236,144 | −24,837 | 8 | 7 |
| Pep8 | −266,385 | −230,651 | −35,734 | 5 | 8 |
| Pep9 | −266,138 | −229,127 | −37,011 | 6 | 9 |
| Pep10 | −267,173 | −210,753 | −56,420 | 3 | 10 |

As colunas individuais foram preservadas; a linha publicada `Average 265.324 242.0963` omite os dois sinais negativos. Recalculando os dez pares, obtêm-se médias −265,3248 (previsto) e −242,0963 (observado). A primeira também apresenta pequena inconsistência de precisão com o módulo 265,324 impresso; os números individuais, e não uma correção arbitrária da linha agregada, sustentam os cálculos.

**Tabela C. Diagnóstico descritivo da Tabela II, sem inferência populacional.**

| Indicador recalculado | Valor |
|---|---:|
| MAE | 25,2077 |
| MSE | 930,480453 |
| RMSE | 30,503778 |
| Viés médio, previsto − observado | −23,2285 |
| R² no conjunto selecionado | −2,558169 |
| Spearman | −0,236364 |
| Kendall tau-b | −0,155556 |
| Interseção dos três primeiros previstos/observados | 0 de 3 |
| Perda ao escolher Pep4 pela previsão, frente ao melhor docking dos dez | 24,249 |

Fontes reproduzíveis: [tabela_2_sagapep.csv](tabelas/tabela_2_sagapep.csv), [sagapep_recalculado.json](evidencias/sagapep_recalculado.json) e [analisar.py](scripts/analisar.py). Spearman e Kendall usam ranks em ordem crescente; a direção é a mesma para previsão e observação. O R² negativo compara a soma dos erros com a variabilidade interna dos dez valores observados e não é o R² de CV.

O melhor score observado, −272,136, é 41,828 unidades menor que −230,308, e oito dos dez scores estão abaixo do melhor da base original. Esses resultados publicados coexistem com ordenação inadequada e viés otimista no subconjunto otimizado. O erro de CV 14,1 e o erro 30,504 após seleção medem populações e mecanismos de amostragem distintos. A discrepância é compatível com seleção de erros favoráveis ao otimizador (*optimizer's curse*), exploração das limitações do surrogate e deslocamento de distribuição; não permite isolar ou comprovar qualquer desses mecanismos. Faltam sequências e descritores individuais dos Pep1–Pep10 para medir sua distância ao treinamento.

O artigo atribui Kcal/Mol aos scores de HPEPDOCK. Nesta análise, a denominação publicada é registrada como tal, mas os números são interpretados como scores do protocolo: não se demonstrou equivalência a energia livre de ligação experimental, nem equivalência a outras funções de docking. Não se reproduz o percentual de melhoria sobre scores negativos mencionado no artigo.

## 3. Resultados locais que admitem comparação interna

Sob a mesma base e partições locais, BR+AAL+CKSNAP k=5 apresenta RMSE 12,541 ± 1,812, MAE 9,901 e R² médio por fold 0,551. O melhor descritor simples é BR+CKSNAP k=5, com RMSE 13,918 ± 1,760. A redução descritiva interna de RMSE é `(13,9176356 − 12,5413542)/13,9176356 = 9,8888%`. Isso é uma comparação de estimativas internas sob protocolo comum, não um ganho confirmado em teste independente nem uma comparação de superioridade com Silva et al. (2024).

BR+AAL local obtém 14,597 ± 2,241, enquanto a publicação informa 14,1 ± 2,6. SVR+AAL local obtém 18,940 ± 2,150, contra SVM+AAL publicado de 15,6 ± 2,0. MLP+AAL local obtém 19,487 ± 2,139, contra 15,9 ± 2,1. Essas divergências são registradas sem atribuir causa específica a versão de biblioteca, base ou semente. Todos os 1.000 ajustes de CV do MLP atingiram o limite de iterações, e o diagnóstico OOF mostra previsões próximas de uma constante. Não se conclui que a arquitetura seja intrinsecamente inadequada; conclui-se que a configuração executada não demonstrou a vantagem esperada.

Na busca, BR+CKSNAP k=5 produz média final prevista −253,933 ± 3,924, mais negativa que −243,469 ± 2,790 de BR+AAL+CKSNAP k=5, embora este último tenha menor erro de CV. Os Top 10 correspondentes têm RMSE externo exploratório 44,392 e 17,882. Há dissociação entre fidelidade média de CV, extremo previsto e concordância externa. Os conjuntos selecionados são diferentes, e o protocolo externo não foi verificado; não se atribui toda a discrepância a erro do modelo.

O menor RMSE externo exploratório no Top 10 é RF+CKSAAGP k=1, 6,296. Esse modelo prevê o mesmo valor para todos os dez selecionados e não permite estimar Spearman nesse subconjunto. Menor erro absoluto local não é evidência suficiente de boa priorização. Por outro lado, MLP+CKSAAGP k=1 seleciona dez tripeptídeos com RMSE externo exploratório 86,608 e viés −85,939: o domínio geométrico de atributos não impediu essa seleção fora da faixa de comprimentos do treinamento.

## 4. Matriz de comparabilidade

| Condição | Publicação | Campanha local | Julgamento |
|---|---|---|---|
| Alvo/receptor/sítio | Spike/RBD declarado; identidade estrutural não reproduzível com os dados fornecidos | Protocolo externo com alvo `unknown` | Equivalência não demonstrada |
| Oráculo/pontuação | HPEPDOCK declarado | HPEPDOCK/ITScore, `UNVERIFIED` | Nome comum insuficiente |
| Variável/direção | Score negativo, menor é melhor | `best_docking_score`, `minimize`; score de rank 1 externo | Direção consistente; protocolo/escala não comprovados |
| Base | 296, média publicada −175,975 | 295, média −176,015803 | Bases não idênticas demonstravelmente |
| Validação | 10-fold | 10×10-fold, sem teste reservado | Estimativas de variabilidade não equivalentes |
| Seleção de modelos | Grid search declarado | Parâmetros fixos e escolha por CV entre 50 configurações | Seleção externa/aninhada não demonstrada |
| Busca | Dez execuções, parâmetros publicados | Dez por modelo, 500 no total, AD adicional | Orçamento global e restrição distintos |
| Seleção externa | Melhor candidato de cada execução | Dez melhores distintos no conjunto de execuções por modelo | Critérios diferentes |
| Orçamento real | Dez candidatos relatados; custos prévios incompletos | 483 referências externas únicas; 530 avaliações no banco vivo | Não há igualdade orçamentária |
| Réplicas | Dez resultados individuais selecionados | Dez sementes por modelo; docking reaproveitado entre modelos | Unidade de análise precisa ser mantida |

Não se identificou comparação direta válida **entre a campanha local e a publicação**. Há comparações internas legítimas de fidelidade de CV e descrições condicionais da busca. A comparação externa entre modelos locais também deve preservar que cada modelo selecionou sequências próprias. Não se calculam percentuais de superioridade de docking ou diferenças como evidência causal entre campanhas.

## 5. Matriz global de resultados

| Dimensão | SAGAPEP publicado | Framework local | Evidência e limite |
|---|---|---|---|
| Fidelidade | BR+AAL, 14,1 ± 2,6 de RMSE | BR+AAL+CKSNAP, 12,541 ± 1,812 | Comparação indireta; acréscimo de representações híbridas |
| Erro após otimização | RMSE 30,504; viés −23,229 nos dez publicados | RMSE exploratório por Top 10 de 6,296 a 86,608 | Conjuntos e protocolo distintos; não ranking universal |
| Qualidade externa | Mínimo −272,136; média dos dez −242,0963 | Mínimo −274,111 (`FYRFYYYRYG`); média dos 483 −198,935536 | N e seleção incompatíveis; ausência de superioridade comprovada |
| Convergência | Figura 4: média do melhor previsto em dez execuções | Trajetórias de dez sementes por modelo, gerações 0–50 | Apenas convergência predita |
| Custo | Sem decomposição temporal reproduzível | CV por fold 10.474,164 s; treinamento global 10.599,30 s; otimização 533,693 s | Não há tempo de docking/speedup mensurado |
| Adaptabilidade | Modelo estático | Modelos e AD estáticos | Nenhuma evidência comparativa de adaptação |
| AL | Sem ciclo online publicado | Sem aquisição/controle aleatório | Eficiência de consulta não investigada |
| Diversidade | Sequências individuais não publicadas na Tabela II | 480 sequências únicas nos 500 lugares Top 10; distância de edição auditável | Identidade/diversidade textual não equivalem a diversidade funcional |
| Robustez | Média/DP de CV; dez candidatos | Dez sementes condicionais por modelo; sem novas bases/alvos | Não comprova robustez entre alvos |
| Limitações | Rastreabilidade estrutural e dados individuais incompletos | Protocolo externo não verificado; ausência de ablações/adaptação | Contribuição atual é baseline auditável e diagnóstico crítico |

O valor local −274,111 permanece um score externo observado. Sua proximidade ou menor valor numérico frente a −272,136 não é suficiente para declarar melhor afinidade, melhor atividade ou superioridade do algoritmo.
