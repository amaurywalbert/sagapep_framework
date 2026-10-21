# Validação do suporte nativo — v0.4.0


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
