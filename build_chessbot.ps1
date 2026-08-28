$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$PythonExe = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$StockfishExe = "C:\stockfish\stockfish.exe"
$TargetStylesDir = Join-Path $ProjectRoot "target_player_styles"
$EntryPoint = Join-Path $ProjectRoot "run_chessbot.py"
$DistExe = Join-Path $ProjectRoot "dist\ChessBot.exe"

Write-Host "Project root: $ProjectRoot"

if (-not (Test-Path -LiteralPath $PythonExe)) {
    throw "Python virtual environment was not found: $PythonExe"
}

if (-not (Test-Path -LiteralPath $EntryPoint)) {
    throw "Package entry point was not found: $EntryPoint"
}

if (-not (Test-Path -LiteralPath $StockfishExe)) {
    throw "Stockfish was not found: $StockfishExe"
}

if (-not (Test-Path -LiteralPath $TargetStylesDir)) {
    throw "Target player styles directory was not found: $TargetStylesDir"
}

Push-Location $ProjectRoot
try {
    Write-Host "Checking PyInstaller..."
    & $PythonExe -m PyInstaller --version | Out-Null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Installing PyInstaller..."
        & $PythonExe -m pip install pyinstaller
        if ($LASTEXITCODE -ne 0) {
            throw "Failed to install PyInstaller."
        }
    }

    Write-Host "Building ChessBot.exe..."
    & $PythonExe -m PyInstaller `
        --clean `
        --noconfirm `
        --onefile `
        --name ChessBot `
        --add-binary "$StockfishExe;." `
        --add-data "target_player_styles;target_player_styles" `
        run_chessbot.py

    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller build failed."
    }

    if (-not (Test-Path -LiteralPath $DistExe)) {
        throw "Build finished but output exe was not found: $DistExe"
    }

    $BuiltFile = Get-Item -LiteralPath $DistExe
    Write-Host ""
    Write-Host "Build complete:"
    Write-Host $BuiltFile.FullName
    Write-Host ("Size: {0:N1} MB" -f ($BuiltFile.Length / 1MB))
}
finally {
    Pop-Location
}
