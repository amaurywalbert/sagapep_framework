$ErrorActionPreference = 'Stop'
$repositoryRoot=(Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
$deckRoot=Join-Path $repositoryRoot 'analises/apresentacao_baseline'
$officeApp = New-Object -ComObject PowerPoint.Application
$priorPresentations = $officeApp.Presentations.Count
try {
    foreach ($stem in @('apresentacao_baseline', 'apoio_resultados_completos')) {
        $inputFile = Join-Path $deckRoot ($stem + '.pptx')
        $renderDir = Join-Path $deckRoot ('.build\powerpoint\' + $stem)
        New-Item -ItemType Directory -Force -Path $renderDir | Out-Null
        $deck = $officeApp.Presentations.Open($inputFile, -1, 0, 0)
        try {
            for ($slideNumber = 1; ($env:PDF_ONLY -ne '1') -and ($slideNumber -le $deck.Slides.Count); $slideNumber++) {
                $pngPath = Join-Path $renderDir ('slide-{0:D2}.png' -f $slideNumber)
                $deck.Slides.Item($slideNumber).Export($pngPath, 'PNG', 1600, 900)
            }
            if ($stem -eq 'apresentacao_baseline') {
                $pdfPath = Join-Path $deckRoot 'apresentacao_baseline.pdf'
                $deck.SaveAs($pdfPath, 32)
            } else {
                $pdfPath = Join-Path $renderDir 'apoio.pdf'
                $deck.SaveAs($pdfPath, 32)
            }
            Write-Output ($stem + ': ' + $deck.Slides.Count + ' slides exportados pelo PowerPoint.')
        } finally {
            $deck.Close()
            [void][Runtime.InteropServices.Marshal]::ReleaseComObject($deck)
        }
    }
} finally {
    if ($priorPresentations -eq 0) { $officeApp.Quit() }
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($officeApp)
}
