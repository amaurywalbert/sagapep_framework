from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as E
import hashlib,json,math,re
from pypdf import PdfReader

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'analises/apresentacao_baseline'
B=OUT/'.build'
d=json.loads((B/'data.json').read_text(encoding='utf-8'))
ns={'a':'http://schemas.openxmlformats.org/drawingml/2006/main','p':'http://schemas.openxmlformats.org/presentationml/2006/main','c':'http://schemas.openxmlformats.org/drawingml/2006/chart'}

def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for x in iter(lambda:f.read(2**20),b''):h.update(x)
    return h.hexdigest()

def fmt(x,n=4):return f'{x:.{n}f}'.replace('.',',')
def desc(x):return x.replace('CKSNAP_k5','CKSNAP(5)').replace('CKSAAGP_k1','CKSAAGP(1)').replace('+',' + ')
def table_rows(x):
    return [[''.join(tc.findall('.//a:t',ns)[i].text or '' for i in range(len(tc.findall('.//a:t',ns)))) for tc in row.findall('a:tc',ns)] for row in x.findall('.//a:tbl/a:tr',ns)]

with ZipFile(OUT/'apoio_resultados_completos.pptx') as z:
    assert len([x for x in z.namelist() if re.fullmatch('ppt/slides/slide[0-9]+.xml',x)])==16
    expected=[]
    for base in ['UESB','LHS','Random']:
        expected.extend([d['cohorts'][base][i:i+10] for i in range(0,50,10)])
    expected.append(d['cohorts']['LHS/AAC inicial'])
    count=0
    for i,records in enumerate(expected,1):
        rows=table_rows(E.fromstring(z.read(f'ppt/slides/slide{i}.xml')))[1:]
        assert len(rows)==len(records),(i,len(rows))
        for row,r in zip(rows,records):
            want=[str(r['rank']),r['model'],desc(r['descriptors']),f"{fmt(r['rmse_mean'])} ± {fmt(r['rmse_std'])}",fmt(r['mae_mean']),fmt(r['r2_mean']),fmt(r['cv_seconds'],2)]
            assert row==want,(i,row,want)
            count+=1
    assert count==155
print('155 linhas das tabelas de apoio conferidas no PPTX.')

with ZipFile(OUT/'apresentacao_baseline.pptx') as z:
    assert len([x for x in z.namelist() if re.fullmatch('ppt/slides/slide[0-9]+.xml',x)])==20
    x=E.fromstring(z.read('ppt/slides/slide10.xml'))
    rows=table_rows(x)[1:]
    records=[(base,r) for base in ['UESB','LHS','Random'] for r in d['cohorts'][base][:3]]
    assert len(rows)==9
    for row,(base,r) in zip(rows,records):
        assert row==[base,str(r['rank']),r['model'],desc(r['descriptors']),f"{fmt(r['rmse_mean'])} ± {fmt(r['rmse_std'])}",fmt(r['mae_mean']),fmt(r['r2_mean'])]
    charts=[x for x in z.namelist() if re.fullmatch('ppt/(slides/)?charts/chart[0-9]+.xml',x)]
    assert len(charts)==7
    for i,base in enumerate(['UESB','LHS','Random'],2):
        chartpath=next(p for p in charts if p.endswith(f'/chart{i}.xml'))
        x=E.fromstring(z.read(chartpath))
        vals=[float(v.text) for v in x.findall('.//c:ser/c:val/c:numLit/c:pt/c:v',ns)]
        expected=[r['rmse_mean'] for r in reversed(d['cohorts'][base][:3])]
        assert len(vals)==3 and all(math.isclose(a,b,rel_tol=1e-13) for a,b in zip(vals,expected))
        assert x.find('.//c:valAx/c:scaling/c:min',ns).attrib['val']=='0'
    assert len([x for x in z.namelist() if re.fullmatch('ppt/notesSlides/notesSlide[0-9]+.xml',x)])==20
print('Top 9 e dados/eixos de RMSE conferidos no PowerPoint principal.')

pdf=PdfReader(OUT/'apresentacao_baseline.pdf')
assert len(pdf.pages)==20
assert all(abs(float(p.mediabox.width)/float(p.mediabox.height)-16/9)<1e-5 for p in pdf.pages)
text='\n'.join(p.extract_text() for p in pdf.pages)
for value in ['12,5414','16,9890','17,4457','-274,111','-291,762','-284,675','Apto com ressalvas']:
    assert value in text,value
for name in ['roteiro.md','fontes.md']:
    s=(OUT/name).read_text(encoding='utf-8')
    for target in re.findall(r'\]\(([^)]+)\)',s):
        assert (OUT/target).exists(),target
assert len(re.findall(r'^## Slide \d+', (OUT/'roteiro.md').read_text(encoding='utf-8'), re.M))==20
print('PDF 16:9 com 20 páginas e links dos documentos conferidos.')

sources=json.loads((B/'source_snapshot.json').read_text(encoding='utf-8'))
assert all(sha(ROOT/r['path'])==r['sha256'] for r in sources)
protected=json.loads((ROOT/'analises/evidencias_baseline/preservacao_antes.json').read_text(encoding='utf-8'))
changed=[p for p,h in protected.items() if sha(ROOT/p)!=h]
assert not changed,changed
print(f'{len(protected)} arquivos científicos protegidos e {len(sources)} fontes da apresentação preservados.')
for name in ['apresentacao_baseline','apoio_resultados_completos']:
    rev='r6' if name=='apresentacao_baseline' else 'r8'
    receipt=json.loads((ROOT/f'analises/.apresentacao_baseline_qa/{name}-{rev}.validation.json').read_text(encoding='utf-8'))
    assert receipt['finalSha256']==sha(OUT/f'{name}.pptx')
    assert receipt['packageIntegrity']['finding_count']==0
    assert receipt['presentationLayout']['finding_count']==0 and receipt['presentationLayout']['warning_count']==0
result=dict(slides_principais=20,slides_apoio=16,paginas_pdf=20,linhas_conferidas=155,
    arquivos_protegidos=len(protected),fontes_preservadas=len(sources),powerpoint_nativo=True,
    novos_treinos=0,novas_inferencias=0,novos_ags=0,novos_dockings=0,
    arquivos={p.name:sha(p) for p in OUT.iterdir() if p.is_file()})
(ROOT/'analises/.apresentacao_baseline_qa/verificacao_entrega.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print('Entrega verificada sem novos experimentos.')
