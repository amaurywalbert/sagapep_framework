# SAGAPEP v0.8.2 — Dataset Builder and Scientific Baseline Consolidation

Esta baseline consolida o software anterior a ESM-2, tuning automatizado,
aprendizagem ativa e meta-aprendizado. A publicação do software não constitui
publicação de artigo ou validação científica integral dos três experimentos.

## Identidade da entrega

- Versão do pacote, CLI e metadados: **0.8.2**.
- Branch principal: `main`; referência imutável: tag anotada `v0.8.2`.
- [Release e manifesto de publicação](https://github.com/amaurywalbert/sagapep_framework/releases/tag/v0.8.2).
- Nome: **SAGAPEP v0.8.2 — Dataset Builder and Scientific Baseline Consolidation**.
- PRs de implementação: [#9](https://github.com/amaurywalbert/sagapep_framework/pull/9),
  [#10](https://github.com/amaurywalbert/sagapep_framework/pull/10) e
  [#11](https://github.com/amaurywalbert/sagapep_framework/pull/11).
- A consolidação usa merge commits, preservando os commits e autores dos PRs
  empilhados. Nenhuma tag ou release anterior é movida ou substituída.
- O SHA completo, o instante efetivo da publicação, os checks e a integridade
  dos assets constam no manifesto da release, externo à árvore Git para evitar
  identidade circular. Confira `git rev-parse 'v0.8.2^{}'`.

A versão 0.8.2 já identificava a candidata final. A consolidação acrescentou
documentação e validação à mesma entrega antes da publicação; não introduz
funcionalidade científica posterior que exija outra numeração. Segue a política
de [contribuição](../CONTRIBUTING.md).

## Componentes consolidados

| Componente | Comportamento e evidência |
| --- | --- |
| Dataset Builder | Random uniforme sem reposição; LHS de força 1 discretizado por floor(20u); seed explícita; cotas por comprimento e preset article-296. [Manual](dataset_builder.md). |
| Ciclo de dados | PENDING sem scores, importação incremental, PARTIAL e finalização explícita READY com referências rank 1, hashes e snapshot; menu 8 e CLI dataset-*. |
| SQLite | Migração v1→v2 com backup obrigatório em banco populado; aceita monômeros sem reescrever a migração histórica; réplicas exigem referência explícita. [Contrato](docking_repository.md). |
| Monômeros | AAC normal; AAL/CKSNAP/CKSAAGP zerados, inclusive em híbridos, sob contrato zero_vector assinado. Esclarecimento direto do autor transmitido pelo responsável, sem atribuição indevida ao artigo. [Política](singleton_policy.md). |
| Compatibilidade | Descritores históricos para comprimento ≥2, identidades legadas e validações de hashes/assinaturas preservados. Modelos não são migrados ou regravados automaticamente. |
| Seleção | Diagnóstico por critério/ambiente, catálogo contextualizado, seleção 2+2 ou IDs e todos de um treinamento; escolha explícita de coorte no menu/CLI. [Instruções](model_selection.md). |
| Otimização e domínio | Modelos e AD permanecem congelados; fitness, limites e operadores genéticos históricos preservados. Mudança de contrato de monômeros é explícita e versionada. |
| Validação externa | Importação e associação de previsões registradas; métricas formais condicionadas à comparabilidade; exploração numérica em campos separados. [Contrato](external_validation.md). |

## Instalação e verificação

Python 3.11 é validado no CI Linux/Windows. O pacote declara Python >=3.11;
isso não significa que toda versão futura tenha sido testada. Dependências
declaradas em [pyproject.toml](../pyproject.toml); ambientes efetivos ficam nos
metadados dos experimentos e no manifesto da release.

```powershell
python -m pip install -e .
python -m pip check
python -m sagapep --version
python -m sagapep --help
python -m sagapep interactive
```

O menu oferece 8 para datasets, 2 para preparo, 3 para treino, 4 para AG e 6/7 para validação e
SQLite. Confirmação, retorno, cancelamento e correção de parâmetros permanecem
disponíveis. Exemplos de dados e configurações estão no README e nos manuais.

Bundles joblib exigem ambiente confiável e a mesma versão de scikit-learn do
treinamento. Os modelos operacionais auditados registram **1.8.0**; o diagnóstico
recusa corretamente seu carregamento em **1.9.1**. Usar o ambiente original
dispensa retreinamento. Não se relaxam versões, fingerprints ou assinaturas.
No Windows, diferenças de bytes/terminação de linha dos arquivos assinados
também devem ser preservadas ao restaurar um ambiente histórico.

## Validação e preservação

A suíte inclui 259 testes de unidade/integração: amostragem, manifestos, SQLite,
monômeros, preparação, treinamento reduzido com fixtures, persistência, seleção,
AG reduzido e relatórios. Treinos sintéticos reduzidos pertencem aos testes;
nenhum treinamento operacional completo ou novo docking é parte da release.
Resultados locais, checks finais e eventuais skips são registrados no manifesto.

As evidências históricas do PR #11 incluem um AG reduzido com modelo real de
base_lhs, três modalidades de seleção (4/1/50), igualdade das previsões dos 50
modelos recentes e preservação dos 50 UESB. Essas provas são de funcionamento e
regressão; não demonstram superioridade científica ou equivalência ao artigo.
O [registro de validação](validation.md) conserva o contexto de cada candidata.

Dados, modelos, banco SQLite, preparados, docking e resultados anteriores são
inventariados por SHA-256 e preservados. A distribuição mantém os dados/fixtures
intencionalmente versionados; não adiciona o acervo operacional, backups,
credenciais, logs locais ou o diretório completo results. Assets da release
contêm somente manifesto e notas de validação sem dados científicos brutos.

## Documentação acadêmica e limitações

A documentação anterior em `analises/resultados_discussao/` permanece como
registro de análise interna, com suas limitações. A revisão local mais recente
de três campanhas não está concluída nem integra os assets desta release.
Nenhum manuscrito é publicado automaticamente.

- ESM-2 e tuning no protocolo de Duarte et al. não estão implementados.
- Aprendizagem ativa e meta-aprendizado permanecem trabalho futuro.
- Protocolos UNVERIFIED não são certificados pela publicação do software;
  comparação formal exige evidência do receptor, preparação, sítio e referência.
- Métricas de CV, teste reservado e docking são distintas. CV repetida não
  substitui teste independente, e folds não são observações independentes.
- Scores de docking não comprovam afinidade física ou eficácia terapêutica.
- Reprodutibilidade computacional depende de dados, configurações, versões,
  seeds e contratos preservados; não se presume identidade numérica ao artigo.

As tags v0.3.0–v0.7.0, inclusive a
[baseline histórica completa](thesis_baseline.md), continuam recuperáveis.
