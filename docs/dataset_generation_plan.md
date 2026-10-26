# Plano técnico — candidata 0.8.0

Base: `main`/`origin/main` em `365686c16e528a5c5f872703b0298f9929abf41a`.
Baseline imutável: `v0.7.0` em `b925d3a50b2c10c149372f54c04756aafaf62ec3`.
Branch: `feature/dataset-generation`. A branch documental 0.7.1 permanece separada.

## Componentes

- `dataset_sampling.py`: configuração validada, cotas, random e LHS únicos.
- `dataset_physchem.py`: propriedades aproximadas e seleção max-min compartilhada.
- `dataset_esm2.py`: inferência CPU opcional, pesos explícitos e cache verificável.
- `dataset_manifest.py`, `dataset_generation.py`: staging, hashes e exportações.
- `dataset_docking.py`: reconciliação incremental, revisão e publicação sem SQLite.
- `dataset_catalog.py`: auditoria central e descoberta somente leitura.
- `dataset_cli.py`, `interactive_datasets.py`: adaptadores para os mesmos serviços.

## Contratos e adaptações

CSV final: exatamente `peptide_fasta_sequence,best_docking_score`, canônico,
único, scores reais finitos, ordem comprimento/lexicográfica. Geração não rotula.
Manifesto versionado registra configuração, proveniência, avaliações e escolhas.
Publicação completa exige cobertura integral e ausência de revisão pendente;
subconjuntos recebem outro identificador e relatório de exclusões.

`DataConfig` ganha política opcional de monômeros; sua ausência conserva o JSON
usado no fingerprint histórico. Preparação verifica AAC antes de extrair qualquer
representação incompatível. Não se alteram descritores, registry, surrogates,
equações, operadores/limites do AG ou esquema SQLite. O parser externo recebe
parâmetro opcional de comprimento mínimo, conservando o default dois.
CLI/menu acrescentam rotas de datasets e seleção explícita de CSV auditado.

## Riscos e validação

Riscos: colisões após discretização, saturação combinatória, `NA` no pandas,
monômeros descartados pela limpeza histórica, mistura de protocolos/réplicas,
download implícito e invalidação de caches/modelos. Mitigações: validação antes
de arquivos, cotas com capacidade, literal CSV, política condicional versionada,
hashes/seleção justificada, dependências tardias e pesos locais por padrão.
Testes unitários, integração CLI/menu e ciclo completo, embeddings simulados,
regressão integral, fingerprints históricos e hashes dos arquivos científicos.
CI Linux/Windows Python 3.11 sem instalar PyTorch.

A referência bibliográfica foi localizada, mas o texto integral CEC 2026 não foi
disponibilizado na tarefa nem localizado na consulta inicial. O método e as cotas
seguem a especificação transcrita pelo solicitante; nenhuma identidade de
sequências ou reprodução numérica do artigo será alegada.
