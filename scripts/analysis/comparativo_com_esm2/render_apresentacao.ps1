$ErrorActionPreference='Stop'
$repositoryRoot=(Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
$root=Join-Path $repositoryRoot 'analises/comparativo_com_esm2'
$officeApp=New-Object -ComObject PowerPoint.Application
$priorPresentations=$officeApp.Presentations.Count
try {
    foreach($stem in @('apresentacao_esm2','apoio_rankings')){
        $inputFile=Join-Path $root ('apresentacao\'+$stem+'.pptx')
        $renderDir=Join-Path $root ('.build\powerpoint\'+$stem)
        New-Item -ItemType Directory -Force -Path $renderDir | Out-Null
        $deck=$officeApp.Presentations.Open($inputFile,-1,0,0)
        try {
            for($n=1;$n -le $deck.Slides.Count;$n++){
                $deck.Slides.Item($n).Export((Join-Path $renderDir ('slide-{0:D2}.png' -f $n)),'PNG',1600,900)
            }
            $deck.SaveAs((Join-Path $root ('apresentacao\'+$stem+'.pdf')),32)
            Write-Output ($stem+': '+$deck.Slides.Count+' slides exportados pelo PowerPoint.')
        }finally{$deck.Close();[void][Runtime.InteropServices.Marshal]::ReleaseComObject($deck)}
    }
}finally{
    if($priorPresentations -eq 0){$officeApp.Quit()}
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($officeApp)
}
