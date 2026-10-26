# Lacunas experimentais e prioridades

As prioridades abaixo decorrem das evidências auditadas; não representam experimentos executados. Nenhum treinamento, experimento evolutivo ou docking adicional foi realizado nesta etapa. Qualquer alteração de protocolo científico deve receber autorização explícita e uma nova configuração identificável.

## Prioridade 1 — condições necessárias para interpretar os resultados

**Reconstruir a identidade dos protocolos e a proveniência dos rótulos.** Recuperar receptor/PDB e hash da estrutura, cadeias, sítio ou escopo cego, preparação, versão do HPEPDOCK, função de pontuação, parâmetros, modelagem dos peptídeos, critérios de rank e seleção de referências. O protocolo externo atual registra alvo `unknown` e status `UNVERIFIED`. A diferença de +7,936 para `RFGYGYGPY` exige investigação documental; não autoriza correção de escala. A aceitação futura da comparabilidade deve decorrer de evidência verificável e não de renomear o status do banco.

**Resolver a divergência 295 versus 296 sequências.** Identificar a versão exata da base do artigo e documentar diferenças por sequência/rótulo. O log atual mostra zero exclusões; não é válido atribuir a divergência à limpeza sem nova evidência. Preservar ambas as versões e seus hashes, sem modificar os dados existentes.

**Fixar a unidade de análise e o orçamento real.** Distinguir sequência única, consulta/avaliação, réplica, job, pose, par modelo–sequência e reimportação. As 570 associações externas e as 48.277 poses não são réplicas independentes. O manuscrito usa 483 referências selecionadas; o banco possui 530 avaliações. Recuperar datas/ordem dos envios e custos efetivos antes de calcular curvas de eficiência.

**Avaliar modelos em um conjunto externo comum.** Os Top 10 atuais foram escolhidos por modelos distintos e cobrem distribuições diferentes. Um conjunto comum, definido sem escolher o vencedor pelos resultados externos, é necessário para comparar RMSE, viés, ranking e qualidade de seleção. A inferência sobre dados externos exige usar modelos preservados no ambiente compatível e não treinar ou calibrar sobre esse teste.

## Prioridade 2 — validade da baseline estática

**Separar seleção e avaliação.** Adotar avaliação aninhada ou teste reservado para comparar algoritmos/representações e quantificar o otimismo do vencedor da CV. Os parâmetros atualmente executados são fixos; eventuais buscas devem ocorrer apenas no treinamento interno. Preservar comparações com a regra de seleção original.

**Controlar similaridade de sequências.** A base não possui duplicatas exatas, mas contém 14 pares com uma edição de diferença. Uma validação por grupos de similaridade ou famílias de origem permitiria distinguir generalização próxima de transferência para sequências mais distantes. Limiares e agrupamento devem ser definidos antes da avaliação; distância textual não deve ser chamada de homologia estrutural.

**Investigar a configuração do MLP.** Todos os 1.000 folds atingiram o limite de iterações e as previsões apresentam pouca variação. Auditar ambiente, transformação, curva de perda e distribuição dos alvos antes de propor novas configurações. Aumentar épocas ou alterar arquitetura, normalização e otimizador constitui mudança experimental e exige autorização. A presente análise não faz essa alteração.

**Isolar o efeito do domínio de aplicabilidade.** Comparar busca com e sem AD, sob as mesmas sementes e orçamento, com avaliação real dos candidatos. O filtro atual aceita peptídeos mais curtos que o treinamento e candidatos com grande discrepância externa. Isso invalida uma garantia geral de fidelidade, mas não quantifica o ganho ou prejuízo do filtro.

**Separar erro médio e ordenação dos extremos.** Incluir MAE, RMSE, viés, métricas de ranking e qualidade do candidato escolhido, em conjuntos de seleção definidos previamente. Nove Top 10 têm previsões constantes; correlações devem permanecer indefinidas. Precision@K requer um limiar de relevância explícito. Sobreposição Top-K com K igual ao tamanho do conjunto é trivial e não demonstra boa seleção.

**Definir novidade e diversidade.** Medir distância ao treinamento e diversidade populacional por sequência, complementando com evidências estruturais quando disponíveis. A forte perda de unicidade não basta para provar convergência prematura; são necessários controles de diversidade e qualidade confirmada. Avaliações de sintetizabilidade, estabilidade, toxicidade e atividade não podem ser inferidas dos scores atuais.

## Prioridade 3 — hipóteses centrais de adaptação e aprendizagem ativa

**Adicionar um controle de retreinamento convencional.** Comparar surrogate congelado com atualização periódica sobre avaliações reais, mantendo os demais componentes fixos. Registrar erro em conjuntos de monitoramento independentes antes/depois de cada atualização, custo, dados incorporados e versões. Esse controle é necessário para separar benefícios de obter novos rótulos de benefícios de meta-aprendizado.

**Avaliar AL contra seleção aleatória.** Comparar aquisição por qualidade prevista, incerteza, diversidade e combinações sob o mesmo orçamento acumulado de consultas reais. Definir orçamento inicial, consultas por rodada, deduplicação e réplicas. O eixo principal deve ser consultas, não gerações ou rodadas; qualidade deve usar o melhor score confirmado. Avaliar calibração antes de tratar variância do modelo como incerteza confiável.

**Definir tarefas para meta-aprendizado.** Usar múltiplas tarefas adequadamente separadas, com suporte/query e tarefas de meta-treino/meta-teste disjuntas, orçamento few-shot e controles de inicialização/retreinamento. Uma base de um alvo, sem protocolo entre tarefas, não demonstra generalização a novos receptores. Seleção por CV no catálogo não substitui esse desenho.

**Testar a integração com ablações.** O conjunto mínimo deve distinguir baseline estática, atualização convencional, seleção dinâmica, AL isolada, meta-aprendizado isolado e integração. Um desenho fatorial apropriado deve separar efeitos individuais e interação. Declarar sinergia exige evidência da interação além dos ganhos dos componentes; não basta o método integrado apresentar o menor valor em uma tabela.

## Prioridade 4 — estatística, custo e publicação

**Planejar replicação coerente.** Dez sementes condicionais ao mesmo modelo não são dez bases independentes. Comparações pareadas só devem ser usadas quando o pareamento de instâncias, partições e sementes tiver sido planejado; o índice run atual não garante isso entre modelos. Escolher testes e tamanhos de efeito com base nessa estrutura, ajustar múltiplas comparações quando aplicável e não tratar folds, poses ou gerações como réplicas.

**Instrumentar o custo.** Registrar separadamente extração, ajuste, atualização, aquisição, inferência, busca, docking, fila e tempo global; reportar hardware, paralelismo e ambiente. Os tempos atuais de CV e AG não permitem estimar speedup total, custo de atualização ou compensação entre adaptação e economia de oráculo.

**Distribuir um pacote científico reproduzível.** Resultados operacionais estão em diretórios ignorados pelo Git. Disponibilizar fontes autorizadas, dados, rótulos, metadados, resultados por execução e hashes em um repositório/arquivo estável, preservando as versões históricas. A inclusão dos PDFs de referência no commit não disponibiliza automaticamente a campanha operacional.

## Avaliação de maturidade

A maturidade de engenharia é apoiada por persistência, contratos de domínio, testes e rastreabilidade. A maturidade experimental sustenta uma baseline estática exploratória com resultados negativos relevantes e um estudo de fidelidade sob seleção. Ainda não sustenta uma publicação que alegue superioridade sobre SAGAPEP, eficiência de AL, adaptação few-shot ou sinergia entre módulos. Uma contribuição metodológica centrada na auditoria e na separação entre erro de CV, extremos previstos e concordância posterior é plausível, mas requer sobretudo documentação do oráculo, avaliação comum e controle da seleção para uma submissão empírica mais forte.
