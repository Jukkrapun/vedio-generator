# Install (or update) the Task Scheduler task "tonteesong-worker": starts the host ops worker hidden at logon of the
# current user, restarts it up to 3 times if it dies, no time limit. No admin rights needed.
#   powershell -ExecutionPolicy Bypass -File D:\Project\vdio-generator\ops\install-worker-task.ps1           # install + start
#   powershell -ExecutionPolicy Bypass -File D:\Project\vdio-generator\ops\install-worker-task.ps1 -Remove   # uninstall
# Stop for now: Stop-ScheduledTask tonteesong-worker ; start again: Start-ScheduledTask tonteesong-worker
param([switch]$Remove)
$name = "tonteesong-worker"
if ($Remove) {
    Unregister-ScheduledTask -TaskName $name -Confirm:$false -ErrorAction SilentlyContinue
    Write-Host "Removed $name"
    return
}
$script = Join-Path $PSScriptRoot "start-worker.ps1"
$action = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$script`" -Log" `
    -WorkingDirectory (Split-Path $PSScriptRoot -Parent)
$trigger = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) `
    -MultipleInstances IgnoreNew -StartWhenAvailable
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings -Principal $principal `
    -Description "ตอนตีสอง ops worker (host): runs publish/production jobs. Log: .ops\logs\worker-host.log" -Force | Out-Null
Start-ScheduledTask -TaskName $name
Write-Host "Installed and started $name"
