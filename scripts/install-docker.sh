#!/bin/bash
# This script installs the latest stable version of Docker and Docker Compose on Ubuntu.

# Exit immediately if a command exits with a non-zero status.
set -e

# Print commands and their arguments as they are executed.
set -x

echo "[1/6] Removing old Docker versions (if installed)"
sudo apt-get remove -y docker docker-engine docker.io containerd runc || true

echo "[2/6] Installing packages to allow apt to use a repository over HTTPS"
sudo apt-get update
sudo apt-get install -y \
    ca-certificates \
    curl \
    gnupg \
    lsb-release

echo "[3/6] Adding Docker's official GPG key"
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/$(. /etc/os-release && echo "$ID")/gpg \
    | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
sudo chmod a+r /etc/apt/keyrings/docker.gpg

echo "[4/6] Setting up the Docker stable repository"
echo \
  "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/$(. /etc/os-release && echo "$ID") \
  $(lsb_release -cs) stable" | \
  sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

echo "[5/6] Updating apt and installing the latest Docker version"
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

echo "Adding the current user to the docker group..."
# Add the current user to the 'docker' group to run Docker commands without sudo
sudo usermod -aG docker "$USER"

echo "[6/6] Verifying Docker installation"
# Test Docker installation by running the hello-world image
sudo docker run hello-world

echo "Docker version:"
docker --version
echo "Docker Compose (CLI plugin) version:"
docker compose version

echo "Docker and Docker Compose installation complete!"
echo "You need to log out and log back in (or restart your system) for the docker group changes to take effect."

# The script will prompt for reboot, but it's often better to let the user decide.
# For automated scripts, uncomment the line below.
#
# sudo reboot
