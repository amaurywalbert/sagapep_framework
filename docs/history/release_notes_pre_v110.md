# Registro histórico anterior à consolidação 1.1.0

As condições de candidata e espera abaixo descrevem o estado anterior à autorização de 09/12/2026.

# Candidata v1.0.1 — cache e progresso do AG (rascunho)

Corrige varreduras quadráticas e regravação do índice por vetor em cache grande;
publica somente o lote utilizado. Acrescenta gerações/fases/tempo e heartbeat de
15 segundos, preservando integralmente o AG e contratos científicos.

333 testes locais (331 aprovados, duas omissões), onze novas regressões, duas bases
com ESM-2 real em CPU, 127 arquivos auditados e previsões operacionais preservadas.
[Diagnóstico e instruções para reiniciar a sessão](../ga_cache_progress.md).
CI final no PR da branch `codex/ga-cache-progress`; sem merge/tag/release definitiva.

---

# Candidata v1.0.0 — artefatos canônicos (rascunho)

Substitui nomes físicos genéricos nas execuções novas por um arquivo canônico
com base, algoritmo, representação, etapa, conteúdo, detalhes e execução.
Dados/modelos anteriores continuam legíveis; não há migração automática.
Menu, CLI, catálogo, tuning, AG, docking e relatórios resolvem por função.
Os protocolos científicos e a seleção de todos os algoritmos permanecem disponíveis.

Validação local: 322 testes (320 aprovados, duas omissões esperadas), mais
15 regressões específicas após o ajuste de aliases 8.3 do Windows; resultado
da suíte de 323 testes do commit final no PR #15. Integração real
ESM-2 em CPU aprovada separadamente; 11 tabelas e previsões dos cinco algoritmos
exatamente iguais à candidata 0.11.0; matriz ESM-2 6×320 e contrato exatamente iguais.
[Auditoria, smokes e limites](../validation.md) e [convenção/exemplos](../artifacts_and_preparation.md).

**Sem merge, auto-merge, tag ou release definitiva.** Aguardar CI remoto e testes
e autorização do responsável. As notas abaixo são o rascunho histórico 0.10.1;
a release em draft anterior não foi modificada.

---

# v0.10.1 — baseline computacional com ESM-2 (rascunho)

**Candidata, aguardando testes e confirmação explícita do responsável.**
Estas notas não identificam uma release definitiva ou uma baseline já integrada.

Baseline computacional com ESM-2 para o desenvolvimento do framework da tese
de doutorado, no Programa de Pós-graduação em Ciência da Computação da UFU,
sob orientação do professor Dr. Murillo Guimarães Carneiro.

A reprodução do SAGAPEP fornece a referência inicial; embeddings ESM-2
congelados ampliam as representações. A candidata organiza o ponto de partida
de engenharia e experimentação das próximas contribuições da tese.

## Comportamento disponível

- Preparação pelo menu principal 2/CLI: escolha ESM-2, aceite sequências sem scores,
  preserve IDs/ordem/duplicatas e grave matriz bruta 320D com associação às linhas.
- Perfil `esm2_vinicius`: t6/8M congelado, última camada, 50 tokens, pooling pela
  máscara incluindo especiais ativos; decisões operacionais e diferenças do
  manuscrito explicitadas em `docs/esm2.md`.
- Cache por sequência/contrato/revisão, treino a partir da matriz persistida,
  StandardScaler ajustado por treino e pipeline recarregável BR/RF/KNN/SVR/MLP.
  O AG aplica a representação e o pré-processamento do bundle.
- Nomes identificados em `_artifacts/` e manifestos com proveniência,
  configuração, versões, vínculos e hashes. Caminhos curtos e histórico mantidos.
- README/contrato da tese reorganizados, versão runtime centralizada,
  CI comum Linux/Windows separado da integração ESM-2 real CPU e restrições
  opcionais das bibliotecas testadas.
- Produtos de análise/cache/resultados operacionais ignorados; fontes de análise,
  dados de referência, fixtures e evidências já rastreadas preservados.

## Validação e alcance

O registro atualizado está em `docs/validation.md`. A suíte comum usa mocks do
encoder; a integração separada utiliza pesos reais CPU. O smoke percorre menu,
cache, preparo, cinco regressores, persistência/inferência e AG com alvos
sintéticos e orçamento reduzido. Esses resultados verificam software e não
reproduzem métricas científicas do artigo ou novo docking.

Na candidata 0.10.1: 289 testes locais (287 aprovados, dois ignorados); integração
ESM-2 CPU com 14 aprovados; smoke 13×320 com cinco modelos e 55 hashes conferidos;
11 tabelas e previsões dos cinco algoritmos tradicionais exatamente iguais à
tag v0.8.2 no ensaio reduzido. O status remoto do commit final está no PR.

## Compatibilidade e limitações

O default tradicional, algoritmos, hiperparâmetros padrão, operadores/fitness
e AD são preservados. Bundles antigos exigem seu ambiente e assinaturas;
scikit-learn 1.8.0 não é convertido para 1.9.1. ESM-2 também fixa revisão e
contrato do extrator. Nenhum modelo histórico é regravado ou resultado renomeado.

O encoder é congelado; não há fine-tuning. A reprodução integral do tuning e do
protocolo de Duarte et al., aprendizagem ativa, meta-aprendizado e coordenação
adaptativa permanecem futuras. Há diferenças documentadas de pré-processamento,
dados e ajuste final em relação ao artigo.

## Instalação da candidata

```powershell
git clone --branch codex/esm2-menu-artifact-names https://github.com/amaurywalbert/sagapep_framework.git
cd sagapep_framework
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[esm2]"
.\.venv\Scripts\python.exe -m sagapep interactive
```

Selecione **2 → base → 3 (ESM-2)**. CPU é padrão; o primeiro uso baixa pesos
públicos. Para um smoke reduzido automático:
`python scripts/smoke_menu_preparation.py --download-weights`, no ambiente instalado.

## Condições de consolidação

PR e notas permanecem em rascunho. CI aprovado isoladamente não substitui os testes
do responsável. Só após sua confirmação explícita será possível integrar pelo
fluxo normal, finalizar o changelog e identificar o commit consolidado por tag.
Não habilitar auto-merge ou publicar esta candidata como definitiva.

A última release consolidada continua sendo v0.8.2. As candidatas intermediárias
não são publicações independentes. Todas as tags e releases anteriores permanecem
preservadas. Pesos, modelos, caches, SQLite, bases operacionais e resultados
volumosos não são anexados a esta entrega.
