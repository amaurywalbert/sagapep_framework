# Seleção de modelos de base_lhs — versão 0.8.2

Diagnóstico desenvolvido no PR #11 e incorporado à
[consolidação 0.8.2](baseline_v082.md). O relato de 05/11/2026 e os artefatos
citados preservam o estado histórico da auditoria anterior à integração.

## Causa raiz confirmada em 05/11/2026

O catálogo existia e estava íntegro. O filtro exato de scikit-learn estava
recusando os bundles no ambiente ativo. A sessão que falhou utilizava a `.venv`,
conforme confirmação do responsável durante o diagnóstico.

| Ambiente examinado | Python executável | scikit-learn | Modelos aptos para base_lhs atual |
| --- | --- | --- | ---: |
| `.venv` | `C:\Projetos_Info\sagapep_framework\.venv\Scripts\python.exe` | 1.9.1 | 0 |
| Python global usado no treinamento | `C:\Users\amaur\AppData\Local\Programs\Python\Python311\python.exe` | 1.8.0 | 50 |

Todos os 105 bundles do catálogo operacional registram scikit-learn **1.8.0**.
Os 105 hashes conferem e os 105 modelos carregam e produzem predições finitas
no ambiente global compatível, independentemente de pertencerem à base selecionada.
Isso não os torna intercambiáveis entre datasets ou contratos.

| Dataset/coorte | Quantidade | Situação para a preparação atual de base_lhs |
| --- | ---: | --- |
| base_uesb, 21/10/2026 | 50 | Outra base; preservados e selecionáveis em seu próprio contrato. |
| base_lhs AAC, 30/10/2026 | 5 | Contrato legado sem zero_vector; fingerprint distinto, não misturado com a preparação nova. |
| base_lhs, 05/11/2026 | 50 | Fingerprint, extrator, zero_vector, atributos e integridade compatíveis; exigem runtime 1.8.0. |

O treinamento recente é `training_20261105T201211_5c8b60f0024a`, cujos arquivos
estão em `results/modular/training_20261105T201211_48fe2b1dbc6e/`. Foram examinados
training_configuration.json, metadados e hashes dos modelos, dataset.json dos
preparados e os resultados de preparação temporária usados no menu.

Valores reais iguais entre treinamento recente e preparação temporária:

```text
dataset_fingerprint: 28b9e2820affd129911195291be03eaa0683079f927fa90787bcc5033e5ca58b
extractor_signature: 6476c6fbdb9e9575aae37b033047aef5d33850dede29e6ece7f1ebc37f17e8c2
singleton_pair_policy: zero_vector
policy version: singleton-pairs-v1
policy source_sha256: d74f00ce12a4175f335d0f243e73b8908b3f0c6ef30c75fcd407fdee31763715
source CSV SHA-256: 8186c4965382a941afcedae680f540c229b351bf6832100daf4c530b2a0f34c1
dataset READY provenance: 28d70814535a15a7879198aed00c587b09cb8600131e1a8cb8532adbaba72067
dataset_id: base_lhs
sequence_column: peptide_fasta_sequence
target_column: best_docking_score
objective: minimize
allow_singletons: true
```

Não houve divergência de caminho, políticas de limpeza, CSV, protocolo READY,
referências ou assinaturas nessa reprodução. Não se altera o fingerprint para
resolver uma incompatibilidade de biblioteca. O legado AAC possui fingerprint
`030bfbd250e3d31cef5d0f367d1bf93b40a876a013be6859442eaec326fa2199` e o treinamento
histórico UESB usa `c08a3dbb7c91d04dff3cbc598b7141533b0d9bce0294a88a733b6608908eb97d`.

## Correção implementada

- `registry.py`: ModelCatalog.diagnose compartilha os critérios usados por
  select. O relatório apresenta cada exclusão com valor registrado e esperado,
  ambiente ativo, agrupamento por treinamento e verificação opcional de arquivos
  e inferência. Contagens por critério podem se sobrepor. Erros de catálogo não
  são descritos como ausência de treinamento. load recusa versão, extrator ou
  política incompatível antes de desserializar, mantendo hashes e validação do
  bundle/metadados. Bundles ilegíveis/ausentes têm diagnóstico específico.
- `interactive_workflows.py`: menu 4 apresenta catálogo contextualizado e IDs
  aptos, em vez da listagem indiscriminada de todas as bases. Mostra os
  treinamentos, data, quantidade, algoritmos, representações e avaliação. Se
  houver vários compatíveis, a opção 3 solicita uma escolha explícita.
- `cli.py`: models --diagnose e --verify-models; ga --training-id para aplicar
  a mesma restrição de treinamento da interface. Diagnóstico usa preparo
  temporário e só exporta arquivos se --output for informado.
- `optimization.py`: encaminha o contrato do dataset e o training_id opcional
  ao seletor único. Não altera inferência, domínio, fitness ou operadores.
- Testes e documentação acompanham a mudança; pyproject.toml, CLI e artifacts.py
  recebem conjuntamente a candidata PATCH 0.8.2.

Permanecem intactos data.py, descriptors.py, descriptor_policy.py, treinamento,
geração Random/LHS, docking e SQLite. Nenhum metadata.json/model.joblib operacional
é reescrito. Não se reduz o filtro de versões nem se instala outra versão de
scikit-learn para forçar um carregamento. Não houve retreinamento operacional.

## Usar agora pelo menu, mesmo se a .venv estiver ativada

Na raiz do projeto, chame explicitamente o interpretador já confirmado:

```powershell
& 'C:\Users\amaur\AppData\Local\Programs\Python\Python311\python.exe' -m sagapep interactive
```

1. Escolha **4 — Executar AG com modelos treinados**.
2. Selecione o número de base_lhs ou informe `data\datasets\base_lhs.csv`.
3. Mantenha colunas, identificador e objetivo minimize; confirme a informação
   sobre monômeros/zero_vector.
4. Informe `results\modular\models` como catálogo.
5. Confira Python ativo/scikit-learn **1.8.0**, 105 cadastrados, 55 associados e
   **50 compatíveis** no estado auditado. As contagens são calculadas, não fixas.
6. Use **1** para 2+2; **2** para um ou mais IDs exibidos como compatíveis; ou
   **3** para todos do treinamento. Havendo vários treinamentos compatíveis,
   escolha o desejado na lista. IDs explícitos não exigem quatro modelos.
7. Para um ensaio curto, personalize runs=1, gerações=2 e população pequena nos
   parâmetros avançados; revise o resumo antes de confirmar. Os defaults
   científicos históricos continuam dez execuções e 50 gerações.

Se continuar com a `.venv` 1.9.1, a recusa dos modelos 1.8.0 é correta. O menu
agora explica o motivo e o caminho do Python ativo. O procedimento é usar o
ambiente do treinamento, não editar os bundles ou treinar tudo novamente.
Em outra máquina, restaure um ambiente compatível com as versões registradas;
este diagnóstico não comprova equivalência entre versões diferentes.

## CLI e relatório auditável

```powershell
$pythonTreino = 'C:\Users\amaur\AppData\Local\Programs\Python\Python311\python.exe'
& $pythonTreino -m sagapep models --diagnose --verify-models --data data/datasets/base_lhs.csv --catalog results/modular/models --output results/model_diagnostics

# Um modelo real, ensaio reduzido:
& $pythonTreino -m sagapep ga --data data/datasets/base_lhs.csv --catalog results/modular/models --model-ids model_20261105T201212_badc96a11378 --runs 1 --generations 2 --population-size 12 --seed 42 --output results/ga_lhs_smoke

# Escolher o treinamento explicitamente (pode executar vários modelos):
& $pythonTreino -m sagapep ga --data data/datasets/base_lhs.csv --catalog results/modular/models --all-trained --training-id training_20261105T201211_5c8b60f0024a --runs 1 --generations 2 --output results/ga_lhs_selected_training
```

O último comando é uma opção de uso; a auditoria não executa 50 AGs. Sem
--training-id, a CLI mantém a seleção do treinamento compatível mais recente;
com seleção automática, preserva RMSE, desvios/desempates e categorias 2+2.
--training-id também pode restringir a seleção automática a um treinamento.

Os cinco AAC antigos continuam utilizáveis com seu preparado legado e o runtime
correto, usando --prepared explicitamente. Não são tornados equivalentes ao
dataset com contrato zero_vector. Modelos UESB continuam vinculados à própria base.

## Evidências, limites e dependências

Diagnósticos anteriores à correção, reprodução nos dois interpretadores, hashes,
relatórios atuais e smoke estão em `results/model_selection_audit_20261105/`:
before-diagnosis.json (venv), before-global-diagnosis.json, menu-before-*.log,
after-global-diagnosis.json, smoke-summary.json e cli-real-selection.json.
Os relatórios incluem caminhos, grupos de treinamento e motivos por modelo.
Não foi localizado um log original da sessão além das evidências fornecidas;
a falha foi reproduzida, e o responsável confirmou a .venv ativa.

O AG real BR/AAC `model_20261105T201212_badc96a11378` concluiu uma execução com
duas gerações, população 12 e seed 42: 32 avaliações finitas e 32 elegíveis no AD,
com relatórios completos. Não se alterou o domínio para obter esse resultado.
Há um aviso não fatal do joblib sobre detecção de núcleos físicos no Windows,
com fallback da própria biblioteca; a execução retornou sucesso.

As decisões de seleção (4/1/50) e as predições dos 50 modelos recentes foram
comparadas ao código anterior com igualdade exata; os 50 UESB também preservaram
a seleção. A referência extraída usa os bytes locais inalterados dos arquivos
assinados para conservar CRLF/SHA-256, sem relaxar suas verificações.
Não foi feito treinamento novo para essa comparação. A validação via CLI
intercepta optimize para conferir os 50 IDs sem executar 50 AGs; o AG real de um
modelo é registrado separadamente.

Testes sintéticos e suíte integral estão em [validation.md](validation.md).
Fixtures são explicitamente sintéticas; seus pequenos treinos não fazem parte
do catálogo operacional. Resultados reduzidos não são um experimento científico
completo nem avaliação de superioridade de modelos.

Branch de desenvolvimento: codex/model-selection-diagnostics, originalmente
baseada no PR #10, dependente do PR #9. A auditoria não publicou esses PRs.
A integração posterior foi autorizada separadamente para a consolidação 0.8.2;
identidade, ancestralidade e checks constam no manifesto dessa release.
