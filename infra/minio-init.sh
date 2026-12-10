#!/bin/sh
set -eu
for attempt in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do
  if mc alias set local http://minio:9000 ledger-admin ledger-local-minio; then break; fi
  sleep 2
done
mc mb --ignore-existing local/ledger-demo
mc version enable local/ledger-demo
mc admin user add local ledger-reader ledger-local-reader
mc admin policy create local ledger-demo-reader /setup/minio-reader.json
mc admin policy attach local ledger-demo-reader --user ledger-reader
