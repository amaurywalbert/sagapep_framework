$ErrorActionPreference = 'Stop'
$repositoryRoot = (Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
$artifactFolder = Join-Path $repositoryRoot 'analises/predicao_vs_otimizacao'
$previousTools = Join-Path $artifactFolder '..\figuras_tabelas_experimentos\.build'
$localTectonic = Join-Path $previousTools 'tools\tectonic\tectonic.exe'
Push-Location $artifactFolder
try {
    $compiler = Get-Command tectonic -ErrorAction SilentlyContinue
    if ($compiler -or (Test-Path -LiteralPath $localTectonic)) {
        $executable = if ($compiler) { $compiler.Source } else { $localTectonic }
        $env:TECTONIC_CACHE_DIR = Join-Path $previousTools 'tectonic_cache'
        & $executable -X compile --untrusted --keep-logs --outdir .build predicao_vs_otimizacao.tex
        if ($LASTEXITCODE -ne 0) { throw 'Falha na compilação LaTeX.' }
    } else {
        $compiler = Get-Command xelatex -ErrorAction SilentlyContinue
        if (-not $compiler) { $compiler = Get-Command pdflatex -ErrorAction SilentlyContinue }
        if (-not $compiler) { throw 'Disponibilize tectonic, xelatex ou pdflatex. Este script não instala dependências.' }
        1..2 | ForEach-Object {
            & $compiler.Source -interaction=nonstopmode -halt-on-error -output-directory=.build predicao_vs_otimizacao.tex
            if ($LASTEXITCODE -ne 0) { throw 'Falha na compilação LaTeX.' }
        }
    }
    Copy-Item -LiteralPath .build/predicao_vs_otimizacao.pdf -Destination predicao_vs_otimizacao.pdf
} finally { Pop-Location }
