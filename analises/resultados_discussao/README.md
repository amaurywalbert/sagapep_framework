# Análise científica dos resultados disponíveis

Este material é documentação acadêmica interna anterior, incorporada à
consolidação do software 0.8.2. Não constitui publicação automática de artigo.
As referências às candidatas e aos testes abaixo conservam o contexto de
26/10/2026. Os três arquivos de log citados são evidências locais opcionais e
deixam a distribuição 0.8.2; suas cópias e os commits anteriores são preservados.
O verificador histórico exige o acervo local original, inclusive os logs; a
validação da release atual está no manifesto e em docs/validation.md.

O [manuscrito principal](resultados_discussao.md) contém a seção **4. Resultados e Discussão**, com sete figuras e seis tabelas numeradas, preparada para revisão acadêmica. Data de corte: 26/10/2026. A entrega é uma análise de resultados já existentes, sem novo treinamento, nova otimização ou docking.

## Documentos

| Documento | Finalidade |
|---|---|
| [inventario_experimentos.md](inventario_experimentos.md) | Identificação das campanhas, implementação, fontes, desenho e auditoria |
| [comparacao_sagapep.md](comparacao_sagapep.md) | Reconstrução das duas tabelas do artigo, reanálise e matriz de comparabilidade |
| [resultados_discussao.md](resultados_discussao.md) | Seção científica principal, em português acadêmico |
| [rastreabilidade.md](rastreabilidade.md) | Mapeamento Q01–Q39 de afirmações a arquivos, campos e cálculos |
| [lacunas_experimentais.md](lacunas_experimentais.md) | Prioridades de evidência para publicação e hipóteses da tese |
| [revisao_critica.md](revisao_critica.md) | Revisão final com foco em conclusões, unidades e ameaças à validade |

As fontes de referência são [Silva et al. (2024)](../../docs/references/sagapep_cec2024.pdf) e a [proposta de tese](../../docs/references/Proposta_Tese.pdf). A proposta registra expectativas e não valida componentes. O material operacional original permanece nos seus diretórios e mantém suas versões históricas.

## Reprodução dos cálculos e gráficos

Na raiz do repositório, usar o ambiente com NumPy, pandas, SciPy, scikit-learn, matplotlib e tabulate já utilizados pelo projeto:

```powershell
.\.venv\Scripts\python.exe analises/resultados_discussao/scripts/analisar.py
.\.venv\Scripts\python.exe analises/resultados_discussao/scripts/verificar_entrega.py
```

Em outros sistemas, substituir o caminho do interpretador. O script resolve a raiz a partir da sua localização. Não usa rede nem desserializa os modelos joblib. A execução lê a campanha principal e gera tabelas CSV/Markdown, figuras PNG/SVG e evidências JSON somente nesta pasta. O manifesto inicial é preservado nas reexecuções; se a fonte científica mudar, a auditoria falha em vez de atualizar silenciosamente a referência.

Arquivos operacionais necessários, em geral ignorados pelo Git:

- `data/base_uesb.csv` e os dados preparados em `results/modular/datasets/`;
- `results/modular/training_20261021T041337_e668d150b849/`;
- `results/modular/optimization_20261021T111142_c2f50525ac13/`;
- `results/external_validations/external_validation_20261023T230510_ca9bbb5d25e2/`, incluindo `database_snapshot/`;
- `storage/docking_registry.sqlite` para a contagem operacional complementar;
- demais arquivos do manifesto para repetir a verificação integral de preservação.

O manifesto completo é [fontes_sha256.csv](evidencias/fontes_sha256.csv). O pacote desta análise entrega resultados derivados, mas não duplica o acervo operacional de vários gigabytes. A reprodução em um clone sem esses artefatos exige obtê-los de seu responsável; os PDFs de referência, isoladamente, não os substituem. O script verifica todas as fontes do manifesto: resultados opcionais de auditorias antigas são necessários para reproduzir essa verificação integral, embora não sejam usados como réplicas científicas.

As Tabelas I e II publicadas estão transcritas no próprio script, com indicação de página e conferência visual. Para repetir a conferência, abrir as pp. 6–7 de `docs/references/sagapep_cec2024.pdf` ou renderizá-las com Poppler:

```powershell
pdftoppm -f 6 -l 7 -scale-to 1600 -png docs/references/sagapep_cec2024.pdf analises/resultados_discussao/evidencias/sagapep_pagina
```

PDFs foram lidos com pypdf no runtime de documentos; o script científico não depende de pypdf. As imagens dessas duas páginas são evidências de conferência, não novas figuras de resultados. Não se digitalizaram as curvas publicadas.

## Convenções

Os CSVs utilizam ponto decimal; o manuscrito, vírgula decimal. Erro = previsto − observado; valores menores de score são preferidos. As previsões, o fitness do AG e o docking posterior mantêm significados distintos. Os desvios-padrão de CV não são ICs de observações independentes. Os ICs do AG são condicionais ao mesmo treinamento. As métricas externas são **exploratórias** enquanto o protocolo permanecer não verificado. Não há cálculos de superioridade percentual sobre scores negativos.

Foram omitidas curvas por consultas reais e de atualização de surrogates porque os dados não sustentam sua construção. Não se produziram boxplots de folds rotulados como execuções independentes. Os boxplots entregues usam as dez execuções efetivas do AG por modelo.

## Versionamento e preservação

Esta etapa corresponde à candidata 0.7.1, conforme `CONTRIBUTING.md`; não declara tag ou release publicada. Somente os literais de versão mudam em `src/sagapep/cli.py` e `src/sagapep/artifacts.py`. O script confere a identidade da AST desses módulos após normalizar exclusivamente 0.7.0/0.7.1. Dados, modelos, implementações científicas, protocolo experimental e tags anteriores são preservados. O teste obrigatório do repositório é `python -m unittest discover -s tests -v`; seus resultados ficam em `evidencias/testes_unittest.log`.
