#!/usr/bin/env bash
# Pre-commit's ESLint step: takes paths from the repo root, lints them from frontend/, where the config is.
set -euo pipefail
cd "$(dirname "$0")/../frontend"
if [ ! -x node_modules/.bin/eslint ]; then
  echo "SKIPPED: no frontend/node_modules here. Run 'npm ci' in frontend/ to lint before CI does."
  exit 0
fi
exec node_modules/.bin/eslint --no-warn-ignored -- "${@#frontend/}"
