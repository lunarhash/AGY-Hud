# AGY-Hud One-Line Installer for Windows PowerShell
# Usage: irm https://raw.githubusercontent.com/lunarhash/AGY-Hud/main/install.ps1 | iex
$ErrorActionPreference = "Stop"

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Error "Python 3 is required on PATH."
    exit 1
}

$LocalBin = if ($MyInvocation.MyCommand.Path) {
    Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) "bin\agy-hud"
} else {
    ""
}

if ($LocalBin -and (Test-Path $LocalBin)) {
    python $LocalBin install
} else {
    $InstallDir = Join-Path $HOME ".gemini\antigravity-cli\agy-hud-src"
    $RepoUrl = "https://github.com/lunarhash/AGY-Hud.git"
    if (Test-Path (Join-Path $InstallDir ".git")) {
        git -C $InstallDir pull --ff-only
    } else {
        if (Test-Path $InstallDir) { Remove-Item -Recurse -Force $InstallDir }
        git clone --depth 1 $RepoUrl $InstallDir
    }
    python (Join-Path $InstallDir "bin\agy-hud") install
}
Write-Host ""
Write-Host "Tip: Ensure $HOME\.local\bin is in your User PATH to run 'agy-hud' and 'agy-worker' anywhere." -ForegroundColor Cyan
