#!/bin/bash
set -e
cd "$(dirname "$0")"
if ! command -v python3 >/dev/null; then
  printf 'Python 3 is required. Press Return to close.\n'
  read -r
  exit 1
fi
export PYTHONDONTWRITEBYTECODE=1
model_args=()
cache="$(mktemp -d "${TMPDIR:-/tmp}/angel-desk.XXXXXX")"
trap 'rm -rf "$cache"' EXIT
if command -v swiftc >/dev/null && swiftc -module-cache-path "$cache/modules" draft.swift -o "$cache/draft-model" 2>"$cache/build.log"; then
  if [[ "$("$cache/draft-model" --check)" == "available" ]]; then
    model_args=(--model "$cache/draft-model")
  fi
fi
python3 server.py --open "${model_args[@]}"
