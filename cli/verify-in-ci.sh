#!/usr/bin/env sh
set -eu
if [ "$#" -ne 2 ]; then
  printf '%s\n' 'Usage: sh cli/verify-in-ci.sh source-bundle.zip signed-report.json' >&2
  exit 2
fi
iceberg-ledger replay "$2" "$1"
iceberg-ledger audit "$1" --fail-on any
