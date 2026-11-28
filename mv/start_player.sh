#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
if ! command -v node >/dev/null 2>&1; then
  echo "未找到 Node.js。可用: python3 -m http.server 8000 然后打开 http://127.0.0.1:8000/"
  exit 1
fi
exec node serve.mjs "$@"
