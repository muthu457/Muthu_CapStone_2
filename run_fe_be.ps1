$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$pythonExe = "C:/Program Files/Python312/python.exe"

if (-not (Test-Path $pythonExe)) {
    throw "Python not found at: $pythonExe"
}

# Always restart: stop any active listeners on backend/frontend/MCP ports first.
$ports = @(8000, 8501, 9000)
foreach ($p in $ports) {
    $conns = Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue
    foreach ($c in $conns) {
        Stop-Process -Id $c.OwningProcess -Force -ErrorAction SilentlyContinue
    }
}
Start-Sleep -Seconds 1

Push-Location $projectRoot
try {
    # 1. MCP server (Flask on port 9000) – must start first so backend can reach it.
    Start-Process -FilePath $pythonExe `
        -ArgumentList @("mcp_server/server.py") `
        -WorkingDirectory $projectRoot | Out-Null

    Start-Sleep -Seconds 2   # give MCP a moment to bind

    # 2. FastAPI backend (port 8000)
    Start-Process -FilePath $pythonExe `
        -ArgumentList @("-m", "uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000") `
        -WorkingDirectory $projectRoot | Out-Null

    # 3. Streamlit frontend (port 8501)
    Start-Process -FilePath $pythonExe `
        -ArgumentList @("-m", "streamlit", "run", "ui_streamlit/Home.py", "--server.port", "8501") `
        -WorkingDirectory $projectRoot | Out-Null

    Write-Host ""
    Write-Host "All three services started:"
    Write-Host "  MCP server:  http://localhost:9000"
    Write-Host "  Backend API: http://localhost:8000"
    Write-Host "  Frontend:    http://localhost:8501"
}
finally {
    Pop-Location
}
