#!/bin/bash
# LumenMesh – run from source on macOS (double-click in Finder).
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  echo "First run: setting up Python environment..."
  python3 -m venv .venv || { echo "Install Python 3 from python.org"; read -r _; exit 1; }
  .venv/bin/python -m pip install --upgrade pip
  .venv/bin/python -m pip install -r requirements.txt mido python-rtmidi || { echo "Installation failed."; read -r _; exit 1; }
fi
exec .venv/bin/python run.py
