import fs from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL,fileURLToPath} from 'node:url';
process.env.RUNTIME_NODE_MODULES='C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1105-1297-0_26.1105.1297.0_x64__3k8sg7r9htsxt/dependencies/node/node_modules';
const ROOT=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../../..');
const OUT=path.join(ROOT,'analises/apresentacao_baseline');
const SKILL='C:/Users/amaur/.codex/plugins/cache/openai-primary-runtime/presentations/26.1105.12137/skills/presentations';
const {finalizePresentation}=await import(pathToFileURL(path.join(SKILL,'container_tools/artifact_tool_utils.mjs')).href);
const revision=process.env.DECK_REVISION||'r6';
const validated=path.join(OUT,'.build/validated-'+revision);
await fs.mkdir(validated,{recursive:true});
for(const [stem,candidate,count,tables,charts] of [
 ['apresentacao_baseline','normalized_main.pptx',20,[5,6,7,8,9,10,11,12,13,15,16,18],[6,11,14]],
 ['apoio_resultados_completos',process.env.ONLY_SUPPORT==='1'?'reflowed_support_final.pptx':'normalized_support.pptx',16,Array.from({length:16},(_,i)=>i+1),[]]
]){
 if(process.env.ONLY_SUPPORT==='1'&&stem==='apresentacao_baseline')continue;
 const finalPath=path.join(validated,stem+'.pptx');
 const r=await finalizePresentation({workspaceDir:ROOT,candidatePath:path.join(OUT,'.build',candidate),finalPath,
  explicitTotalSlideCount:count,requiredNativeTableOwnerSlides:tables,requiredNativeChartOwnerSlides:charts,
  nativeChartTargetApplication:'powerpoint',materializeLiteralChartWorkbooks:true,
  pythonExecutable:'C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1105-1297-0_26.1105.1297.0_x64__3k8sg7r9htsxt/dependencies/python/python.exe',
  integrityValidatorPath:path.join(SKILL,'container_tools/inspect_presentation_package_integrity.py'),
  layoutValidatorPath:path.join(SKILL,'container_tools/inspect_presentation_layout_geometry.py'),
  layoutArgs:['--expected-slide-size-emu','15240000,8572500','--validate-bullet-geometry','--validate-heading-fit',...tables.flatMap(i=>['--require-native-table-slide',String(i)])],
  fontPolicy:{basis:'design',families:['Arial']},verifyArtifactToolImport:true,
  receiptPath:path.join(ROOT,`analises/.apresentacao_baseline_qa/${stem}-${revision}.validation.json`)});
 await fs.copyFile(finalPath,path.join(OUT,stem+'.pptx'));
 console.log(stem,r.finalSha256,JSON.stringify(r.presentationLayout.warnings));
}
