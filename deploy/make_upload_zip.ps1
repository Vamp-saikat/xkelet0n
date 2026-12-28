# =====================================================================
#  Run on your Windows PC (PowerShell), from the project folder:
#      powershell -ExecutionPolicy Bypass -File deploy\make_upload_zip.ps1
#  → creates xkelet0n_upload.zip one folder up, ready to send to the server.
#
#  First launch (default): includes your database and photos, so the live site
#  starts with everything you have locally (photos, trips, your admin login).
#
#  Later code updates:  add  -CodeOnly  so your live database and photos are
#  left alone:
#      powershell -ExecutionPolicy Bypass -File deploy\make_upload_zip.ps1 -CodeOnly
#
#  Always left out: venv/.venv (rebuilt on the server), __pycache__, instance\secret_key
# =====================================================================
param([switch]$CodeOnly)

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem

$project = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$out = Join-Path (Split-Path -Parent $project) "xkelet0n_upload.zip"

$skipDirs = @("venv", ".venv", "__pycache__", ".git", ".vscode")
if ($CodeOnly) { $skipDirs += @("instance", "uploads") }

Write-Host "Packing $project ..."
if (Test-Path $out) { Remove-Item $out }
$zip = [System.IO.Compression.ZipFile]::Open($out, [System.IO.Compression.ZipArchiveMode]::Create)
$count = 0
try {
    Get-ChildItem -Path $project -Recurse -File | ForEach-Object {
        $rel = $_.FullName.Substring($project.Length).TrimStart('\', '/')
        $parts = $rel -split '[\\/]'
        $skip = ($parts | Where-Object { $skipDirs -contains $_ }) -or
                ($rel -replace '\\', '/') -eq "instance/secret_key" -or
                $_.Extension -eq ".pyc"
        if (-not $skip) {
            # forward slashes so Linux unzips the folders correctly
            $entry = "xkelet0n/" + ($rel -replace '\\', '/')
            [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, $_.FullName, $entry) | Out-Null
            $count++
        }
    }
} finally {
    $zip.Dispose()
}
$sizeMB = [math]::Round((Get-Item $out).Length / 1MB, 1)
Write-Host "Created $out ($count files, $sizeMB MB)"
if ($CodeOnly) { Write-Host "(code only - your live database and photos will not be replaced)" }
