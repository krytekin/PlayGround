@echo off
title YT Downloader helper setup
echo Installing the YT Downloader helper...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$t=[IO.File]::ReadAllText('%~f0'); $i=$t.IndexOf('#'+'#PS-BEGIN'); Invoke-Expression $t.Substring($i)"
echo.
pause
exit /b
##PS-BEGIN
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
try {
    $ExtId = '@@EXT_ID@@'
    $Name  = 'com.playground.ytdlp_bridge'
    $Dir   = Join-Path $env:LOCALAPPDATA 'YtDlpBridge'
    New-Item -ItemType Directory -Force -Path $Dir | Out-Null

    Write-Host '[1/5] Writing helper...'
    [IO.File]::WriteAllBytes((Join-Path $Dir 'host.py'), [Convert]::FromBase64String('@@HOST_B64@@'))
    $launcher = @'
@echo off
where py >nul 2>nul && goto usepy
if exist "%LOCALAPPDATA%\Programs\Python\Launcher\py.exe" goto uselocalpy
python "%~dp0host.py"
exit /b
:usepy
py -3 "%~dp0host.py"
exit /b
:uselocalpy
"%LOCALAPPDATA%\Programs\Python\Launcher\py.exe" -3 "%~dp0host.py"
exit /b
'@
    Set-Content -Path (Join-Path $Dir 'host.bat') -Value $launcher -Encoding ASCII

    Write-Host '[2/5] Checking Python...'
    $localPy = Join-Path $env:LOCALAPPDATA 'Programs\Python\Launcher\py.exe'
    if (-not ((Get-Command py -ErrorAction SilentlyContinue) -or (Test-Path $localPy))) {
        Write-Host '      Installing Python via winget...'
        winget install -e --id Python.Python.3.12 --silent --accept-package-agreements --accept-source-agreements
    }

    Write-Host '[3/5] Checking yt-dlp...'
    $ytdlp = Join-Path $Dir 'yt-dlp.exe'
    if (-not (Test-Path $ytdlp)) {
        Invoke-WebRequest 'https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe' -OutFile $ytdlp -UseBasicParsing
    }

    Write-Host '[4/5] Checking ffmpeg (needed to merge video+audio and for mp3)...'
    if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) {
        try {
            winget install -e --id Gyan.FFmpeg --silent --accept-package-agreements --accept-source-agreements
        } catch {
            Write-Warning 'Could not install ffmpeg automatically. Install it later with: winget install Gyan.FFmpeg'
        }
    }

    Write-Host '[5/5] Registering with Chrome, Edge and Opera...'
    $manifestPath = Join-Path $Dir "$Name.json"
    [ordered]@{
        name            = $Name
        description     = 'yt-dlp bridge for the YT Downloader extension'
        path            = (Join-Path $Dir 'host.bat')
        type            = 'stdio'
        allowed_origins = @("chrome-extension://$ExtId/")
    } | ConvertTo-Json | Set-Content -Path $manifestPath -Encoding ASCII
    # Chrome and Edge are well documented. Chromium-based Opera reads one of the other two keys (unverified which).
    $roots = @('HKCU:\Software\Google\Chrome\NativeMessagingHosts', 'HKCU:\Software\Microsoft\Edge\NativeMessagingHosts',
               'HKCU:\Software\Chromium\NativeMessagingHosts', 'HKCU:\Software\Opera Software\NativeMessagingHosts')
    foreach ($root in $roots) {
        $key = Join-Path $root $Name
        New-Item -Path $key -Force | Out-Null
        Set-ItemProperty -Path $key -Name '(default)' -Value $manifestPath
    }

    Write-Host ''
    Write-Host 'Done. Go back to the extension setup tab - it will detect the helper automatically.'
    Write-Host 'If Python was just installed and the tab still says "not installed", restart Chrome.'
} catch {
    Write-Host ''
    Write-Host "Setup failed: $($_.Exception.Message)" -ForegroundColor Red
}
