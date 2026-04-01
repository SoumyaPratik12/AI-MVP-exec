#!/bin/sh
# deploy/certs/generate-self-signed.sh
# Generates a self-signed TLS cert for local development.
# For production, replace with Let's Encrypt via certbot or your CA.
set -e

DOMAIN="${1:-localhost}"
OUT_DIR="$(dirname "$0")"

echo "Generating self-signed cert for: $DOMAIN"

openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout "$OUT_DIR/privkey.pem" \
  -out "$OUT_DIR/fullchain.pem" \
  -subj "/C=US/ST=Dev/L=Dev/O=AIExecMVP/CN=$DOMAIN" \
  -addext "subjectAltName=DNS:$DOMAIN,DNS:localhost,IP:127.0.0.1"

echo "Cert written to $OUT_DIR/fullchain.pem and $OUT_DIR/privkey.pem"
echo "NOTE: For production, replace with a real certificate from Let's Encrypt or your CA."
