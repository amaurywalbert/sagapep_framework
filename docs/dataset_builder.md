# Dataset Builder — consolidado na versão 0.8.2

O desenvolvimento das candidatas 0.8.0/0.8.1 está incorporado à
[baseline 0.8.2](baseline_v082.md). Registros de auditoria abaixo conservam as
versões e condições em que as evidências foram obtidas.

O builder independente implementa somente Random e LHS tradicional. Sequências
geradas não têm scores e permanecem PENDING até receberem avaliações externas.
O preset article-296 reproduz o procedimento metodológico publicado, sem afirmar
que recupera as mesmas sequências dos autores. Não há conclusão de superioridade
do LHS, extração ESM-2, propriedades físico-químicas ou docking automático.

## Arquitetura e arquivos

| Componente | Responsabilidade |
| --- | --- |
| `dataset_sampling.py` | SamplingConfig, cotas, Random, LHS e auditoria de colisões. Registro de estratégias extensível, com apenas random/lhs implementados. |
| `dataset_builder.py` | IDs, geração, CSV/FASTA/TXT, manifestos, hashes, relatório e catálogo. |
| `dataset_finalize.py` | Cobertura, planejamento/exportação, importações incrementais e finalização. |
| `dataset_cli.py` | Comandos dataset-* pelos mesmos serviços. |
| `interactive_datasets.py` | Menu 8, confirmação, correção de campos e cancelamento. |

Adaptações em `config.py`/`data.py` permitem monômeros opt-in e verificam publicação
e proveniência. `external_import.py` recebe comprimento mínimo opcional; o
repositório/CLI de docking propagam esse parâmetro. `docking_schema.py` acrescenta
v2; `docking_repository.py` exige backup antes da migração. CLI principal e
formulários recebem rotas/descoberta. Na correção 0.8.1, treinamento, catálogo e
inferência recebem somente a propagação do contrato zero_vector; `interactive.py`,
workflow, descritores históricos, surrogates, domínio e AG conservam seu código.
Também são atualizados documentação, versão, changelog e ignore seletivo.

O plano anterior à implementação e a auditoria dos consumidores estão em
[dataset_generation_plan.md](dataset_generation_plan.md). A baseline v0.7.0,
`data/base_uesb.csv`, matrizes históricas, modelos e resultados são preservados.

## Amostragem e reprodutibilidade

Alfabeto: `ACDEFGHIKLMNPQRSTVWY`, importado de descriptors.py.

| Comprimento | article-296 |
| --- | ---: |
| 1 | 20 |
| 2 | 36 |
| 3–10 | 30 por comprimento |
| Total | 296 |

No preset, comprimento 1 enumera o alfabeto uma vez, nos dois métodos. Nos demais
comprimentos, LHS usa SciPy qmc.LatinHypercube(d=L, scramble=True, strength=1,
optimization=None) e `floor(20*u)` em cada coordenada. Não há pós-otimização.
Uma colisão após discretização rejeita o bloco completo daquele comprimento;
o mesmo gerador avança e gera outro bloco de n pontos, preservando a
estratificação do bloco aceito. Manifesto registra colisões por bloco,
tentativas, seed derivada e parâmetros. `--max-attempts` limita as regenerações
(padrão 1000); se esgotar, há erro antes de criar arquivos. Amostras densas podem
esgotar tentativas mesmo combinatoriamente viáveis. Nunca há fallback Random.

Random usa o algoritmo finito de Floyd para selecionar uniformemente, sem
reposição, inteiros do espaço de 20^L sequências. A codificação em base 20 dá
amostragem uniforme de sequências de comprimento fixo, sem laço de colisões e
com quantidade garantida quando viável. A ausência de reposição faz parte do
desenho; resíduos entre observações não são amostras independentes.

No modo custom, a distribuição padrão é uniforme **por comprimento**, com
restos destinados aos comprimentos menores. Se uma cota atingir 20^L, a cota é
saturada e o restante redistribuído entre os demais comprimentos. Não é uniforme
no espaço total de sequências. Alocação JSON explícita deve somar size; não é
alterada para contornar inviabilidade. Quantidades, limites e seed são validados.
Configuração custom não equivale ao experimento original. Para comparação
controlada, use article-296 nos dois métodos e múltiplas seeds independentes.

As versões de Python, NumPy, SciPy e demais bibliotecas são registradas. Para
SciPy >=1.15 usa-se rng; versões anteriores suportadas usam seed. A reprodução
exata exige as versões registradas, além da configuração e seed.
Veja o [contrato oficial de LatinHypercube](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.qmc.LatinHypercube.html).

## Comandos no Windows PowerShell

`python` representa `.\.venv\Scripts\python.exe`, com o pacote instalado.

```powershell
python -m sagapep dataset-generate --method lhs --preset article-296 --dataset-id lhs_article --seed 42
python -m sagapep dataset-generate --method random --preset article-296 --dataset-id random_article --seed 42
python -m sagapep dataset-generate --method random --min-residues 1 --max-residues 10 --size 296 --dataset-id random_custom --seed 42
python -m sagapep dataset-generate --method lhs --min-residues 2 --max-residues 10 --size 560 --dataset-id lhs_custom --seed 42
python -m sagapep dataset-generate --method lhs --min-residues 2 --max-residues 3 --size 40 --allocation '{"2":20,"3":20}' --dataset-id lhs_quotas
python -m sagapep dataset-list
python -m sagapep dataset-status --dataset-id lhs_article
python -m sagapep dataset-export --dataset-id lhs_article --output results/lhs_export_01
```

`--root OUTRA_RAIZ` muda a raiz data/ para todos os comandos. Se o ID for omitido
na geração, um ID único é criado. IDs repetidos e diretórios de exportação já
existentes são recusados. O preset não aceita alterar size, limites ou alocação.

```text
data/
  base_uesb.csv                 # intacto
  processed/                   # intacto
  pending/lhs_article/
    sequences.csv              # somente peptide_fasta_sequence
    pending.fasta
    sequences.txt
    report.md                  # comprimentos e composição
    manifest.json
    imports/<sha256>/          # cópias dos retornos/mapas importados
  datasets/lhs_article.csv      # somente depois da finalização
  manifests/lhs_article.json    # publicação READY e snapshot
```

Exemplo inicial de sequences.csv do preset:

```csv
peptide_fasta_sequence
A
C
D
```

Não há coluna de score vazia ou fictícia. PENDING/PARTIAL não entram no catálogo
de datasets treináveis. Um arquivo gerado sem publicação READY também é recusado
na preparação, mesmo se um CSV tiver ficado após publicação interrompida.

## Protocolo, importação e finalização

Crie um JSON com o protocolo realmente aplicado. O exemplo abaixo registra
somente o contexto genérico informado, **não um protocolo experimental verificado**:

```json
{
  "method": "HPEPDOCK",
  "scoring_function": "ITScore",
  "target_name": "receptor genérico informado no artigo",
  "binding_site": "resíduos de referência genéricos; parâmetros não disponíveis",
  "verification_status": "UNVERIFIED",
  "campaign_id": "minha_campanha_de_dataset",
  "reference_definition": "rank1"
}
```

Informe receptor, preparações, parâmetros e evidências reais quando disponíveis.
Não marque VERIFIED apenas por usar o mesmo servidor. Protocolos incompletos sem
campanha permanecem REVIEW_REQUIRED conforme o contrato existente. O objetivo
do builder é minimize; rank1 é a definição de referência admitida.

```powershell
python -m sagapep dataset-plan --dataset-id lhs_article --protocol protocolo.json --output results/lhs_plan_01
# Faça a submissão manual; somente depois registre o envio real:
python -m sagapep docking-submit --protocol protocolo.json --min-residues 1 --sequences A C D --external-job-id JOB_REAL --reason "Envio manual confirmado"
python -m sagapep dataset-import --dataset-id lhs_article --protocol protocolo.json --files "C:\Retornos HPEPDOCK\lote1.tar.gz"
python -m sagapep dataset-status --dataset-id lhs_article
python -m sagapep dataset-import --dataset-id lhs_article --files "C:\Retornos HPEPDOCK\lote2.tar.gz"
python -m sagapep dataset-finalize --dataset-id lhs_article
```

Exportar/planejar não cria banco nem submissões e não exige AG/Top 10. Sequências
com resultado disponível, envio ativo ou revisão pendente não entram no FASTA
para nova submissão. O JSON de exportação preserva a classificação de cada uma.
`--database` seleciona um banco existente ou novo (padrão storage/docking_registry.sqlite).

O comando dataset-import expande arquivos/pastas pelo descobridor já existente,
valida todas as identidades com o parser único antes da escrita, rejeita resultados
inesperados e preserva cópias de fontes/mapas com hashes. `--mapping` e
`--expected-poses` seguem os contratos existentes. CSV com peptide/sequence e
docking_score é aceito; múltiplas poses exigem ranks e jobs explícitos quando
necessário. Nunca se associa score por posição. Importações são transacionais
por arquivo e idempotentes. Um lote posterior que falhar não desfaz arquivos já
importados com sucesso; o histórico é preservado.

O primeiro vínculo grava protocolo/campanha no manifesto; vínculos divergentes
são rejeitados. Fontes importadas diretamente por docking-import também podem
ser reutilizadas na finalização declarando --protocol. Nesse caso, preserve os
originais conforme o manual do banco; o snapshot guarda seus hashes/proveniência.

Com parte dos resultados, o estado consultado é PARTIAL; cobertura completa
ainda permanece PARTIAL até dataset-finalize explícito. Status é somente leitura;
importação pelo builder atualiza o estado gravado. Importações pelo serviço
genérico podem deixar o estado gravado anterior: consulte dataset-status com o
protocolo para a cobertura efetiva. Réplicas exigem:

```powershell
python -m sagapep docking-info --sequence A
python -m sagapep docking-select-reference --evaluation-id 12 --reason "Seleção após revisão dos jobs"
```

A finalização usa selected_poses do repositório: verifica hashes das avaliações,
continuidade dos ranks, integridade, sequência exata e referência rank 1. Não usa
o mínimo de poses/jobs. Sem todas as referências elegíveis há erro e nenhum CSV
final. O manifesto READY guarda avaliações, seleção explícita, jobs, fontes,
protocolo e snapshot. O dataset pronto é imutável e seu status usa esse snapshot,
independentemente de futuras alterações no banco.

## Monômeros e dados externos

AAC mantém seu cálculo normal para comprimento 1. Na candidata 0.8.1, AAL,
CKSNAP (todos os k) e CKSAAGP (todos os k) usam zero_vector para monômeros
admitidos, inclusive em híbridos. Essa regra foi confirmada diretamente por
Vinícius P. Duarte e fornecida pelo responsável pelo projeto; não é atribuída
como detalhe explícito do artigo. Os vetores possuem 400, 400 e 25 zeros,
respectivamente, indicando ausência de pares, não de score de docking.
Uma camada aditiva preserva descriptors.py e seus contratos históricos.
Veja [política, compatibilidade e instruções do menu](singleton_policy.md).

```powershell
python -m sagapep prepare --data data/datasets/lhs_article.csv
python -m sagapep train --data data/datasets/lhs_article.csv --representations "AAL;AAC+CKSAAGP:1" --algorithms BR --cv-splits 2 --cv-repeats 1
python -m sagapep ga --data data/datasets/lhs_article.csv --all-trained --runs 1 --generations 2
python -m sagapep prepare --data C:\Dados\externo.csv --allow-singletons --sequence-column seq --target-column score --invalid-policy error
```

As opções reduzidas de treino/AG acima são exemplos de software, não o protocolo
experimental integral. O mínimo do AG continua dois, independentemente de
monômeros no treinamento. Bases geradas READY habilitam monômeros automaticamente;
bases externas exigem --allow-singletons ou configuração equivalente. Defaults
históricos continuam recusando/limpando monômeros conforme sua política anterior.

O catálogo examina somente CSVs diretamente em data/ e data/datasets/, usando
prepare_data/DataConfig em modo estrito e temporário: colunas, sequência, alvo
finito, duplicatas/conflitos, quantidade e hash. Arquivos sem manifesto podem ser
válidos; diretórios operacionais não são percorridos. Na CLI, qualquer caminho
explícito e mapeamento continuam aceitos. Fontes nunca são limpas in-place.
NA/NAN são preservados como sequências. Cada treino identifica o conjunto pelo
fingerprint; em datasets READY ele também incorpora protocolo/referências.
Fingerprints de bases históricas não afetadas permanecem iguais.

## Migração SQLite

O esquema v2 reconstrói somente peptides para admitir comprimento 1. A migração
v1 publicada não é alterada. IDs, tabelas dependentes, avaliações, origens,
submissões e históricos são copiados sem renumeração; foreign_key_check é
verificado antes do commit. Banco antigo não é migrado por uma importação:

```powershell
python -m sagapep docking-init --database storage/docking_registry.sqlite --backup-dir results/docking_backups
```

A API SQLite faz backup consistente antes da migração, verifica integridade e
grava manifesto com hash. Sem --backup-dir a operação é recusada e não altera
o banco. Menu 7 → 8 oferece o mesmo fluxo. Bancos novos já nascem v2; a baseline
antiga deve usar sua cópia v1 preservada ao reproduzir a v0.7.0.

## Demonstração verificável e limites operacionais

```powershell
python scripts/demo_dataset_builder.py --output results/demo_dataset_novo
```

O diretório deve ser novo. O script gera LHS e Random comparáveis, ambos com
296 sequências distintas e cotas do artigo, e mantém ambos PENDING. Em um
**terceiro dataset explicitamente sintético**, gera seis sequências, importa
dois lotes artificiais e finaliza. Nenhum score sintético é atribuído aos presets.
summary.json, fontes e manifestos permitem auditar o fluxo. O CSV sintético
final possui exatamente as colunas pedidas, por exemplo:

```csv
peptide_fasta_sequence,best_docking_score
E,-10.0
T,-11.0
```

Esse trecho contém as duas primeiras linhas da execução local auditada, com
scores exclusivamente sintéticos; não é uma medição de docking real. O demo
validado gerou E, T, TC, PT, TGQ e GEY, com scores -10, -11, -10, -11, -12 e -13.
Após os lotes, a cobertura foi 2/6 e 6/6; o estado só mudou para READY na
finalização explícita. LHS/Random article-296 tiveram zero colisões nessa seed,
sem que esse resultado implique superioridade de um método.

IDs e criação exclusiva bloqueiam sobrescrita. Manifestos são substituídos
atomicamente e têm checksum; hashes detectam adulterações acidentais, sem
autenticar uma fonte maliciosa. A publicação de CSV e manifestos envolve mais
de um arquivo: uma interrupção pode deixar artefatos órfãos, que são recusados;
preserve-os e use outro ID após investigação, sem sobrescrevê-los. Não execute
dois escritores simultâneos no mesmo dataset. Repositório SQLite continua
transacional por operação/arquivo, sem uma transação distribuída com manifestos.

Validação e comparação determinística estão registradas em [validation.md](validation.md).
Nenhuma tag ou release definitiva é publicada antes da integração.
