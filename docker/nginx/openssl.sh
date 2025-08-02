#!/bin/bash

# This script creates a self-signed TLS certificate using OpenSSL.

# Define variables
DOMAIN="localhost"
CERT_DIR="./ssl"
CERT_NAME="certificate"

# Create the certificate directory if it doesn't exist
mkdir -p $CERT_DIR

# Generate the private key
openssl genrsa -out $CERT_DIR/$CERT_NAME.key 2048

# Generate the certificate signing request (CSR)
openssl req -new -key $CERT_DIR/$CERT_NAME.key -out $CERT_DIR/$CERT_NAME.csr -subj "/C=US/ST=State/L=City/O=Organization/OU=Unit/CN=$DOMAIN"

# Generate the self-signed certificate
openssl x509 -req -days 365 -in $CERT_DIR/$CERT_NAME.csr -signkey $CERT_DIR/$CERT_NAME.key -out $CERT_DIR/$CERT_NAME.crt

# Clean up the CSR file
rm $CERT_DIR/$CERT_NAME.csr

echo "Self-signed certificate created at $CERT_DIR/$CERT_NAME.crt"