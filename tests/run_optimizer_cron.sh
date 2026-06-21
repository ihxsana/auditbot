#!/usr/bin/env bash
# DB-Doctor Optimizer — Cron Wrapper (setiap 6 jam)
# Diproduksi oleh Hermes Agent
set -euo pipefail

cd /home/ihxsan/projects/DB-Doc/auditbot

# Load environment variables
if [ -f .env ]; then
    set -a
    source <(grep -v '^\s*#' .env | sed 's/\r$//' | sed 's/^export //')
    set +a
fi

# Set PYTHONPATH
export PYTHONPATH=/home/ihxsan/projects/DB-Doc

# Log file
LOG="tests/optimizer_cron.log"
echo "[$(date '+%Y-%m-%d %H:%M:%S')] === CRON RUN START ===" >> "$LOG"

# Run the optimizer loop (1 iteration, auto-fix ENABLED)
.venv/bin/python -u tests/optimizer_loop.py --once 2>&1 | tee -a "$LOG"

echo "[$(date '+%Y-%m-%d %H:%M:%S')] === CRON RUN END ===" >> "$LOG"
