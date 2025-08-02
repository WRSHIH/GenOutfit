#!/bin/bash

# This script automatically generates local TLS certificates using mkcert.

# Check if mkcert is installed
if ! command -v mkcert &> /dev/null
then
    echo "mkcert could not be found. Please install mkcert first."
    exit 1
fi

# Create a directory for the certificates if it doesn't exist
mkdir -p ssl

# Generate the local CA (Certificate Authority)
mkcert -install

# Generate the certificates for localhost
mkcert localhost 127.0.0.1 ::1

# Move the generated certificates to the ssl directory
mv localhost*.pem ssl/

echo "TLS certificates have been generated and moved to the ssl directory."