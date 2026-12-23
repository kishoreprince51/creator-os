$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$frontend = Join-Path $root "frontend"
$desktop = Join-Path $root "desktop"

Write-Host "Building frontend..."
Push-Location $frontend
npm run build
Pop-Location

Write-Host "Installing desktop build dependencies..."
Push-Location $desktop
npm install
Write-Host "Building Windows installer..."
npm run build:win
Pop-Location

Write-Host "Installer written to desktop/dist"
