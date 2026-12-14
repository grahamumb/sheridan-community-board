#!/usr/bin/env bash
# Copy the board code (and local .env) to the Pi. Usage: ./deploy.sh [user@host]
set -euo pipefail
TARGET="${1:-${PI:-graham@grahambrd.local}}"
rsync -av -e "ssh -4" --exclude .git --exclude .venv --exclude __pycache__ --exclude "*.log" ./ "$TARGET:~/sheridan-community-board/"
