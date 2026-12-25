$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$frontendRoot = Join-Path $projectRoot "frontend"

$backend = Start-Process `
    -FilePath "python" `
    -ArgumentList @("-m", "uvicorn", "backend.main:app", "--reload", "--host", "127.0.0.1", "--port", "8000") `
    -WorkingDirectory $projectRoot `
    -WindowStyle Hidden `
    -PassThru

$npm = (Get-Command "npm.cmd" -ErrorAction Stop).Source
$frontend = Start-Process `
    -FilePath $npm `
    -ArgumentList @("run", "dev", "--", "--host", "127.0.0.1", "--port", "5173") `
    -WorkingDirectory $frontendRoot `
    -WindowStyle Hidden `
    -PassThru

Write-Host "Backend PID: $($backend.Id) at http://localhost:8000"
Write-Host "Frontend PID: $($frontend.Id) at http://localhost:5173"
