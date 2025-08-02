#!/bin/bash

# dev-init.sh
# This script initializes the development environment using Miniconda.
# This script is intended to be placed in the 'scripts/' subdirectory.

echo "Initializing the development environment..."
echo "Creating a conda environment in the current directory..."

# Source the conda.sh script to make 'conda' commands available in this shell.
# This is crucial for 'conda activate/deactivate' to work correctly within the script.
# The path is dynamically determined using 'conda info --base'.
# If 'conda info --base' doesn't work for some reason,
# you might need to replace it with your actual miniconda3 installation path,
# e.g., 'source ~/miniconda3/etc/profile.d/conda.sh'
source "$(conda info --base)/etc/profile.d/conda.sh"

# --- 新增的邏輯：檢查並清理現有環境 ---
# 檢查 .venv 環境是否存在
# 使用 $(pwd) 動態獲取當前工作目錄，使其在不同路徑下都能正確執行
if conda env list | grep -q "$(pwd)/.venv"; then
    echo "Existing .venv environment found."

    # 檢查當前是否活化了 .venv 環境
    if [[ "$CONDA_PREFIX" == "$(pwd)/.venv" ]]; then
        echo "Deactivating current .venv environment..."
        conda deactivate
    fi

    echo "Removing existing .venv environment..."
    conda env remove --prefix ./.venv -y
    if [ $? -ne 0 ]; then
        echo "Failed to remove conda environment using 'conda env remove'. Attempting to remove directory directly."
        rm -rf ./.venv
    fi
else
    echo "No existing .venv environment found. Proceeding with creation."
fi
# --- 結束新增的邏輯 ---

# Create the .venv directory if it doesn't exist (after potential removal)
mkdir -p ./.venv

# Create the conda environment with Python 3.11.13
# The -y flag automatically answers yes to prompts
conda create --prefix ./.venv python=3.11.13 -y

# Activate the newly created conda environment
conda activate ./.venv

echo "Installing the required packages from environment.yml..."

# Update the conda environment with packages listed in environment.yml
# The --prune flag removes packages not specified in the environment file
conda env update --prefix ./.venv --file flask-rest-api/environment.yml --prune

echo "Development environment initialization complete."
echo "To activate the environment, run: conda activate ./.venv"
