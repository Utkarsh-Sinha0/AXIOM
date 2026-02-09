#!/usr/bin/env bash
# ============================================================================
# AXIOM Urban V4.0 - Oracle Cloud Free Tier Deployment Script
#
# Target: Oracle Linux 9 on Ampere A1 (ARM, 4 OCPU, 24 GB RAM)
#
# Usage:
#   chmod +x scripts/deploy-oracle.sh
#   sudo ./scripts/deploy-oracle.sh
#
# Prerequisites:
#   - Oracle Cloud Always Free ARM VM (Oracle Linux 9)
#   - SSH access with root/sudo privileges
#   - Domain name pointed to VM public IP (for SSL)
# ============================================================================

set -euo pipefail

AXIOM_DIR="/opt/axiom"
AXIOM_USER="axiom"
DOMAIN="${DOMAIN:-axiom.example.com}"
EMAIL="${CERTBOT_EMAIL:-admin@example.com}"

echo "============================================"
echo "  AXIOM Urban - Oracle Cloud Deployment"
echo "============================================"

# ---- 1. System packages ---------------------------------------------------
echo "[1/8] Installing system packages..."
dnf install -y \
  dnf-utils \
  git \
  curl \
  wget \
  firewalld \
  certbot \
  python3-certbot-nginx 2>/dev/null || true

# ---- 2. Docker Engine (ARM / aarch64) ------------------------------------
echo "[2/8] Installing Docker Engine..."
if ! command -v docker &>/dev/null; then
  dnf config-manager --add-repo https://download.docker.com/linux/centos/docker-ce.repo
  dnf install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin
  systemctl enable --now docker
  echo "Docker installed."
else
  echo "Docker already installed."
fi

# ---- 3. Create service user -----------------------------------------------
echo "[3/8] Creating service user..."
if ! id "$AXIOM_USER" &>/dev/null; then
  useradd -r -m -d "$AXIOM_DIR" -s /bin/bash "$AXIOM_USER"
  usermod -aG docker "$AXIOM_USER"
  echo "Created user $AXIOM_USER."
else
  echo "User $AXIOM_USER already exists."
fi

# ---- 4. Clone / update codebase ------------------------------------------
echo "[4/8] Setting up codebase..."
if [ ! -d "$AXIOM_DIR/.git" ] && [ ! -f "$AXIOM_DIR/docker-compose.prod.yml" ]; then
  echo "  -> Please copy the AXIOM codebase to $AXIOM_DIR"
  echo "     e.g.: rsync -avz --exclude node_modules --exclude .venv* . root@<VM_IP>:$AXIOM_DIR/"
  echo "  Then re-run this script."
  exit 1
fi

# ---- 5. Firewall -----------------------------------------------------------
echo "[5/8] Configuring firewall..."
systemctl enable --now firewalld
firewall-cmd --permanent --add-service=http  2>/dev/null || true
firewall-cmd --permanent --add-service=https 2>/dev/null || true
firewall-cmd --reload
echo "Firewall configured for ports 80 and 443."

# Oracle Cloud also has iptables rules by default; open them:
if iptables -L INPUT -n | grep -q "DROP.*dpt:80"; then
  iptables -I INPUT 6 -m state --state NEW -p tcp --dport 80  -j ACCEPT
  iptables -I INPUT 6 -m state --state NEW -p tcp --dport 443 -j ACCEPT
  netfilter-persistent save 2>/dev/null || iptables-save > /etc/sysconfig/iptables
  echo "iptables rules updated."
fi

# ---- 6. SSL / Let's Encrypt -----------------------------------------------
echo "[6/8] Setting up SSL..."
if [ "$DOMAIN" != "axiom.example.com" ]; then
  certbot certonly --standalone \
    -d "$DOMAIN" \
    --email "$EMAIL" \
    --agree-tos \
    --non-interactive \
    --keep-until-expiring || echo "  -> Certbot failed; you may need to run manually."

  # Link certs for nginx
  mkdir -p "$AXIOM_DIR/nginx/certs"
  if [ -f "/etc/letsencrypt/live/$DOMAIN/fullchain.pem" ]; then
    # nginx/Dockerfile.prod entrypoint expects fullchain.pem + privkey.pem
    ln -sf "/etc/letsencrypt/live/$DOMAIN/fullchain.pem" "$AXIOM_DIR/nginx/certs/fullchain.pem"
    ln -sf "/etc/letsencrypt/live/$DOMAIN/privkey.pem"   "$AXIOM_DIR/nginx/certs/privkey.pem"
    # Back-compat aliases (harmless if unused)
    ln -sf "/etc/letsencrypt/live/$DOMAIN/fullchain.pem" "$AXIOM_DIR/nginx/certs/server.crt"
    ln -sf "/etc/letsencrypt/live/$DOMAIN/privkey.pem"   "$AXIOM_DIR/nginx/certs/server.key"
    echo "SSL certificates linked."
  fi

  # Auto-renewal cron
  echo "0 3 * * * root certbot renew --quiet --post-hook 'docker compose -f $AXIOM_DIR/docker-compose.prod.yml -f $AXIOM_DIR/docker-compose.oracle.yml restart nginx'" \
    > /etc/cron.d/certbot-axiom
else
  echo "  -> Skipping SSL (DOMAIN=axiom.example.com). Set DOMAIN env var."
fi

# ---- 7. Environment file --------------------------------------------------
echo "[7/8] Checking .env..."
if [ ! -f "$AXIOM_DIR/.env" ]; then
  if [ -f "$AXIOM_DIR/.env.oracle.example" ]; then
    cp "$AXIOM_DIR/.env.oracle.example" "$AXIOM_DIR/.env"
    echo "  -> Created .env from .env.oracle.example - EDIT IT WITH YOUR SECRETS."
  else
    echo "  -> No .env found. Copy .env.oracle.example to .env and configure."
    exit 1
  fi
fi

# ---- 8. Start services ----------------------------------------------------
echo "[8/8] Starting AXIOM services..."
cd "$AXIOM_DIR"
docker compose \
  -f docker-compose.prod.yml \
  -f docker-compose.oracle.yml \
  --profile local-redis \
  up -d --build

echo ""
echo "============================================"
echo "  Deployment complete!"
echo ""
echo "  Services: docker compose ps"
echo "  Logs:     docker compose logs -f api"
echo "  Stop:     docker compose down"
echo ""
echo "  IMPORTANT: Edit .env with your secrets if"
echo "  you haven't already."
echo "============================================"

# ---- Systemd service for auto-restart on boot -----------------------------
cat > /etc/systemd/system/axiom.service <<UNIT
[Unit]
Description=AXIOM Urban Traffic Analysis Platform
After=docker.service
Requires=docker.service

[Service]
Type=oneshot
RemainAfterExit=yes
WorkingDirectory=$AXIOM_DIR
ExecStart=/usr/bin/docker compose -f docker-compose.prod.yml -f docker-compose.oracle.yml --profile local-redis up -d
ExecStop=/usr/bin/docker compose -f docker-compose.prod.yml -f docker-compose.oracle.yml down
User=root
TimeoutStartSec=300

[Install]
WantedBy=multi-user.target
UNIT

systemctl daemon-reload
systemctl enable axiom.service
echo "Systemd service 'axiom' enabled for auto-start on boot."
