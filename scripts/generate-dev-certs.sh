#!/usr/bin/env bash
set -euo pipefail

CERT_DIR="deploy/nginx/certs"
mkdir -p "$CERT_DIR"

openssl req -x509 -nodes -days 30 -newkey rsa:2048 \
  -keyout "$CERT_DIR/privkey.pem" \
  -out "$CERT_DIR/fullchain.pem" \
  -subj "/CN=localhost/O=TheFirstCommit/OU=StagingPreview"

echo "Generated self-signed preview certificates in $CERT_DIR"
