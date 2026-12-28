# =====================================================================
#  Download a full backup of the live site to your PC (do this weekly).
#  Run in PowerShell from the project folder:
#      powershell -ExecutionPolicy Bypass -File deploy\backup_from_server.ps1 -Server 123.45.67.89
#
#  Saves into  ..\xkelet0n_backups\<date>\ :
#    - xkelet0n.db   (accounts, photo details, trips — taken safely while the site runs)
#    - uploads\      (all the resized photos)
# =====================================================================
param(
    [Parameter(Mandatory = $true)][string]$Server,   # ✏️ your server's IP address or domain
    [string]$User = "deploy"
)
$ErrorActionPreference = "Stop"
$project = Split-Path -Parent $PSScriptRoot
$dest = Join-Path (Split-Path -Parent $project) ("xkelet0n_backups\" + (Get-Date -Format "yyyy-MM-dd_HHmm"))
New-Item -ItemType Directory -Path $dest -Force | Out-Null

Write-Host "Making a fresh database copy on the server..."
ssh "$User@$Server" "sqlite3 ~/xkelet0n/instance/xkelet0n.db `".backup '/tmp/xkelet0n_download.db'`""
scp "${User}@${Server}:/tmp/xkelet0n_download.db" (Join-Path $dest "xkelet0n.db")
ssh "$User@$Server" "rm -f /tmp/xkelet0n_download.db"

Write-Host "Downloading photos (the first time takes a while)..."
scp -r "${User}@${Server}:~/xkelet0n/static/uploads" $dest

Write-Host "Backup saved to $dest"
