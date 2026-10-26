# Revisão crítica final do manuscrito

## Parecer metodológico

A seção oferece uma análise de baseline estática e de fidelidade sob seleção, com evidências quantitativas verificáveis. A hipótese central de integração adaptativa entre meta-aprendizado e AL permanece não testada. O manuscrito foi revisado para que essa distinção apareça no início, na interpretação dos resultados e na síntese final.

## Problemas identificados e tratamento

| Problema de interpretação | Tratamento na entrega |
|---|---|
| Média da Tabela II publicada sem sinais | Valores individuais preservados, médias recalculadas e erro editorial explicitado |
| Confundir 10-fold publicado com 10×10 local | Protocolos diferenciados; comparação classificada como indireta |
| Base local com 295 e artigo com 296 | Divergência documentada; nenhuma imputação de sequência/rótulo ausente |
| Chamar score HPEPDOCK de energia experimental | Scores descritos sem unidade física validada; unidade do artigo identificada como denominação publicada |
| Interpretar −274,111 como superior a SAGAPEP | Melhor score local reportado com protocolo não verificado e sem conclusão de superioridade |
| Considerar todos os candidatos externos novos | Sequência compartilhada identificada e discrepância de scores quantificada |
| Tratar 570 pares ou 48.277 poses como réplicas | Unidade de análise explicitada: 483 referências selecionadas; poses/associações dependentes |
| Comparar modelos pelos menores erros em conjuntos próprios | Seleção condicionante discutida; ausência de conjunto externo comum reconhecida |
| Confundir menor RMSE com melhor ordenação | Nove conjuntos de previsões constantes e suas correlações indefinidas identificados |
| Interpretar previsão negativa extrema como solução validada | Curvas/boxplots identificados como fitness previsto; docking separado |
| Atribuir proteção causal ao AD | Candidatos fora da faixa de comprimento e erros altos documentados; ablação requerida |
| Tratar 100 folds como 100 replicações independentes | Sem testes/ICs ingênuos; DP de folds explicitado como descritivo |
| Interpretar estabilidade de MLP como robustez | Constância aproximada, avisos de convergência e referência da média discutidos conjuntamente |
| Tratar módulos previstos como concluídos | Meta-aprendizado, AL e sinergia reportados como não testados |
| Inventar curvas de custo/atualização | Figuras omitidas por falta de dados; não foram estimadas consultas/tempos ausentes |
| Usar a versão atual como versão de execução passada | Metadados históricos 0.5.0/0.7.0 preservados |

## Verificação de consistência

O script recalcula as métricas de CV e externas e confronta as externas com as colunas exploratórias salvas. Verifica cardinalidades, alinhamento das linhas, partições, seeds, referências de rank 1 e hashes do snapshot. A reanálise da Tabela II usa transcrição conferida nas páginas renderizadas. Figuras foram inspecionadas visualmente; contraste dos valores no heatmap e posicionamento dos rótulos dos candidatos publicados foram corrigidos. A figura de resíduos usa médias por sequência explicitamente distintas das métricas agrupadas.

Os testes de software são registrados separadamente dos resultados científicos. O verificador da entrega confere links locais, versão sincronizada, referências a figuras, valores críticos do texto e preservação. Seus resultados finais estão em `evidencias/verificacao_entrega.json`; não são dados de eficácia do método.

A primeira execução da suíte dentro da sandbox encontrou restrições de sistema de arquivos (`PermissionError`, WinError 5) na substituição de CSVs temporários: 207 testes executados, 19 erros e um ignorado. O registro foi preservado em `evidencias/testes_unittest_sandbox.log`. A suíte foi repetida fora da sandbox com autorização do mecanismo de permissões, sem alteração dos testes ou do código científico; o resultado dessa repetição é o registro final `evidencias/testes_unittest.log`.

A repetição concluiu os 212 testes: 211 aprovados, um ignorado por privilégio de links no Windows e zero falhas. O incremento posterior dos três literais para 0.7.1 recebe verificação específica de sincronização e da CLI, além da conferência de AST para preservar o comportamento.

## Limitações que permanecem materiais

Há uma base, um treinamento por configuração e dez sementes condicionais do AG. Não há protocolo externo comparável demonstrado, avaliação comum fora da seleção, tarefas múltiplas ou desenho de ablações. A distribuição de scores dos candidatos não estima uma população aleatória de peptídeos. A distância de edição e a unicidade não comprovam diversidade estrutural/funcional. Tempos de docking e orçamento cronológico completo não estão disponíveis. A bibliografia examinada diretamente limita-se ao artigo e à proposta fornecidos; referências citadas por esses documentos não foram apresentadas como fontes examinadas.

## Julgamento editorial

A narrativa é adequada como seção crítica de resultados preliminares e material suplementar de uma baseline auditável. Os achados mais fortes são a vantagem descritiva de uma representação híbrida na CV local, a dissociação entre qualidade preditiva e extremo otimizado, os problemas de ordenação após seleção e a identificação de ameaças de protocolo e distribuição. A maturidade atual não sustenta alegações de contribuição adaptativa integrada ou superioridade em orçamento equivalente. A prioridade para uma publicação empírica mais conclusiva é resolver a identidade do oráculo, controlar a seleção e executar comparações/ablações previamente definidas.
