# Run the ops job worker on the host (needs the local `claude` and `codex` logins for scripts/images, and Chrome for
# the publish jobs). Stops the Docker worker first so only one worker picks up jobs. The worker exits with code 3 when
# ops/worker.py is updated (between jobs); this loop then relaunches it with the new code.
#   powershell -ExecutionPolicy Bypass -File D:\Project\vdio-generator\ops\start-worker.ps1          # in a window
#   ... start-worker.ps1 -Log    # hidden mode used by the Task Scheduler task "tonteesong-worker" (ops/install-worker-task.ps1):
#                                # all output goes to .ops\logs\worker-host.log
param([switch]$Log)
Set-Location (Split-Path $PSScriptRoot -Parent)
$logFile = Join-Path (Get-Location) ".ops\logs\worker-host.log"
New-Item -ItemType Directory -Force (Split-Path $logFile) | Out-Null
function Say($text) {
    $line = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $text"
    if ($Log) { Add-Content -Path $logFile -Value $line -Encoding utf8 } else { Write-Host $line }
}
# docker prints progress on stderr; Windows PowerShell 5.1 turns that into an error record, so run it via cmd
cmd /c "docker compose stop worker >nul 2>&1"
Say "Docker worker stopped. Host worker starting."
$env:PYTHONIOENCODING = "utf-8"
# exit 3 = code updated -> relaunch now; 0 = stopped on purpose; anything else = crash (e.g. it reloaded a
# half-edited worker.py with a syntax error, 2026-12-12) -> wait 30s and relaunch, so 06:00 never finds no worker
while ($true) {
    if ($Log) {
        cmd /c ".venv\Scripts\python.exe -u ops\worker.py >> `"$logFile`" 2>&1"
    } else {
        & .\.venv\Scripts\python.exe ops\worker.py
    }
    $code = $LASTEXITCODE
    if ($code -eq 3) { Say "Reloading worker (code updated)..."; continue }
    if ($code -eq 0) { Say "Worker stopped (exit 0)."; break }
    Say "Worker crashed (exit $code) - relaunching in 30s."
    Start-Sleep -Seconds 30
}
exit $code
