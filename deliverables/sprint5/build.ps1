$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    $TectonicCommand = Get-Command tectonic -ErrorAction SilentlyContinue
    $PortableCompiler = Join-Path $PSScriptRoot '../../.validation/sprint5-tools/tectonic.exe'
    $Compiler = $null
    if ($TectonicCommand) { $Compiler = $TectonicCommand.Source }
    elseif (Test-Path -LiteralPath $PortableCompiler) { $Compiler = (Resolve-Path -LiteralPath $PortableCompiler).Path }
    if ($Compiler) {
        & $Compiler main.tex
        if ($LASTEXITCODE -ne 0) { throw 'Tectonic a échoué.' }
    } elseif (Get-Command latexmk -ErrorAction SilentlyContinue) {
        latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex
        if ($LASTEXITCODE -ne 0) { throw 'latexmk a échoué.' }
    } elseif (Get-Command pdflatex -ErrorAction SilentlyContinue) {
        pdflatex -interaction=nonstopmode -halt-on-error main.tex
        if ($LASTEXITCODE -ne 0) { throw 'Première compilation échouée.' }
        pdflatex -interaction=nonstopmode -halt-on-error main.tex
        if ($LASTEXITCODE -ne 0) { throw 'Seconde compilation échouée.' }
    } else {
        throw 'Installer Tectonic, TeX Live ou MiKTeX, ou ouvrir le dossier dans Overleaf.'
    }
} finally {
    Pop-Location
}
