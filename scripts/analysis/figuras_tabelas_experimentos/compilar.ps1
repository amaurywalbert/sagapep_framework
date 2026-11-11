$ErrorActionPreference = 'Stop'
$repositoryRoot = (Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
$artifactFolder = Join-Path $repositoryRoot 'analises/figuras_tabelas_experimentos'
$localTectonic = Join-Path $artifactFolder '.build\tools\tectonic\tectonic.exe'
Push-Location $artifactFolder
try {
    $compiler = Get-Command tectonic -ErrorAction SilentlyContinue
    if ($compiler -or (Test-Path -LiteralPath $localTectonic)) {
        $executable = if ($compiler) { $compiler.Source } else { $localTectonic }
        $env:TECTONIC_CACHE_DIR = Join-Path $artifactFolder '.build\tectonic_cache'
        & $executable -X compile --untrusted --keep-logs --outdir .build resultados_experimentais.tex
        if ($LASTEXITCODE -ne 0) { throw 'Falha na compilação LaTeX.' }
        Copy-Item -LiteralPath .build/resultados_experimentais.pdf -Destination resultados_experimentais.pdf
    } else {
        $compiler = Get-Command xelatex -ErrorAction SilentlyContinue
        if (-not $compiler) { $compiler = Get-Command pdflatex -ErrorAction SilentlyContinue }
        if (-not $compiler) { throw 'Instale ou disponibilize tectonic, xelatex ou pdflatex. Este script não instala dependências.' }
        1..2 | ForEach-Object {
            & $compiler.Source -interaction=nonstopmode -halt-on-error -output-directory=.build resultados_experimentais.tex
            if ($LASTEXITCODE -ne 0) { throw 'Falha na compilação LaTeX.' }
        }
        Copy-Item -LiteralPath .build/resultados_experimentais.pdf -Destination resultados_experimentais.pdf
    }
} finally { Pop-Location }
