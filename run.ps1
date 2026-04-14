# SCORPIO: ejecutar SIEMPRE desde la carpeta del proyecto (junto a requirements.txt y app\).
# No uses la carpeta .cursor\projects\... para arrancar el servidor: ahi no esta el codigo.

Set-Location $PSScriptRoot

if (-not (Test-Path ".\requirements.txt") -or -not (Test-Path ".\app\main.py")) {
    Write-Host ""
    Write-Host "ERROR: Esta carpeta no es el proyecto SCORPIO." -ForegroundColor Red
    Write-Host "Abre PowerShell en la carpeta donde ves las carpetas 'app' y 'frontend', por ejemplo:" -ForegroundColor Yellow
    Write-Host "  cd C:\Users\ferna\Downloads\scorpio_backend_fastAPI-main" -ForegroundColor Cyan
    Write-Host "  .\run.ps1" -ForegroundColor Cyan
    Write-Host ""
    exit 1
}

python -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

function Test-PortHasListener([int]$Port, [int]$TimeoutMs = 500) {
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $iar = $client.BeginConnect("127.0.0.1", $Port, $null, $null)
        if (-not $iar.AsyncWaitHandle.WaitOne($TimeoutMs, $false)) {
            return $false
        }
        $client.EndConnect($iar)
        return $true
    } catch {
        return $false
    } finally {
        try { $client.Close() } catch { }
    }
}

$port = 8765
while ($port -le 8800) {
    if (-not (Test-PortHasListener $port)) { break }
    $port++
}

if ($port -gt 8800) {
    Write-Host "No se encontro un puerto libre entre 8765 y 8800." -ForegroundColor Red
    Write-Host "Cierra otras ventanas de uvicorn/Python o reinicia y vuelve a intentar." -ForegroundColor Yellow
    exit 1
}

if ($port -ne 8765) {
    Write-Host "El puerto 8765 estaba ocupado (otro SCORPIO o programa). Usando puerto $port." -ForegroundColor Yellow
}

$url = "http://127.0.0.1:$port"
Write-Host ""
Write-Host "SCORPIO -> $url   (API: $url/docs)" -ForegroundColor Green
Write-Host ""

Start-Process $url
python -m uvicorn app.main:app --host 127.0.0.1 --port $port
