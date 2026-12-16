#!/bin/bash
cd "$(dirname "$0")"
command -v python3 >/dev/null || { echo "Python is not installed. Get it from https://www.python.org/downloads/"; read -r; exit 1; }
[ -f .env ] || cp .env.example .env
[ -x .venv/bin/python ] || python3 -m venv .venv
.venv/bin/python -m pip install -q --disable-pip-version-check -r requirements.txt && .venv/bin/python -m newsroom.start
read -r
