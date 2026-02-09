#!/usr/bin/env pwsh
# AXIOM Urban - Development Environment Setup Script
# This script creates isolated Python virtual environments and installs all dependencies

param(
    [switch]$SkipBackend,
    [switch]$SkipPhysics,
    [switch]$SkipFrontend,
    [switch]$Force
)

$ErrorActionPreference = "Stop"

# Refresh PATH to include newly installed Python
$env:Path = [System.Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path","User")

# Colors for output
function Write-Success { param([string]$Message) Write-Host $Message -ForegroundColor Green }
function Write-Info { param([string]$Message) Write-Host $Message -ForegroundColor Cyan }
function Write-Warn { param([string]$Message) Write-Host $Message -ForegroundColor Yellow }
function Write-Err { param([string]$Message) Write-Host $Message -ForegroundColor Red }

# Banner
Write-Host ""
Write-Host "=======================================================" -ForegroundColor Cyan
Write-Host "    AXIOM Urban - Development Environment Setup        " -ForegroundColor Cyan
Write-Host "=======================================================" -ForegroundColor Cyan
Write-Host ""

# Get repository root
$REPO_ROOT = $PSScriptRoot
Set-Location $REPO_ROOT

Write-Info "Repository: $REPO_ROOT"
Write-Host ""

# Check prerequisites
Write-Info "Checking prerequisites..."

# Check Python
$pythonCmd = Get-Command python -ErrorAction SilentlyContinue
if ($pythonCmd) {
    $pythonVersion = python --version 2>&1
    Write-Success "[OK] $pythonVersion found"
} else {
    Write-Err "[ERROR] Python not found. Please install Python 3.10 or higher."
    exit 1
}

# Check Node.js
if (-not $SkipFrontend) {
    $nodeCmd = Get-Command node -ErrorAction SilentlyContinue
    if ($nodeCmd) {
        $nodeVersion = node --version 2>&1
        Write-Success "[OK] Node.js $nodeVersion found"
    } else {
        Write-Err "[ERROR] Node.js not found. Please install Node.js 18 or higher."
        exit 1
    }

    $npmCmd = Get-Command npm -ErrorAction SilentlyContinue
    if ($npmCmd) {
        $npmVersion = npm --version 2>&1
        Write-Success "[OK] npm $npmVersion found"
    } else {
        Write-Err "[ERROR] npm not found."
        exit 1
    }
}

Write-Host ""

# ============================================================================
# Backend Python Environment
# ============================================================================
if (-not $SkipBackend) {
    Write-Info "Setting up Backend Python environment..."
    
    $backendVenv = Join-Path $REPO_ROOT ".venv-backend"
    
    if (Test-Path $backendVenv) {
        if ($Force) {
            Write-Warn "Removing existing backend environment..."
            Remove-Item -Recurse -Force $backendVenv
        } else {
            Write-Warn "Backend environment already exists. Use -Force to recreate."
            Write-Info "Skipping backend environment creation."
        }
    }
    
    if (-not (Test-Path $backendVenv)) {
        Write-Info "  Creating virtual environment..."
        python -m venv $backendVenv
        Write-Success "  [OK] Virtual environment created"
        
        # Activate and install dependencies
        $activateScript = Join-Path $backendVenv "Scripts\Activate.ps1"
        Write-Info "  Installing dependencies (this may take a few minutes)..."
        
        & $activateScript
        python -m pip install --upgrade pip setuptools wheel --quiet
        
        # Install backend dependencies
        $backendReqs = Join-Path $REPO_ROOT "backend\requirements.txt"
        $backendDevReqs = Join-Path $REPO_ROOT "backend\requirements-dev.txt"
        
        if (Test-Path $backendReqs) {
            Write-Info "  Installing backend requirements..."
            pip install -r $backendReqs
            Write-Success "  [OK] Backend dependencies installed"
        }
        
        if (Test-Path $backendDevReqs) {
            Write-Info "  Installing dev requirements..."
            pip install -r $backendDevReqs
            Write-Success "  [OK] Backend dev dependencies installed"
        }
        
        deactivate
    }
    
    Write-Host ""
}

# ============================================================================
# Physics Python Environment
# ============================================================================
if (-not $SkipPhysics) {
    Write-Info "Setting up Physics Python environment..."
    
    $physicsVenv = Join-Path $REPO_ROOT ".venv-physics"
    
    if (Test-Path $physicsVenv) {
        if ($Force) {
            Write-Warn "Removing existing physics environment..."
            Remove-Item -Recurse -Force $physicsVenv
        } else {
            Write-Warn "Physics environment already exists. Use -Force to recreate."
            Write-Info "Skipping physics environment creation."
        }
    }
    
    if (-not (Test-Path $physicsVenv)) {
        Write-Info "  Creating virtual environment..."
        python -m venv $physicsVenv
        Write-Success "  [OK] Virtual environment created"
        
        # Activate and install dependencies
        $activateScript = Join-Path $physicsVenv "Scripts\Activate.ps1"
        Write-Info "  Installing dependencies (this may take a few minutes)..."
        
        & $activateScript
        python -m pip install --upgrade pip setuptools wheel --quiet
        
        # Install physics dependencies
        $physicsReqs = Join-Path $REPO_ROOT "physics\requirements.txt"
        
        if (Test-Path $physicsReqs) {
            Write-Info "  Installing physics requirements..."
            pip install -r $physicsReqs
            Write-Success "  [OK] Physics dependencies installed"
        }
        
        deactivate
    }
    
    Write-Host ""
}

# ============================================================================
# Frontend Node.js Environment
# ============================================================================
if (-not $SkipFrontend) {
    Write-Info "Setting up Frontend Node.js environment..."
    
    $frontendDir = Join-Path $REPO_ROOT "frontend"
    $nodeModules = Join-Path $frontendDir "node_modules"
    
    if (Test-Path $nodeModules) {
        if ($Force) {
            Write-Warn "Removing existing node_modules..."
            Remove-Item -Recurse -Force $nodeModules
        } else {
            Write-Warn "node_modules already exists. Use -Force to reinstall."
            Write-Info "Skipping frontend dependencies installation."
        }
    }
    
    if (-not (Test-Path $nodeModules)) {
        Set-Location $frontendDir
        Write-Info "  Installing npm dependencies..."
        npm install --silent
        Write-Success "  [OK] Frontend dependencies installed"
        Set-Location $REPO_ROOT
    }
    
    Write-Host ""
}

# ============================================================================
# Create .env file if missing
# ============================================================================
Write-Info "Checking .env file..."

$envFile = Join-Path $REPO_ROOT ".env"
$envExample = Join-Path $REPO_ROOT ".env.example"

if (-not (Test-Path $envFile)) {
    if (Test-Path $envExample) {
        Copy-Item $envExample $envFile
        Write-Success "  [OK] .env file created from .env.example"
        Write-Warn "  Please update .env with your API keys and configuration"
    }
} else {
    Write-Info "  .env file already exists"
}

Write-Host ""

# ============================================================================
# Summary
# ============================================================================
Write-Host "=======================================================" -ForegroundColor Green
Write-Host "              Setup Complete!                          " -ForegroundColor Green
Write-Host "=======================================================" -ForegroundColor Green
Write-Host ""

Write-Info "Environments created:"
if (-not $SkipBackend) {
    Write-Success "  [OK] Backend:  .venv-backend\"
}
if (-not $SkipPhysics) {
    Write-Success "  [OK] Physics:  .venv-physics\"
}
if (-not $SkipFrontend) {
    Write-Success "  [OK] Frontend: frontend\node_modules\"
}

Write-Host ""
Write-Info "Next steps:"
Write-Host "  1. Activate the environment:"
Write-Host "     .\.venv-backend\Scripts\Activate.ps1" -ForegroundColor Yellow
Write-Host ""
Write-Host "  2. Start developing!"
Write-Host "     cd backend"
Write-Host "     uvicorn app.main:app --reload"
Write-Host ""
Write-Info "For more information, see DEV_ENVIRONMENT_SETUP.md"
Write-Host ""
