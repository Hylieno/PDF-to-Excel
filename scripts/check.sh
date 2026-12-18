#!/bin/sh
set -eu
python -m unittest discover -s tests -v
python -m pip check
if command -v node >/dev/null 2>&1; then node --check static/app.js; fi
