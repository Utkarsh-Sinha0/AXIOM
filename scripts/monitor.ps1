# Axiom Urban - Monitoring Script (PowerShell)
# Usage:
#   .\monitor.ps1
#   .\monitor.ps1 -Watch
#   .\monitor.ps1 -Json
#   .\monitor.ps1 -Alert

param(
    [switch]$Watch,
    [switch]$Json,
    [switch]$Alert,
    [switch]$Full
)

$ErrorActionPreference = "Continue"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectDir = Split-Path -Parent $ScriptDir
$ComposeFile = Join-Path $ProjectDir "docker-compose.prod.yml"
$ComposeProfile = if ($env:COMPOSE_PROFILE) { $env:COMPOSE_PROFILE } else { "local-redis" }
if (-not (Test-Path $ComposeFile)) {
    $ComposeFile = Join-Path $ProjectDir "docker-compose.yml"
}
$ComposeArgs = @("--profile", $ComposeProfile, "-f", $ComposeFile)

$DiskWarnPercent = 80
$DiskCritPercent = 90

function Write-Header {
    Write-Host ""
    Write-Host "====================================================================" -ForegroundColor Cyan
    Write-Host " Axiom Urban Monitor - $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" -ForegroundColor Cyan
    Write-Host " Compose file: $ComposeFile" -ForegroundColor Cyan
    Write-Host "====================================================================" -ForegroundColor Cyan
    Write-Host ""
}

function Get-HealthEndpoint {
    $urls = @(
        "https://localhost/api/v1/health",
        "http://localhost/api/v1/health",
        "http://localhost:3080/api/v1/health",
        "http://localhost:8000/api/v1/health"
    )

    foreach ($url in $urls) {
        try {
            $raw = & curl.exe -kfsS --max-time 5 $url 2>$null
            if ($LASTEXITCODE -eq 0 -and $raw) {
                return $raw | ConvertFrom-Json
            }
        }
        catch {
            continue
        }
    }

    return @{ status = "unreachable"; checks = @{} }
}

function Show-HealthStatus {
    Write-Host "--- API Health ------------------------------------------------------" -ForegroundColor Blue
    $health = Get-HealthEndpoint

    $overall = $health.status
    $db = $health.checks.database.status
    $redis = $health.checks.redis.status
    $physics = $health.checks.physics_engine.status

    if (-not $db) { $db = "unknown" }
    if (-not $redis) { $redis = "unknown" }
    if (-not $physics) { $physics = "unknown" }

    $overallColor = if ($overall -eq "healthy") { "Green" } else { "Red" }
    Write-Host "  Overall:  $overall" -ForegroundColor $overallColor
    Write-Host "  Postgres: $db"
    Write-Host "  Redis:    $redis"
    Write-Host "  Physics:  $physics"
    if ($health.version) {
        Write-Host "  Version:  $($health.version)"
    }
    Write-Host ""
}

function Show-ContainerStatus {
    Write-Host "--- Container Status ------------------------------------------------" -ForegroundColor Blue
    try {
        $lines = docker compose @ComposeArgs ps --format "{{.Service}}`t{{.State}}`t{{.Health}}" 2>$null
        if ($lines) {
            foreach ($line in $lines) {
                $parts = $line -split "`t"
                $service = if ($parts[0]) { $parts[0] } else { "unknown" }
                $state = if ($parts[1]) { $parts[1] } else { "unknown" }
                $health = if ($parts[2]) { $parts[2] } else { "n/a" }
                Write-Host "  $service state=$state health=$health"
            }
        }
        else {
            Write-Host "  No containers found" -ForegroundColor Red
        }
    }
    catch {
        Write-Host "  Failed to read container status: $_" -ForegroundColor Red
    }
    Write-Host ""
}

function Show-ResourceUsage {
    Write-Host "--- Resource Usage --------------------------------------------------" -ForegroundColor Blue
    try {
        $stats = docker stats --no-stream --format "{{.Name}}`t{{.CPUPerc}}`t{{.MemUsage}}" 2>$null
        foreach ($line in $stats) {
            $parts = $line -split "`t"
            Write-Host "  $($parts[0]) CPU=$($parts[1]) MEM=$($parts[2])"
        }
    }
    catch {
        Write-Host "  Unable to get docker stats" -ForegroundColor Yellow
    }
    Write-Host ""
}

function Show-DiskUsage {
    Write-Host "--- Disk Usage ------------------------------------------------------" -ForegroundColor Blue
    $drives = Get-PSDrive -PSProvider FileSystem | Where-Object { $_.Used -gt 0 }
    foreach ($drive in $drives) {
        $percent = [math]::Round(($drive.Used / ($drive.Used + $drive.Free)) * 100)
        $color = if ($percent -ge $DiskCritPercent) { "Red" } elseif ($percent -ge $DiskWarnPercent) { "Yellow" } else { "Green" }
        Write-Host "  $($drive.Name): ${percent}% used" -ForegroundColor $color
    }
    Write-Host ""
}

function Test-Alerts {
    $alerts = @()

    $health = Get-HealthEndpoint
    if ($health.status -ne "healthy") {
        $alerts += "CRITICAL: API health status is $($health.status)"
    }

    try {
        $critical = @("postgres", "physics", "api", "worker", "frontend", "nginx")
        if ((Split-Path $ComposeFile -Leaf) -eq "docker-compose.yml") {
            $critical += "redis"
        }

        $lines = docker compose @ComposeArgs ps --format "{{.Service}}`t{{.State}}" 2>$null
        foreach ($svc in $critical) {
            $match = $lines | Where-Object { $_ -like "$svc`t*" }
            if (-not $match) {
                $alerts += "CRITICAL: Service $svc is not running"
            }
            else {
                $state = ($match -split "`t")[1]
                if ($state -ne "running") {
                    $alerts += "CRITICAL: Service $svc state is $state"
                }
            }
        }
    }
    catch {
        $alerts += "WARNING: Unable to evaluate container states"
    }

    if ($alerts.Count -eq 0) {
        Write-Host "[OK] All systems operational" -ForegroundColor Green
        return $true
    }

    foreach ($alertItem in $alerts) {
        if ($alertItem.StartsWith("CRITICAL")) {
            Write-Host "[ALERT] $alertItem" -ForegroundColor Red
        }
        else {
            Write-Host "[WARN] $alertItem" -ForegroundColor Yellow
        }
    }
    return $false
}

function Get-JsonOutput {
    $health = Get-HealthEndpoint
    $drive = Get-PSDrive -PSProvider FileSystem | Where-Object { $_.Name -eq "C" } | Select-Object -First 1
    if (-not $drive) {
        $drive = Get-PSDrive -PSProvider FileSystem | Select-Object -First 1
    }

    $diskPercent = [math]::Round(($drive.Used / ($drive.Used + $drive.Free)) * 100)
    $containers = docker compose @ComposeArgs ps -q 2>$null
    $running = docker compose @ComposeArgs ps --status running -q 2>$null

    $output = @{
        timestamp = (Get-Date -Format "o")
        health = $health
        system = @{
            disk_used_percent = $diskPercent
            containers_total = @($containers).Count
            containers_running = @($running).Count
        }
    }

    $output | ConvertTo-Json -Depth 5
}

if ($Json) {
    Get-JsonOutput
}
elseif ($Alert) {
    Test-Alerts | Out-Null
}
elseif ($Watch) {
    while ($true) {
        Clear-Host
        Write-Header
        Show-HealthStatus
        Show-ContainerStatus
        Show-ResourceUsage
        Show-DiskUsage
        Write-Host "Refreshing every 10 seconds... Press Ctrl+C to exit"
        Start-Sleep -Seconds 10
    }
}
elseif ($Full) {
    Write-Header
    Show-HealthStatus
    Show-ContainerStatus
    Show-ResourceUsage
    Show-DiskUsage
}
else {
    Write-Header
    Show-HealthStatus
    Show-ContainerStatus
    Show-ResourceUsage
    Show-DiskUsage
}
