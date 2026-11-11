"""Documenta a origem local dos dados exibidos nos slides."""
from pathlib import Path
import json,os

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'analises/apresentacao_baseline'
d=json.loads((OUT/'.build/data.json').read_text(encoding='utf-8'))
m=json.loads((OUT/'.build/slide_manifest.json').read_text(encoding='utf-8'))
snapshot=json.loads((OUT/'.build/source_snapshot.json').read_text(encoding='utf-8'))

def link(p,label=None):
    return f'[{label or p}]({os.path.relpath(ROOT/p,OUT).replace(chr(92),"/")})'

text='''# Fontes e rastreabilidade da apresentação

## Escopo

Apresentação principal com 20 slides, em português brasileiro, para cerca de 26,5 minutos. O arquivo separado de apoio contém 16 slides, com as 150 combinações das grades completas e os cinco artefatos do treino LHS inicial. Esses cinco resultados não recebem peso duplo nem são tratados como réplicas independentes.

A apresentação usa somente resultados locais já executados. Não há revisão bibliográfica, comparação com artigos ou números externos. Os comandos mostrados são entradas documentadas, não alegações sobre o comando histórico exato das campanhas.

O ambiente não dispõe de pdflatex, xelatex, lualatex, tectonic ou latexmk no PATH. Utilizou-se a alternativa PowerPoint 16:9. Tabelas, gráficos e diagramas são objetos editáveis, não imagens de slides. A cópia `apresentacao_baseline.pdf` contém os mesmos 20 slides, exportados pelo Microsoft PowerPoint para leitura. A identificação institucional e pessoal não foi inferida de nomes de arquivos, da base UESB ou do usuário do GitHub.

## Fontes prioritárias

'''
text+=link('analises/relatorio_baseline_experimental.md','Relatório experimental')+' e '+link('analises/figuras_baseline','figuras previamente conferidas')+'.\n\n'
text+='Os gráficos dos slides foram reconstruídos como gráficos nativos com os mesmos resultados. Os três painéis do slide 11 mostram as três menores médias de cada base. O slide 14 resume as mesmas trajetórias históricas usadas na análise anterior, exibindo as médias por geração. A variabilidade entre AGs consta na tabela e nas notas. As figuras originais estão copiadas sem alteração em `figuras/`.\n\n'
text+='## Valores centrais e arquivos primários\n\n| Base | Combinação de menor RMSE | RMSE | MAE | R² | Fonte primária |\n|---|---|---:|---:|---:|---|\n'
for base in ['UESB','LHS','Random']:
    r=d['cohorts'][base][0]
    text+=f"| {base} | {r['config']} | {r['rmse_mean']:.4f} | {r['mae_mean']:.4f} | {r['r2_mean']:.4f} | {link(d['metric_sources'][base],'Resumo CV')} |\n"
text+='\nNão existe ranking global entre bases. UESB tem distribuição do alvo e comprimentos distintos das bases curtas. As diferenças de média não são apresentadas como superioridade estatística.\n\n'
text+='| Base | Configuração geradora do melhor observado | Peptídeo | Score rank 1 | Fonte primária |\n|---|---|---|---:|---|\n'
for r in d['external']:
    text+=f"| {r['base']} | {r['configuracoes']} | {r['melhor_peptideo']} | {r['melhor_score']:.3f} | {link(r['pasta']+'/external_validation_peptides.csv','Pares observados')} |\n"
text+='\nEsses scores são observações de docking exploratório em amostras selecionadas e com coberturas diferentes. Os protocolos estão UNVERIFIED, comparable=False, sem pares formalmente comparáveis. Não representam validação biológica nem comparação causal entre estratégias.\n\n'
text+='## Mapa por slide\n\n'
for row in m['slides_main']:
    text+=f"### Slide {row['n']} — {row['title']}\n\n"
    text+='; '.join(link(p) for p in dict.fromkeys(row['sources']))+'.\n\n'
text+='''## Definições e unidades

- RMSE e MAE: médias das 100 dobras, na escala do alvo registrado. Menor é melhor.
- R²: média dos valores por dobra. Maior é melhor. Não se substitui pela métrica das previsões agrupadas.
- DP preditivo: desvio-padrão amostral entre dobras (ddof=1), sem independência entre campanhas. Não é intervalo de confiança.
- Não há boxplot de treinamento independente porque não existem réplicas independentes suficientes. As 100 dobras não são 100 campanhas.
- DP do AG: desvio-padrão amostral entre dez seeds distintas de busca, com modelo e AD congelados. Não mede variação do treinamento.
- Melhor fitness final médio: média, entre os dez AGs, do melhor fitness ao término da geração 50. Média da população final é uma métrica diferente e aparece no roteiro e nos registros completos.
- O score previsto pelo surrogate e o score observado de docking pertencem a campos distintos. Valores menores são favoráveis na minimização.
- Docking observado usa rank 1, mesmo quando outra pose possui um valor numérico ligeiramente menor. A escolha é a referência do protocolo e não foi alterada.
- Segundos de CV incluem ajuste e previsão. Não há tempo isolado de inferência. O tempo de AG mostrado é o total de 500 buscas da base, não o custo da configuração vencedora.
- Consultas inéditas ao oráculo por execução e tempo de docking não estão disponíveis. Referências importadas/reutilizadas e poses não são contadas como novas chamadas.
- Histograma do slide 6: contagens de sequências por base, em faixas de 40 pontos, com fronteiras de −260 a 20. As fronteiras são classes do gráfico, não observações adicionais. Os alvos registrados são negativos.

## Apoio completo

| Slides do apoio | Conteúdo | Fonte |
|---|---|---|
'''
for a,b,base in [(1,5,'UESB'),(6,10,'LHS'),(11,15,'Random')]:
    text+=f'| A{a}–A{b} | 50 combinações {base}, dez por slide | {link(d["metric_sources"][base])} |\n'
text+=f'| A16 | Cinco modelos AAC do treino LHS inicial | {link(d["metric_sources"]["LHS/AAC inicial"])} |\n'
text+='\nDados numéricos completos e tempos: '+link('analises/tabelas_baseline/ranking_preditivo_completo.csv')+'. Parâmetros por modelo: '+link('analises/tabelas_baseline/parametros_modelos.csv')+'. AG completo: '+link('analises/tabelas_baseline/comparacao_ag_completa.csv')+'.\n\n'
text+='## Recursos gráficos\n\n'
text+='- `figuras/dados_graficos.json`: contagens do histograma e médias/DP das trajetórias históricas, sem novas previsões.\n'
text+='- `figuras/01_ranking_rmse_*.png`: cópias integrais dos três rankings originais para consulta.\n'
text+='- `figuras/03_convergencia_ag.png`: cópia integral do gráfico original, com média e DP entre dez buscas.\n'
text+='- Arquitetura e fluxo: objetos vetoriais nativos nos slides 3 e 4, derivados dos módulos reais.\n\n'
text+='## Integridade das fontes consultadas\n\nHashes SHA-256 dos arquivos lidos para preparar os slides. Fontes locais e dados originais foram mantidos.\n\n| Arquivo | SHA-256 |\n|---|---|\n'
for r in snapshot:
    text+=f'| {link(r["path"])} | `{r["sha256"]}` |\n'
text+='\n## Situação documental\n\nA apresentação complementa a análise em revisão, candidata prevista 0.8.3. Os módulos científicos e as versões do software permanecem preservados nesta entrega documental. A integração/publicação requer o incremento sincronizado previsto no CONTRIBUTING. Não há nova tag, release ou execução científica.\n'
(OUT/'fontes.md').write_text(text,encoding='utf-8')
print('Fontes e rastreabilidade gravadas.')
