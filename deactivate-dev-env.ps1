#!/usr/bin/env pwsh
# AXIOM Urban - Deactivate Development Environment

Write-Host ""
Write-Host "👋 Deactivating development environment..." -ForegroundColor Cyan

# Deactivate Python virtual environment
if (Get-Command deactivate -ErrorAction SilentlyContinue) {
    deactivate
    Write-Host "✅ Environment deactivated" -ForegroundColor Green
} else {
    Write-Host "⚠️  No active environment found" -ForegroundColor Yellow
}

Write-Host ""
