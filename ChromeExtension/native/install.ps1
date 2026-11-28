# Registers the native messaging host for Chrome and Edge on Windows.
# Usage: powershell -ExecutionPolicy Bypass -File native\install.ps1 -ExtensionId <id>
param([Parameter(Mandatory = $true)][string]$ExtensionId)

$Name = "com.playground.ytdlp_bridge"
$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
$ManifestPath = Join-Path $Here "$Name.json"

$manifest = [ordered]@{
    name            = $Name
    description     = "yt-dlp bridge for the YT Downloader extension"
    path            = (Join-Path $Here "host.bat")
    type            = "stdio"
    allowed_origins = @("chrome-extension://$ExtensionId/")
}
$manifest | ConvertTo-Json | Set-Content -Path $ManifestPath -Encoding ASCII

foreach ($root in @("HKCU:\Software\Google\Chrome\NativeMessagingHosts",
                    "HKCU:\Software\Microsoft\Edge\NativeMessagingHosts")) {
    $key = Join-Path $root $Name
    New-Item -Path $key -Force | Out-Null
    Set-ItemProperty -Path $key -Name "(default)" -Value $ManifestPath
    Write-Host "Registered: $key"
}

if (-not (Get-Command python -ErrorAction SilentlyContinue)) { Write-Warning "Python not found on PATH (host.bat needs it)." }
if (-not (Get-Command yt-dlp -ErrorAction SilentlyContinue)) { Write-Warning "yt-dlp not found on PATH. Install: winget install yt-dlp.yt-dlp (and Gyan.FFmpeg)." }
