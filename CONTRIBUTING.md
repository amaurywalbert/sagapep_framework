# Contribuição e versionamento

A versão `v0.3.0` identifica a SAGAPEP Static Baseline. A branch `main` é a
referência principal do repositório.

Toda entrega posterior, inclusive correções e documentação, deve receber uma nova
versão. Desenvolva em uma branch própria e integre por pull request após os testes.
Uma entrega pode reunir os commits necessários à mesma mudança antes da publicação.

Antes de integrar uma nova entrega:

1. Incremente a versão em `pyproject.toml`, `src/sagapep/cli.py` e
   `src/sagapep/artifacts.py`, mantendo os três valores iguais.
2. Acrescente a entrada correspondente em `CHANGELOG.md`, descrevendo alterações,
   validação e eventuais impactos científicos.
3. Execute `python -m unittest discover -s tests -v` e aguarde o CI do pull request.
4. Após a integração à `main`, publique uma nova tag `vX.Y.Z` e release no GitHub.

Use PATCH para correções/documentação compatíveis, MINOR para funcionalidades
compatíveis e MAJOR para mudanças incompatíveis nos contratos. Mudanças na
metodologia experimental devem ser explícitas e autorizadas, com evidências de
validação e comparação com a baseline.

Não mova tags publicadas, não substitua o conteúdo de uma release anterior e não
reescreva o histórico para incorporar uma mudança posterior à mesma versão.
Dados, modelos e execuções científicas anteriores devem permanecer preservados;
novas execuções recebem pastas próprias.
