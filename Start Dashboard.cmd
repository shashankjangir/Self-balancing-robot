@echo off
setlocal DisableDelayedExpansion
pushd "%~dp0" || exit /b 1

if not exist ".venv\Scripts\python.exe" (
    echo Python environment missing. Set up the project's .venv from requirements.txt.
    popd
    pause
    exit /b 1
)
if not exist "dashboard\web\dist\index.html" (
    echo Dashboard build missing. Run npm --prefix dashboard/web run build.
    popd
    pause
    exit /b 1
)
set "DASHBOARD_PYTHON=%CD%\.venv\Scripts\python.exe"
set "DASHBOARD_PORT=8000"
set "DASHBOARD_HEALTH_URL=http://127.0.0.1:8000/"
set "DASHBOARD_URL=http://localhost:8000/"
if /i "%~1"=="sily" set "DASHBOARD_URL=%DASHBOARD_URL%?system=sily"
set "DASHBOARD_TITLE=<title>Balancing systems</title>"
set "DASHBOARD_ARGS=dashboard\server.py --port 8000 --no-browser"

powershell.exe -NoProfile -Command ^
    "$ErrorActionPreference = 'Stop';" ^
    "function Test-Dashboard { try { (Invoke-WebRequest -UseBasicParsing -Uri $env:DASHBOARD_HEALTH_URL -TimeoutSec 2).Content.Contains($env:DASHBOARD_TITLE) } catch { $false } };" ^
    "if (Test-Dashboard) { Start-Process $env:DASHBOARD_URL; exit 0 };" ^
    "$server = Start-Process -FilePath $env:DASHBOARD_PYTHON -ArgumentList $env:DASHBOARD_ARGS -NoNewWindow -PassThru;" ^
    "try {" ^
    "    $deadline = [DateTime]::UtcNow.AddSeconds(30);" ^
    "    do {" ^
    "        if ($server.HasExited) { throw ('Dashboard server stopped. Check the output above and make sure port ' + $env:DASHBOARD_PORT + ' is free.') };" ^
    "        if (Test-Dashboard) { Start-Process $env:DASHBOARD_URL; $server.WaitForExit(); exit $server.ExitCode };" ^
    "        Start-Sleep -Milliseconds 250;" ^
    "    } while ([DateTime]::UtcNow -lt $deadline);" ^
    "    throw 'The dashboard did not become ready within 30 seconds.';" ^
    "} finally { if (!$server.HasExited) { Stop-Process -Id $server.Id } }"

set "dashboard_exit=%ERRORLEVEL%"
popd
if not "%dashboard_exit%"=="0" pause
exit /b %dashboard_exit%
