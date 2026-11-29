$ErrorActionPreference = 'Stop'

$pythonLauncher = Get-Command py -ErrorAction SilentlyContinue
if ($pythonLauncher) {
    $pythonCommand = $pythonLauncher.Source
    $pythonArguments = @('-3')
} else {
    $pythonExecutable = Get-Command python -ErrorAction SilentlyContinue
    if (-not $pythonExecutable -or $pythonExecutable.Source -like '*WindowsApps*') {
        throw 'Python 3 não encontrado. Instale Python 3.10 ou superior e execute este script novamente.'
    }
    $pythonCommand = $pythonExecutable.Source
    $pythonArguments = @()
}

$venvPython = Join-Path $PSScriptRoot '.venv-build\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $venvPython)) {
    & $pythonCommand @pythonArguments -m venv (Join-Path $PSScriptRoot '.venv-build')
    if ($LASTEXITCODE -ne 0) { throw 'Não foi possível criar o ambiente Python de build.' }
}

& $venvPython -m pip install -r (Join-Path $PSScriptRoot 'requirements.txt')
if ($LASTEXITCODE -ne 0) { throw 'Falha ao instalar as dependências de build.' }

$appName = 'Sistema de Gestão Corporativo'
Push-Location $PSScriptRoot
try {
    & $venvPython -m PyInstaller --noconfirm --clean --onefile --windowed `
        --collect-all flask --add-data 'templates;templates' --add-data 'static;static' `
        --name $appName '.\main.py'
    if ($LASTEXITCODE -ne 0) { throw 'O PyInstaller não conseguiu gerar o executável.' }
} finally {
    Pop-Location
}

Write-Host "Executável atualizado: $(Join-Path $PSScriptRoot "dist\$appName.exe")"
