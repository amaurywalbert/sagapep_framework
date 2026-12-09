# ESM-2 no SAGAPEP — perfil da baseline 1.1.0

Desde a integração dos artefatos canônicos, a baseline altera os nomes físicos e a resolução de cache, preservando
valores/contratos científicos e leitores históricos. Exemplos de nomes curtos
nesta página identificam funções lógicas nas execuções novas; consulte
[o contrato canônico e suas exceções](artifacts_and_preparation.md).

A baseline oferece o [protocolo de busca e avaliação](hyperparameter_search.md)
opt-in. Este documento descreve o extrator preservado e o treinamento histórico;
o novo perfil aplica scaler também aos descritores, Tabela II e ajuste final
somente no desenvolvimento. Não altera o contrato do encoder nem a seleção do AG.

O contrato do extrator introduzido no desenvolvimento 0.9.0 permanece preservado. No desenvolvimento 0.10.0, o menu 2 passou a oferecer seleção direta, entrada sem labels,
NPZ bruto associado às linhas, consumo por `--prepared` e nomes/manifestos
identificados. [Interface atual e roteiro de teste](artifacts_and_preparation.md).

O perfil opcional `esm2_vinicius` implementa a extração descrita por Duarte et al.
em [Improving Surrogate-Assisted Genetic Algorithm Peptide Discovery with ESM-2
Embeddings](references/Vinicius_cec_pap458s2.pdf), seção III-C. O PDF já estava
no repositório; não há implementação dos autores localizada em `src/`, `scripts/`
ou `examples/`. Os descritores, dados, defaults dos regressores, operadores,
fitness, domínio e validação externa da baseline permanecem preservados.
Este perfil não é um preditor direto de docking: produz atributos para regressão.

## Contrato científico e escolhas operacionais

| Elemento | Evidência/classificação | Implementação |
| --- | --- | --- |
| Checkpoint | Explícito no artigo, III-C | `esm2_t6_8M_UR50D`; backend HF `facebook/esm2_t6_8M_UR50D`; nenhuma variante maior. |
| Pesos e camada | Explícito, III-C | Pré-treinados, congelados; sem fine-tuning; `last_hidden_state` do último bloco (6). |
| Dimensão | Configuração do checkpoint | `hidden_size=320` e 6 camadas verificados antes da extração; 320 componentes. |
| Padding e truncamento | Explícito, III-C | `padding="max_length"`, `max_length=50`, `truncation=False`, tokens especiais incluídos na contagem. |
| Pooling | Explícito, III-C | `sum(hidden * mask[..., None], axis=1) / sum(mask, axis=1)`; padding tem peso zero. |
| BOS/EOS | Artigo não separa seu tratamento | Interpretação operacional literal: todo token com máscara 1 entra na média, inclusive BOS/EOS. Não se excluem especiais por iniciativa própria. |
| Regressão | Explícito, III-C | `StandardScaler` seguido de BR, RF, KNN, SVM/SVR ou MLP. |
| Biblioteca e versões | Não especificadas para extração | PyTorch + Transformers, imports tardios e extra opcional; versões efetivas registradas. |
| Revisão dos pesos | Não informada | Resolve `main` em commit SHA na primeira carga; tokenizer e encoder usam esse SHA. Bundle fixa a revisão efetiva. |
| Precisão | Não informada | Float32, sem autocast/quantização; decisão da implementação. |
| Dispositivo | Hardware exato da extração não informado | CPU padrão; `auto`, `cuda` e `cuda:N` opcionais. Dispositivo usado registrado; sem atribuição ao artigo. |
| Lote/cache | Não informados | Lote 32 padrão, cache bruto persistente e escrita atômica; configuráveis. |
| Sementes de extração | Não informadas | Encoder em `eval()` e `inference_mode()`, sem treinar ou aplicar dropout. Não se inventa seed dos autores nem se garante igualdade bit a bit entre dispositivos. |
| Alfabeto | Contrato do framework | 20 aminoácidos canônicos, normalização de caixa/espaços nas extremidades; vazios e caracteres incompatíveis geram erro. |

O [checkpoint oficial](https://huggingface.co/facebook/esm2_t6_8M_UR50D) e a
[documentação ESM do Transformers](https://huggingface.co/docs/transformers/model_doc/esm)
fundamentam a implementação do backend; não são evidência sobre o código dos autores.
Não se usa CLS/BOS isolado, logits de masked language modeling, concatenação com
descritores, atenções ou mapas de contato.

O tokenizer correspondente adiciona dois especiais às sequências canônicas:
48 resíduos ocupam 50 tokens; 49 resíduos ocupam 51 e são rejeitados. O código
valida o comprimento tokenizado real, sem assumir esse deslocamento para validar.
O limite do AG continua independente (até 10 resíduos por padrão); dados históricos
de treinamento não recebem esse filtro de comprimento do AG.

## Instalação e extração

No ambiente Python 3.11 do projeto:

```powershell
python -m pip install -e ".[esm2]"
python -m sagapep prepare --data data/base_uesb.csv --representations esm2_vinicius --output results/esm2_uesb
```

O primeiro uso baixa pesos/tokenizer públicos. `prepare` audita os dados pelos
mesmos critérios existentes e grava embeddings brutos em `storage/esm2_embeddings/`
e a proveniência em `DATASET/esm2_vinicius.json`, sem editar o CSV original.
As opções operacionais comuns são `--esm-device cpu|auto|cuda`,
`--esm-batch-size N`, `--esm-cache-dir PASTA`, `--esm-model-cache-dir PASTA` e
`--esm-local-files-only`. `cuda:N` pode ser configurado pelo JSON/API.
Após baixar os arquivos, a última opção permite executar sem acesso à rede.
Ausência das dependências opcionais produz instrução de instalação somente se
ESM-2 for solicitado; a baseline funciona sem elas.

Pela API, também é possível salvar uma matriz única com a ordem das entradas:

```python
import numpy as np
from sagapep.esm2 import get_extractor

extractor = get_extractor({"device": "cpu", "batch_size": 8})
X = extractor.transform(["ACD", "G", "ACD"])
assert X.shape == (3, 320)
np.save("results/esm2_embeddings.npy", X)  # criar results/ antes, se necessário
print(extractor.contract, extractor.runtime)
```

## Treinamento, avaliação, recarga e AG

O exemplo [esm2_quick.json](../examples/esm2_quick.json) é uma demonstração
reduzida com os cinco regressores: CV 2×1, teste 10%, RF 10 árvores e MLP
16 unidades/20 épocas; não reproduz o protocolo integral.

```powershell
# Treina, avalia CV/hold-out, ajusta modelo final e persiste scaler+regressor
python -m sagapep train --config examples/esm2_quick.json
python -m sagapep models --catalog results/esm2_quick/models

# Carrega modelos finais e usa o contrato congelado no AG; não retreina
python -m sagapep ga --config examples/esm2_quick.json --all-trained

# Executa os mesmos módulos de uma vez
python -m sagapep pipeline --config examples/esm2_quick.json
```

CV, previsões fora da dobra, teste separado, relatório e histórico usam os nomes
de artefatos existentes em `training_*`. Para inferência pela API:

```python
from pathlib import Path
from sagapep.registry import ModelCatalog

catalog = ModelCatalog(Path("results/esm2_quick/models"))
model_id = catalog.entries()[0]["model_id"]  # ou escolha um ID listado
bundle = catalog.load(model_id)
print(bundle.predict(["ACD", "G"]))
```

O menu oferece ESM-2 na seleção de representações individuais (opções 1 e 3 do
menu principal) e diretamente na preparação (opção 2 → modo 3). A grade tradicional
continua padrão; ESM-2 é isolado, sem pares/híbridos. O AG pelo menu 4 usa IDs
ou todos de um treinamento compatível. A seleção automática histórica 2+2 exige
simples/híbridos e não é reinterpretada como a seleção ESM do artigo.

O mesmo extrator atende UESB, LHS e Random. Para bases com monômeros, use
`--allow-singletons` nos CSVs externos; datasets READY já têm essa autorização.
Use os caminhos efetivos dos CSVs existentes, sem regenerar os dados:

```powershell
python -m sagapep train --data data/datasets/base_lhs.csv --dataset-id base_lhs --allow-singletons --representations esm2_vinicius --algorithms BR,RF,KNN,SVR,MLP --cv-splits 10 --cv-repeats 10 --test-fraction 0.1 --output results/esm2_lhs
python -m sagapep train --data data/datasets/base_random.csv --dataset-id base_random --allow-singletons --representations esm2_vinicius --algorithms BR,RF,KNN,SVR,MLP --cv-splits 10 --cv-repeats 10 --test-fraction 0.1 --output results/esm2_random
```

Random é extensão dos experimentos do framework; o artigo descreve SAGAPEP e LHS.
Os comandos acima são pontos de partida, não campanhas executadas nesta entrega.

## Scaler, persistência e custo

Cada `fit_surrogate` cria uma pipeline nova: embeddings → `StandardScaler` →
regressor. O scaler vê apenas o treino de cada fold; a avaliação hold-out usa
somente desenvolvimento. O ajuste operacional final usa a base completa,
conforme o contrato anterior do framework, e não gera métricas de generalização.
No BR ESM-2, a normalização L2 histórica é substituída por esse único scaler;
BR com descritores mantém o comportamento anterior. O scaler separado do AD
continua calculando distâncias pelo método histórico; não escala novamente a
entrada da pipeline do regressor nem muda o limiar/procedimento do domínio.

`model.joblib` contém pipeline, AD e referências; `metadata.json` inclui revisão,
checkpoint, última camada, máscara/pooling, especiais, 50 tokens, ausência de
truncamento, 320 atributos, versões e dispositivo. O encoder não é serializado
no bundle. Sua carga é sob demanda, reutilizada entre treinamento e AG no
processo; só faltas do cache executam o encoder. Para recarga/inferência, preserve
o ambiente registrado e a revisão dos pesos. Divergência de dependências, código
do extrator ou contrato gera erro explícito; não se faz migração implícita.
Bundles históricos sem contrato ESM-2 mantêm seus descritores e escalonamento.

O cache por sequência armazena apenas vetores **anteriores ao StandardScaler**.
A identidade inclui contrato completo, SHA dos pesos, camada, tokenização,
pooling, especiais, precisão, versões, assinatura do código e dispositivo usado.
Assim, folds reutilizam os vetores sem compartilhar estatísticas aprendidas.
Lote e caminhos não mudam o vetor e não entram na identidade científica. Entradas
duplicadas/ordem são reconstruídas após computar sequências únicas em lotes.
Arquivos NPZ usam `allow_pickle=False`, dimensão/tipo/finitude/hash/identidade
validados e substituição atômica de arquivo temporário único. Cache corrompido
gera erro com o caminho; remova apenas o arquivo indicado para recalculá-lo.

## Comparação e limites da reprodução

Separe a fidelidade da extração da reprodução do experimento completo:

| Elemento experimental do artigo | Situação nesta implementação |
| --- | --- |
| Extração ESM-2 congelada, 50 tokens, média pela máscara, scaler | Implementada; BOS/EOS é interpretação literal documentada. |
| 90% desenvolvimento / 10% teste | Mecanismo existente, opt-in `test_fraction=0.1`; default histórico 0.0 preservado. |
| CV 10 folds × 10 repetições | Mecanismo/default existentes; ensaios desta entrega usam 2×1. |
| Random search de 5 minutos por configuração | Disponível opt-in desde a candidata 0.11.0; limite flexível entre folds, decisões operacionais em hyperparameter_search.md. Não executada nos exemplos históricos desta página. |
| Hiperparâmetros/artigo | Defaults históricos preservados; MLP do artigo usa ReLU/Adam/lote 512/early stopping, diferindo do default histórico tanh. Nenhuma métrica pode ser apresentada como reprodução dos modelos ajustados dos autores. |
| Escalonamento dos descritores tradicionais no artigo | O artigo aplica StandardScaler entre todas as representações e regressores. Esta extensão aplica-o ao ESM-2 e preserva o pré-processamento da baseline histórica nos descritores; essa comparação não equivale automaticamente à baseline reavaliada no artigo. |
| Modelo final para teste do artigo | Avaliador usa desenvolvimento; bundle operacional é reajustado em toda a base, como antes. |
| Seleção para AG e Top 10 | Regras históricas 2+2/IDs/todos, AD e ranking por elegíveis preservados; não implementa automaticamente a seleção de dois ESM + duas referências do artigo nem sua coleta por execução. |
| Base SAGAPEP de 296 linhas no artigo | Limpeza UESB atual mantém 295 sequências distintas; auditar exclusões e amostras antes de alegar equivalência. |
| Seed, split exato e pesos/revisões dos autores | Evidência insuficiente para prometer igualdade numérica. |
| Random e docking novo | Random é extensão; nenhum docking foi submetido. |

Para comparar representações no framework, use o **mesmo dataset preparado**,
alvo, desenvolvimento/teste, folds, semente, regressores, hiperparâmetros e AG.
Treinar ambas no mesmo treinamento garante os mesmos índices. Exemplo opt-in:

```powershell
python -m sagapep train --data data/base_uesb.csv --representations "AAC;esm2_vinicius" --algorithms BR,RF --paired-representation-seeds --seed 42 --cv-splits 10 --cv-repeats 10 --test-fraction 0.1 --output results/esm2_comparison
```

`paired_representation_seeds=true` no JSON (ou a flag acima) pareia seeds do
ajuste final e do AG por algoritmo/finalidade/execução; CV já usa as mesmas seeds
por fold. É uma opção explícita para novas comparações. O default continua
derivando seeds também da representação, preservando trajetórias históricas.
Mesmas seeds não tornam as populações evoluídas iguais quando o fitness muda.
Não misture bases, amostras, protocolos ou hiperparâmetros para atribuir diferenças
somente à representação. Resultados publicados não são valores esperados de testes.

## Verificação reproduzível

```powershell
# Suíte offline com mocks; integração real é opt-in
python -m unittest discover -s tests -v

# Pequeno teste com pesos reais; usa CPU e rótulos sintéticos
$env:SAGAPEP_ESM2_INTEGRATION="1"
python -m unittest discover -s tests -p test_esm2.py -v
Remove-Item Env:SAGAPEP_ESM2_INTEGRATION

# Smoke persistente dos cinco regressores: 12 amostras, CV 2×1,
# hold-out 25%, 1 geração, população 4, 1 execução/modelo
python scripts/smoke_esm2.py --local-files-only
```

Sem pesos locais, omita `--local-files-only` para o primeiro download. O smoke
ajusta RF com 3 árvores, KNN com 2 vizinhos, MLP com 4 unidades/2 épocas somente
nesse ensaio; não são novos defaults. Gera evidência e relatórios em pasta nova,
com alvos explicitamente sintéticos. Não mede qualidade científica dos modelos.
O registro de execução desta entrega está em [validation.md](validation.md).
