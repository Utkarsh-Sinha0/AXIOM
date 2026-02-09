#!/bin/sh
# AXIOM Urban V4.0 - Nginx entrypoint
# Copies mounted certs to the writable runtime location, or generates
# self-signed fallback certs so the HTTPS server block always starts.

MOUNT_DIR="/etc/nginx/certs"
RUNTIME_DIR="/tmp/certs"
CERT_FILE="${RUNTIME_DIR}/fullchain.pem"
KEY_FILE="${RUNTIME_DIR}/privkey.pem"

mkdir -p "$RUNTIME_DIR"

if [ -f "${MOUNT_DIR}/fullchain.pem" ] && [ -f "${MOUNT_DIR}/privkey.pem" ]; then
    echo "[axiom-nginx] Copying mounted SSL certificates to runtime location..."
    cp "${MOUNT_DIR}/fullchain.pem" "$CERT_FILE"
    cp "${MOUNT_DIR}/privkey.pem"   "$KEY_FILE"
else
    echo "[axiom-nginx] No SSL certificates found in ${MOUNT_DIR}."
    echo "[axiom-nginx] Generating self-signed fallback certificate..."
    openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
        -keyout "$KEY_FILE" \
        -out "$CERT_FILE" \
        -subj "/CN=localhost" \
        2>/dev/null
    echo "[axiom-nginx] Self-signed certificate ready. Replace with real certs for production."
fi

chmod 600 "$KEY_FILE"
chmod 644 "$CERT_FILE"

exec "$@"
