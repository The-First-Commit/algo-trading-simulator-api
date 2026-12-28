# Generate self-signed staging preview TLS certificates using OpenSSL (if installed)
$ErrorActionPreference = "Stop"
$certDir = "deploy\nginx\certs"
New-Item -ItemType Directory -Force -Path $certDir | Out-Null

if (-not (Get-Command openssl -ErrorAction SilentlyContinue)) {
    Write-Error "OpenSSL is required to generate local self-signed certificates."
    exit 1
}

openssl req -x509 -nodes -days 30 -newkey rsa:2048 `
    -keyout "$certDir\privkey.pem" `
    -out "$certDir\fullchain.pem" `
    -subj "/CN=localhost/O=TheFirstCommit/OU=StagingPreview"

Write-Host "Generated self-signed preview certificates in $certDir"
