# Contribuição e versionamento

A versão `v0.3.0` identifica a SAGAPEP Static Baseline. A branch `main` é a
referência principal do repositório.

Toda entrega posterior, inclusive correções e documentação, deve receber uma nova
versão. Desenvolva em uma branch própria e integre por pull request após os testes.
Uma entrega pode reunir os commits necessários à mesma mudança antes da publicação.

Antes de integrar uma nova entrega:

1. Incremente a versão em `pyproject.toml` e `src/sagapep/_version.py`, mantendo
   os dois valores iguais. CLI, API e metadados importam `__version__`; não
   acrescente literais independentes nesses consumidores.
2. Acrescente a entrada correspondente em `CHANGELOG.md`, descrevendo alterações,
   validação e eventuais impactos científicos.
3. Execute `python -m unittest discover -s tests -v` e aguarde o CI do pull request.
4. Após a integração à `main`, publique uma nova tag `vX.Y.Z` e release no GitHub.

Mantenha as alterações em `Unreleased` durante a revisão. Faça o incremento de
versão depois da auditoria e da validação; registre que se trata de versão
candidata enquanto o PR não estiver integrado. Na publicação, finalize a entrada
do changelog com versão e data efetivas, sem declarar publicação antecipadamente.

O CI verifica Linux e Windows/Python 3.11. Acrescente regressões para problemas
reais e compare resultados determinísticos quando alterar caminhos de dados,
persistência, inferência ou artefatos científicos. Use configurações reduzidas
explicitamente identificadas; não apresente esses ensaios como reprodução integral.
As evidências devem distinguir testes, smoke tests e resultados científicos.

`README.md` é a entrada de uso; `docs/architecture.md` descreve contratos;
`docs/static_baseline.md` define o método; `docs/external_validation.md` detalha
docking/métricas; `docs/validation.md` indexa evidências e registros históricos.
Preserve registros antigos em `docs/history/` ao reorganizar documentos. Resultados
gerados ficam em `results/`, sem remover dados e fixtures necessários à reprodução.

Não exclua branches históricas automaticamente. Verifique ancestralidade e commits
não integrados e apresente recomendações. Mantenha adaptadores públicos usados por
scripts/configurações; ausência de chamadas internas não prova obsolescência.

Use PATCH para correções/documentação compatíveis, MINOR para funcionalidades
compatíveis e MAJOR para mudanças incompatíveis nos contratos. Mudanças na
metodologia experimental devem ser explícitas e autorizadas, com evidências de
validação e comparação com a baseline.

Não mova tags publicadas, não substitua o conteúdo de uma release anterior e não
reescreva o histórico para incorporar uma mudança posterior à mesma versão.
Dados, modelos e execuções científicas anteriores devem permanecer preservados;
novas execuções recebem pastas próprias.
