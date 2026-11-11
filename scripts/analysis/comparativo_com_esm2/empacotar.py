"""Empacota somente a entrega pública; exige hashes da revisão visual registrada."""
from pathlib import Path
import hashlib
import json
from zipfile import ZipFile, ZIP_DEFLATED

OUT = Path(__file__).resolve().parents[3] / 'analises/comparativo_com_esm2'
def sha(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()

visual = json.loads((OUT/'evidencias/revisao_visual.json').read_text(encoding='utf-8'))
for item in visual['arquivos']:
    assert sha(OUT/item['path']) == item['sha256'], item['path']
audit = json.loads((OUT/'evidencias/verificacao_final.json').read_text(encoding='utf-8'))
assert audit['total'] == audit['aprovadas'] == 218
package = OUT/'pacote_comparativo_esm2.zip'
manifest = OUT/'evidencias/entrega.json'
files = sorted(p for p in OUT.rglob('*') if p.is_file()
               and not {'.build', '__pycache__'} & set(p.relative_to(OUT).parts)
               and p not in (package, manifest) and p.suffix != '.pyc')
pdfs = [p for p in files if p.suffix == '.pdf']
pptx = [p for p in files if p.suffix == '.pptx']
assert len(pdfs) == 14 and len(pptx) == 2
data = dict(versao='0.9.1', status='candidata documental; sem tag ou release',
            novos_experimentos=0, modelos_comparados=165, buscas_existentes=1650,
            pares_externos=3551, top10_observados=1640, pdfs=len(pdfs), pptx=len(pptx),
            verificacoes_independentes=218, verificacoes_gerador=413, testes_metricas=9,
            arquivos=[dict(path=p.relative_to(OUT).as_posix(), bytes=p.stat().st_size,
                           sha256=sha(p)) for p in files],
            nota='O manifesto não inclui seu próprio hash. Dados e modelos originais não são duplicados no ZIP; os caminhos e hashes constam nas evidências de origem.')
manifest.write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
with ZipFile(package, 'w', compression=ZIP_DEFLATED, compresslevel=6) as z:
    for p in files+[manifest]:
        z.write(p, arcname='comparativo_com_esm2/'+p.relative_to(OUT).as_posix())
with ZipFile(package) as z:
    assert z.testzip() is None
    assert len(z.namelist()) == len(files)+1
print(json.dumps(dict(pacote=str(package), arquivos=len(files)+1,
                      bytes=package.stat().st_size, sha256=sha(package)), indent=2))
