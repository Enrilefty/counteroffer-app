#!/usr/bin/env bash
# Deploy helper. Usage: scripts/deploy.sh fn | page | db
# Run from the project root. The database password is read from .env.local and never printed.
set -u
SB=/c/Users/enril/.local/bin/supabase-go.exe
REF=xdfnneluaayryurnmipw
SITE=bb4a1669-2a69-444e-9e9e-a045dbb5595d
case "${1:-}" in
  fn)
    "$SB" functions deploy negotiate --project-ref "$REF" --no-verify-jwt --use-api 2>&1 | grep -i "deployed\|error" | cut -c1-300
    ;;
  page)
    "${PYTHON:-python}" -P scripts/check_page.py && netlify deploy --prod --dir public --site "$SITE" 2>&1 | grep -i "deploy is live\|error" | cut -c1-160
    ;;
  db)
    PW=$(grep '^SUPABASE_DB_PASSWORD=' .env.local | cut -d= -f2-)
    "$SB" db push -p "$PW" --yes 2>&1 | grep -i "applying\|finished\|error\|up to date" | tail -5
    ;;
  *)
    echo "usage: scripts/deploy.sh fn|page|db"
    ;;
esac
