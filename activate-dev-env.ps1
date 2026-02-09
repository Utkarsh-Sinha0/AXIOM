#!/usr/bin/env pwsh
# AXIOM Urban - Activate Development Environment
# This script activates the backend Python virtual environment

$ErrorActionPreference = "Stop"

# Get repository root
$REPO_ROOT = $PSScriptRoot
$backendVenv = Join-Path $REPO_ROOT ".venv-backend"
$activateScript = Join-Path $backendVenv "Scripts\Activate.ps1"

# Check if environment exists
if (-not (Test-Path $activateScript)) {
    Write-Host "❌ Backend environment not found!" -ForegroundColor Red
    Write-Host ""
    Write-Host "Please run setup first:" -ForegroundColor Yellow
    Write-Host "  .\setup-dev-env.ps1" -ForegroundColor Cyan
    Write-Host ""
    exit 1
}

# Banner
Write-Host ""
Write-Host "╔════════════════════════════════════════════════════════════╗" -ForegroundColor Cyan
Write-Host "║         AXIOM Urban - Development Environment             ║" -ForegroundColor Cyan
Write-Host "╚════════════════════════════════════════════════════════════╝" -ForegroundColor Cyan
Write-Host ""

# Activate the environment
Write-Host "🐍 Activating backend environment..." -ForegroundColor Cyan
& $activateScript

# Display environment info
Write-Host ""
Write-Host "✅ Environment activated!" -ForegroundColor Green
Write-Host ""
Write-Host "📍 Python: " -NoNewline -ForegroundColor Cyan
python --version
Write-Host "📍 Location: $backendVenv" -ForegroundColor Cyan
Write-Host ""

# Display helpful commands
Write-Host "🚀 Quick Commands:" -ForegroundColor Yellow
Write-Host ""
Write-Host "  Backend Development:" -ForegroundColor Cyan
Write-Host "    cd backend"
Write-Host "    uvicorn app.main:app --reload"
Write-Host ""
Write-Host "  Run Backend Tests:" -ForegroundColor Cyan
Write-Host "    cd backend"
Write-Host "    pytest tests/ -v"
Write-Host ""
Write-Host "  Physics Service:" -ForegroundColor Cyan
Write-Host "    cd physics"
Write-Host "    python -m app.server"
Write-Host ""
Write-Host "  Frontend Development:" -ForegroundColor Cyan
Write-Host "    cd frontend"
Write-Host "    npm run dev"
Write-Host ""
Write-Host "  Docker Compose (All Services):" -ForegroundColor Cyan
Write-Host "    docker-compose up -d"
Write-Host ""
Write-Host "  Deactivate Environment:" -ForegroundColor Cyan
Write-Host "    deactivate"
Write-Host ""
Write-Host "💡 Tip: Your IDE should automatically use this environment" -ForegroundColor Yellow
Write-Host ""
