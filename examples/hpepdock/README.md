# Pacote de referência HPEPDOCK

`BR_AAL.tar.gz` foi fornecido pelo usuário como referência de formato para a
integração nativa da versão 0.4.0. O pacote original é preservado, sem conversão ou
extração no repositório. Nome do job: `6ad6b2794b3d6`.

SHA-256: `a1fd4c37cd5707b5fbbef442817cff8453e0c660c90374064af5ca991982c43e`.
Tamanho: 1.519.953 bytes; 105 membros; 10 sequências distintas e 1.000 poses.
`hpepdock_all.out` e `hpepdock_6ad6b2794b3d6.out` contêm os mesmos registros.
Os 103 membros restantes são registrados na proveniência e não geram scores extras.

Scores observados de rank 1 usados nos testes:

| Sequência | ITScore |
| --- | ---: |
| PYRYFRYFPF | -242.056 |
| PYRYFRYFGF | -251.078 |

O nome `BR_AAL` não fornece identidade verificável do surrogate, experimento ou
dataset e não é usado para selecionar modelos. As sequências explícitas são
comparadas com `ga_evaluations.csv` da execução informada pelo usuário.

```powershell
python -m sagapep validate-external --experiment CAMINHO_DO_EXPERIMENTO --files "examples/hpepdock/BR_AAL.tar.gz" --expected-poses 100
```

Essa chamada importa e audita. Para habilitar as métricas comparativas, acrescente
`--protocol protocolo_verificado.json`, com `method=HPEPDOCK`,
`scoring_function=ITScore` e comprovação da compatibilidade com o alvo de treino,
conforme [o contrato](../../docs/external_validation.md). O pacote, por si só,
não comprova protocolo, receptor ou equivalência a `best_docking_score`.

Os testes convertem o `.out` de referência independentemente para CSV e verificam
igualdade exata de scores, estatísticas e métricas. Na integração de software, as
previsões/modelos do experimento são fixtures sintéticas: seus erros não constituem
uma avaliação científica de modelos reais. Nenhum docking novo é executado.
