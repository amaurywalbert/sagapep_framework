$ErrorActionPreference='Stop'
$repositoryRoot=(Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
$artifactFolder=Join-Path $repositoryRoot 'analises/comparativo_com_esm2'
$priorBuild=Join-Path $artifactFolder '..\figuras_tabelas_experimentos\.build'
$localCompiler=Join-Path $priorBuild 'tools\tectonic\tectonic.exe'
$compiler=Get-Command tectonic -ErrorAction SilentlyContinue
$executable=if($compiler){$compiler.Source}elseif(Test-Path -LiteralPath $localCompiler){$localCompiler}else{$null}
$env:TECTONIC_CACHE_DIR=Join-Path $priorBuild 'tectonic_cache'
foreach($relative in @('relatorio_comparativo_esm2.tex','tabelas_figuras_experimentos/resultados_experimentais.tex','predicao_vs_otimizacao/predicao_vs_otimizacao.tex')){
    $source=Join-Path $artifactFolder $relative
    $working=Split-Path $source
    $stem=[IO.Path]::GetFileNameWithoutExtension($source)
    Push-Location $working
    try {
        New-Item -ItemType Directory -Force -Path .build | Out-Null
        Set-Content -LiteralPath .build/.gitignore -Value '*'
        if($executable){
            & $executable -X compile --untrusted --keep-logs --outdir .build ([IO.Path]::GetFileName($source))
            if($LASTEXITCODE -ne 0){throw "Falha LaTeX: $relative"}
        }else{
            $tex=Get-Command xelatex -ErrorAction SilentlyContinue
            if(-not $tex){$tex=Get-Command pdflatex -ErrorAction SilentlyContinue}
            if(-not $tex){throw 'Disponibilize tectonic, xelatex ou pdflatex; este script não instala dependências.'}
            1..2 | ForEach-Object {
                & $tex.Source -interaction=nonstopmode -halt-on-error -output-directory=.build ([IO.Path]::GetFileName($source))
                if($LASTEXITCODE -ne 0){throw "Falha LaTeX: $relative"}
            }
        }
        Copy-Item -LiteralPath (Join-Path .build ($stem+'.pdf')) -Destination ($stem+'.pdf')
    }finally{Pop-Location}
}
