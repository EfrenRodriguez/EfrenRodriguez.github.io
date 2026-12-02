#!/bin/bash
# setup_patent_check.sh
# One-time setup: installs dependencies and registers a weekly cron job.
# Run once from anywhere: bash scripts/setup_patent_check.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_SCRIPT="$SCRIPT_DIR/check_patents.py"
LOG_FILE="$SCRIPT_DIR/patent_check.log"
PYTHON="$(which python3)"

echo "=== Patent Check Setup ==="

# 1. Python dependencies
echo "Installing playwright..."
"$PYTHON" -m pip install playwright --quiet
"$PYTHON" -m playwright install chromium
echo "  playwright ready."

# 2. gh CLI check
if ! command -v gh &>/dev/null; then
  echo "Error: gh CLI not found."
  echo "Install from https://cli.github.com/ then run this script again."
  exit 1
fi

if ! gh auth status &>/dev/null; then
  echo "Error: gh CLI is not authenticated."
  echo "Run: gh auth login"
  exit 1
fi

echo "  gh CLI authenticated."

# 3. Weekly cron job (Mondays at 9 am)
CRON_JOB="0 9 * * 1 $PYTHON $PYTHON_SCRIPT >> $LOG_FILE 2>&1"

if crontab -l 2>/dev/null | grep -qF "check_patents.py"; then
  echo "  Cron job already installed — no changes made."
else
  (crontab -l 2>/dev/null; echo "$CRON_JOB") | crontab -
  echo "  Cron job installed: runs every Monday at 9:00 am."
fi

echo ""
echo "Setup complete."
echo ""
echo "Test run now:  python3 $PYTHON_SCRIPT"
echo "View logs:     tail -f $LOG_FILE"
echo "Remove cron:   crontab -e  (delete the check_patents.py line)"
