#!/usr/bin/env bash
# Load the cleaned data with mongoimport on macOS/Linux.
# Usage:
#   MONGO_URI="mongodb://127.0.0.1:27017" bash scripts/import.sh
# The script also reads MONGO_URI / MONGO_DB from .env when the
# environment variables are not already set.

set -euo pipefail
cd "$(dirname "$0")/.."

if [ -f .env ]; then
  if [ -z "${MONGO_URI:-}" ]; then
    MONGO_URI=$(grep -E '^MONGO_URI=' .env | head -1 | cut -d= -f2- \
      | sed -e 's/^"//' -e 's/"$//' -e "s/^'//" -e "s/'$//")
  fi
  if [ -z "${MONGO_DB:-}" ]; then
    MONGO_DB=$(grep -E '^MONGO_DB=' .env | head -1 | cut -d= -f2- \
      | sed -e 's/^"//' -e 's/"$//' -e "s/^'//" -e "s/'$//")
  fi
fi

: "${MONGO_URI:?Set MONGO_URI in the environment or in .env}"
DB="${MONGO_DB:-bdma_a2}"

mongoimport --uri "$MONGO_URI" --db "$DB" --collection products \
  --file data/clean/products.json --jsonArray --drop
mongoimport --uri "$MONGO_URI" --db "$DB" --collection orders \
  --file data/clean/orders.json --jsonArray --drop

echo "Loaded into $DB. Verify with:"
echo "  mongosh \"\$MONGO_URI\" --quiet --eval 'db.getSiblingDB(\"$DB\").orders.countDocuments()'"
