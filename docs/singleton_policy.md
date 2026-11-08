# Monômeros — política zero_vector (consolidação 0.8.2)

Política desenvolvida na candidata 0.8.1 e incorporada à
[baseline 0.8.2](baseline_v082.md). As evidências conservam seus identificadores
históricos; nenhum modelo ou contrato é regravado pela consolidação.

## Regra científica e origem

O responsável pelo projeto informou uma comunicação direta com Vinícius P.
Duarte, autor de *Improving Surrogate-Assisted Genetic Algorithm Peptide Discovery
with ESM-2 Embeddings*. Questionado sobre monômeros nos descritores de pares,
o autor confirmou que os vetores são zerados. Esta informação é uma comunicação
direta posterior, fornecida pelo responsável, e não um detalhe explicitamente
descrito no artigo. O registro desta implementação é de 05/11/2026; não se presume
a data da comunicação nem acesso independente à implementação dos autores.

O preset article-296 inclui 20 monômeros. A correção permite preservá-los nas
representações clássicas, sem modificar a geração, docking ou resultados finais.

| Representação de um monômero canônico | Dimensão | Resultado |
| --- | ---: | --- |
| AAC | 20 | Um componente igual a 1 na ordem do alfabeto; demais zeros. |
| AAL | 400 | Todos os componentes exatamente zero. |
| CKSNAP:k, k=1–5 | 400 | Todos os componentes exatamente zero. |
| CKSAAGP:k, k=1–5 | 25 | Todos os componentes exatamente zero. |
| AAC+AAL | 420 | AAC normal seguido dos 400 zeros. |
| AAC+CKSAAGP:1 | 45 | AAC normal seguido dos 25 zeros. |
| AAL+CKSNAP:5 | 800 | Todos os componentes exatamente zero. |

Zeros representam **ausência de pares de resíduos**, não ausência ou valor zero
do score de docking. Representações de pares isoladas não distinguem os 20
monômeros entre si: todos possuem o mesmo vetor. AAC continua distinguindo-os.
Esse efeito é esperado da regra autorizada e não é corrigido com novas features.

## Diagnóstico e implementação

Antes da correção, prepare_data/PreparedDataset.features bloqueavam pares em
bases contendo monômeros e sugeriam selecionar somente AAC. A inferência do AG
também chamava diretamente a transformação histórica. Alterar descriptors.py
invalidaria seu hash e impediria carregar caches/modelos anteriores.

A solução é aditiva:

- `descriptor_policy.py` centraliza a transformação zero_vector. Valida todas
  as sequências e descritores antes de preencher qualquer vetor; para comprimento
  >=2 delega ao extrator histórico sem alterar cálculos, normalizações ou ordem.
- `data.py` ativa a política somente se monômeros canônicos com alvo finito forem
  explicitamente admitidos. READY mantém a admissão automática existente;
  arquivos externos usam allow_singletons/--allow-singletons. A política não
  depende do nome da base ou do método LHS/Random.
- `training.py` grava o contrato no treinamento e nos metadados de cada bundle.
  `registry.py` fornece ModelBundle.transform, compartilhado por predict e pelo
  adaptador de inferência em optimization.py. O AD recebe a mesma matriz; seus
  cálculos, limites e critérios permanecem iguais.
- `dataset_builder.py` acrescenta somente a contagem de monômeros à auditoria
  de descoberta, usada pelas mensagens/resumo de interactive_workflows.py.
  CLI informa a nova semântica de --allow-singletons. O menu não é redesenhado.
- Os testes antigos da restrição são atualizados e test_singleton_policy.py
  cobre transformações, caches, modelos, UI e integração reduzida com AG.

`descriptors.py` e as funções públicas históricas permanecem intactos. Também
permanecem intactos os geradores LHS/Random, DataConfig, funções de docking,
esquema SQLite, surrogates, fórmulas do AD, workflow e operadores/defaults do AG.

Uso direto da interface nova, para código que extrai atributos fora do pipeline:

```python
from sagapep.descriptor_policy import transform_sequences

X = transform_sequences(["A", "AA"], ("AAC", "AAL"),
                        singleton_pair_policy="zero_vector")
assert X.shape == (2, 420)
```

O módulo histórico `sagapep.descriptors` continua com sua semântica original,
inclusive erro para monômeros em pares. Não há mudança silenciosa em chamadas
legadas. A implementação científica nova é a interface do adaptador acima.

## Fingerprints, caches e modelos

O campo `transformation_contract` contém singleton_pair_policy=zero_vector,
version=singleton-pairs-v1 e SHA-256 do adaptador. A assinatura histórica do
extrator continua sendo verificada, além desse contrato quando presente.

Datasets novos com monômeros incluem o contrato no fingerprint, nas chaves e
nos metadados de cache. Isso cria uma pasta nova e impede reutilização de cache
de outro contrato. A inclusão também vale para AAC em uma preparação nova que
agora admite pares: os atributos AAC são iguais, mas o contrato do dataset foi
ampliado e fica explicitamente registrado. Não são removidos caches anteriores.

Bases sem monômeros mantêm exatamente suas identidades anteriores. Artefatos
pré-existentes sem o campo continuam legados: preparados AAC com monômeros ainda
carregam e reutilizam seu AAC; para acrescentar pares, prepare novamente a fonte
na versão atual, em vez de editar o manifesto antigo. Modelos antigos continuam
carregáveis com as verificações originais de assinatura, features, scikit-learn,
hash joblib e igualdade de metadados. Modelos antigos de pares continuam recusando
monômeros; modelos novos com contrato usam zero_vector também na inferência.

Contratos desconhecidos, incompletos ou com assinatura divergente são recusados.
Não há aceitação indiscriminada de hashes antigos ou desativação da integridade.
Catálogo e seleção automática continuam com as mesmas regras; o fingerprint novo
distingue treinamentos sob a política autorizada dos treinamentos anteriores.

## Preparar base_lhs pelo menu

```powershell
.\.venv\Scripts\python.exe -m sagapep interactive
```

1. Escolha **2 — Preparar dados e descritores**.
2. Na lista de CSVs, selecione o número de base_lhs ou informe
   `data/datasets/base_lhs.csv`.
3. Mantenha as colunas, identificador e objetivo minimize, se forem os defaults.
4. Confira a mensagem de **20 monômeros** e **zero_vector**.
5. Responda **n** para parâmetros avançados se quiser as representações
   individuais padrão. Nenhuma seleção exclusiva de AAC é necessária.
6. Confira o resumo e confirme com **s**. Serão preservadas as 296 observações;
   os atributos são gravados em nova pasta sob results/modular/datasets/.

Para híbridos na opção 2, configure os parâmetros avançados e informe, por
exemplo, `AAC+AAL;AAL+CKSNAP:5`; vazio mantém o padrão existente. No menu 3,
as opções individuais, híbridas e grade principal continuam disponíveis.
Cancelar não inicia processamento persistente.

Equivalentes na CLI (os comandos de treino/AG são demonstrações reduzidas):

```powershell
python -m sagapep prepare --data data/datasets/base_lhs.csv
python -m sagapep prepare --data data/datasets/base_lhs.csv --representations "AAC+AAL;AAL+CKSNAP:5"
python -m sagapep train --data data/datasets/base_lhs.csv --representations "AAL;AAC+CKSAAGP:1" --algorithms BR --cv-splits 2 --cv-repeats 1
python -m sagapep ga --data data/datasets/base_lhs.csv --all-trained --runs 1 --generations 1
python -m sagapep prepare --data C:\Dados\externo.csv --allow-singletons
```

O AG continua com mínimo dois resíduos. Usar monômeros no treinamento não altera
seu espaço de busca, fitness, seleção, operadores ou defaults. O guia não autoriza
novos experimentos longos ou mudanças metodológicas adicionais.

## Validação e limites

Testes com fixtures identificadas como sintéticas cobrem os 20 aminoácidos,
todos os k suportados, dimensões/concatenação, igualdade exata para sequências
maiores, validações negativas e cache. Quinze modelos reduzidos (cinco algoritmos
em três representações) verificam treinamento, persistência e predição exata;
o teste de AG usa BR/AAL, população seis e uma geração. Modelos históricos
sem política são verificados separadamente.

Na base real base_lhs, somente a preparação e um smoke reduzido são realizados;
nenhum CSV, score, manifesto READY, snapshot, fonte HPEPDOCK ou banco é editado.
Registros, contagens, hashes e comparações estão em [validation.md](validation.md),
com evidências locais em results/singleton_zero_vector_20261105/.
Esses ensaios não reproduzem a grade integral nem comprovam todos os resultados
do artigo. Não incluem embeddings, novas estratégias de geração ou docking real.

A versão 0.8.1 é candidata PATCH, sem tag/release. Como o PR #9 (0.8.0) continua
aberto, a branch codex/singleton-pair-zero-vector parte dele e o PR da correção
tem como base codex/dataset-builder-lhs, isolando a revisão. Após integração do
PR #9, a base pode ser ajustada por revisão humana. Nenhum merge é automático.
