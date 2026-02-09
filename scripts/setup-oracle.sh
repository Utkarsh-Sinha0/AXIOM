#!/bin/bash
# AXIOM Urban V2.0 - Oracle Cloud Free Tier Setup Script
#
# This script sets up a fresh Oracle Cloud Free Tier VM for running AXIOM Urban.
# 
# Prerequisites:
#   - Oracle Cloud Free Tier account
#   - VM instance created with Oracle Linux 8 or Ubuntu 22.04
#   - SSH access to the VM
#
# Usage:
#   1. SSH into your Oracle Cloud VM
#   2. Copy this script to the VM
#   3. Run: chmod +x setup-oracle.sh && sudo ./setup-oracle.sh
#
# After running this script:
#   1. Log out and back in (for docker group)
#   2. Copy your .env file with secrets
#   3. Run: ./deploy.sh

set -euo pipefail

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

log_info() { echo -e "${GREEN}[INFO]${NC} $1"; }
log_warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }

# Detect OS
detect_os() {
    if [ -f /etc/oracle-release ]; then
        echo "oracle"
    elif [ -f /etc/lsb-release ]; then
        echo "ubuntu"
    elif [ -f /etc/redhat-release ]; then
        echo "rhel"
    else
        echo "unknown"
    fi
}

OS_TYPE=$(detect_os)
log_info "Detected OS: $OS_TYPE"

# ============================================================================
# System Updates
# ============================================================================

log_info "Updating system packages..."

if [ "$OS_TYPE" = "oracle" ] || [ "$OS_TYPE" = "rhel" ]; then
    dnf update -y
    dnf install -y curl wget git vim htop unzip jq
elif [ "$OS_TYPE" = "ubuntu" ]; then
    apt-get update
    apt-get upgrade -y
    apt-get install -y curl wget git vim htop unzip jq apt-transport-https ca-certificates gnupg lsb-release
fi

# ============================================================================
# Docker Installation
# ============================================================================

log_info "Installing Docker..."

if command -v docker &> /dev/null; then
    log_info "Docker already installed: $(docker --version)"
else
    if [ "$OS_TYPE" = "oracle" ] || [ "$OS_TYPE" = "rhel" ]; then
        # Oracle Linux / RHEL
        dnf config-manager --add-repo https://download.docker.com/linux/centos/docker-ce.repo
        dnf install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin
    elif [ "$OS_TYPE" = "ubuntu" ]; then
        # Ubuntu
        curl -fsSL https://download.docker.com/linux/ubuntu/gpg | gpg --dearmor -o /usr/share/keyrings/docker-archive-keyring.gpg
        echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/docker-archive-keyring.gpg] https://download.docker.com/linux/ubuntu $(lsb_release -cs) stable" | tee /etc/apt/sources.list.d/docker.list > /dev/null
        apt-get update
        apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin
    fi
    
    # Start and enable Docker
    systemctl start docker
    systemctl enable docker
    
    log_info "Docker installed: $(docker --version)"
fi

# ============================================================================
# Docker Compose
# ============================================================================

log_info "Checking Docker Compose..."

if docker compose version &> /dev/null; then
    log_info "Docker Compose available: $(docker compose version)"
else
    log_error "Docker Compose plugin not found. Installing..."
    DOCKER_COMPOSE_VERSION="v2.24.0"
    curl -SL "https://github.com/docker/compose/releases/download/${DOCKER_COMPOSE_VERSION}/docker-compose-linux-x86_64" -o /usr/local/bin/docker-compose
    chmod +x /usr/local/bin/docker-compose
fi

# ============================================================================
# User Setup
# ============================================================================

# Get the invoking user (even when run with sudo)
ACTUAL_USER="${SUDO_USER:-$USER}"

log_info "Setting up user: $ACTUAL_USER"

# Add user to docker group
if ! groups "$ACTUAL_USER" | grep -q docker; then
    usermod -aG docker "$ACTUAL_USER"
    log_info "Added $ACTUAL_USER to docker group"
    log_warn "Please log out and back in for docker group membership to take effect"
fi

# ============================================================================
# Firewall Configuration
# ============================================================================

log_info "Configuring firewall..."

if [ "$OS_TYPE" = "oracle" ] || [ "$OS_TYPE" = "rhel" ]; then
    # Oracle Linux uses firewalld
    if systemctl is-active --quiet firewalld; then
        firewall-cmd --permanent --add-port=80/tcp
        firewall-cmd --permanent --add-port=443/tcp
        firewall-cmd --reload
        log_info "Firewall configured for HTTP/HTTPS"
    fi
elif [ "$OS_TYPE" = "ubuntu" ]; then
    # Ubuntu may use ufw
    if command -v ufw &> /dev/null && ufw status | grep -q "active"; then
        ufw allow 80/tcp
        ufw allow 443/tcp
        log_info "UFW configured for HTTP/HTTPS"
    fi
fi

# Note: Oracle Cloud Security Lists must also be configured in the OCI Console
log_warn "Remember to configure Oracle Cloud Security Lists to allow ports 80 and 443!"

# ============================================================================
# Directory Setup
# ============================================================================

AXIOM_DIR="/opt/axiom"
REPORTS_DIR="/var/lib/axiom/reports"
CERTS_DIR="/opt/axiom/nginx/certs"

log_info "Creating application directories..."

mkdir -p "$AXIOM_DIR"
mkdir -p "$REPORTS_DIR"
mkdir -p "$CERTS_DIR"

chown -R "$ACTUAL_USER":"$ACTUAL_USER" "$AXIOM_DIR"
chown -R 1000:1000 "$REPORTS_DIR"

log_info "Created directories:"
log_info "  - Application: $AXIOM_DIR"
log_info "  - Reports: $REPORTS_DIR"
log_info "  - SSL Certs: $CERTS_DIR"

# ============================================================================
# Swap Configuration (for free tier's limited RAM)
# ============================================================================

log_info "Configuring swap space..."

SWAP_SIZE="4G"

if [ ! -f /swapfile ]; then
    fallocate -l "$SWAP_SIZE" /swapfile
    chmod 600 /swapfile
    mkswap /swapfile
    swapon /swapfile
    
    # Make swap permanent
    if ! grep -q "/swapfile" /etc/fstab; then
        echo "/swapfile swap swap defaults 0 0" >> /etc/fstab
    fi
    
    log_info "Created ${SWAP_SIZE} swap file"
else
    log_info "Swap file already exists"
fi

# ============================================================================
# Certbot Installation (for Let's Encrypt SSL)
# ============================================================================

log_info "Installing Certbot for SSL certificates..."

if [ "$OS_TYPE" = "oracle" ] || [ "$OS_TYPE" = "rhel" ]; then
    dnf install -y certbot
elif [ "$OS_TYPE" = "ubuntu" ]; then
    apt-get install -y certbot
fi

log_info "Certbot installed. Run 'certbot certonly --standalone -d your-domain.com' after DNS setup"

# ============================================================================
# System Tuning
# ============================================================================

log_info "Applying system tuning..."

# Increase file limits
cat > /etc/security/limits.d/axiom.conf << EOF
* soft nofile 65535
* hard nofile 65535
* soft nproc 65535
* hard nproc 65535
EOF

# Kernel parameters for network performance
cat > /etc/sysctl.d/99-axiom.conf << EOF
# Network performance tuning
net.core.somaxconn = 65535
net.ipv4.tcp_max_syn_backlog = 65535
net.core.netdev_max_backlog = 65535
net.ipv4.tcp_fin_timeout = 30
net.ipv4.tcp_keepalive_time = 600
net.ipv4.tcp_keepalive_probes = 5
net.ipv4.tcp_keepalive_intvl = 15

# Memory management
vm.swappiness = 10
vm.dirty_ratio = 60
vm.dirty_background_ratio = 5
EOF

sysctl -p /etc/sysctl.d/99-axiom.conf

# ============================================================================
# Summary
# ============================================================================

log_info ""
log_info "============================================"
log_info "Oracle Cloud VM Setup Complete!"
log_info "============================================"
log_info ""
log_info "Next steps:"
log_info "  1. Log out and back in (for docker group)"
log_info "  2. Clone the repository to $AXIOM_DIR"
log_info "  3. Create .env file with secrets:"
log_info "     - POSTGRES_PASSWORD (strong password)"
log_info "     - GEMINI_API_KEY"
log_info "  4. Configure DNS to point to this server"
log_info "  5. Run SSL setup: certbot certonly --standalone -d yourdomain.com"
log_info "  6. Run: ./deploy.sh"
log_info ""
log_info "Oracle Cloud Security List configuration:"
log_info "  - Ingress: TCP port 80 (HTTP)"
log_info "  - Ingress: TCP port 443 (HTTPS)"
log_info ""
log_info "System info:"
log_info "  - Docker: $(docker --version 2>/dev/null || echo 'not yet available')"
log_info "  - Swap: $(free -h | grep Swap | awk '{print $2}')"
log_info ""
