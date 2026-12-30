#!/usr/bin/env bash
# Put the build in .cloudflare/output online, check it there, and go back to the version before it if it is not healthy.
# Usage: scripts/deploy.sh <commit>     Needs CLOUDFLARE_API_TOKEN. GitHub runs this after the tests passed.
set -euo pipefail
sha=$1 worker=sidewalk-map
config=.cloudflare/output/v1/workers/default/worker.config.json
cf() { npx --no-install cf "$@"; }
rows='if type == "array" then . else .result // .items // [] end'     # lists come as an array

# After a move, the pages at the old address lead to the new one. So nothing goes online while the new one is not there, or shows something else than the old one:
# Cloudflare can add scripts of its own to the pages of a domain, such as its Web Analytics, which /privacy does not name.
address=$(jq -er .address data/site.json) old=$(jq -r '.before[0] // empty' data/site.json)
if [ -n "$old" ]; then
  for page in / /privacy; do
    read_page() { curl -fsS -m 30 --retry 3 --retry-all-errors --retry-delay "${WAIT:-5}" -A 'Mozilla/5.0' -H 'Accept: text/html' "$1$page"; }
    new=$(read_page "$address") || { echo "::error::$address does not answer. Is it connected to $worker in Cloudflare?"; exit 1; }
    [ "$new" = "$(read_page "https://$old")" ] || { echo "::error::$address$page is not the page at $old. Is Web Analytics or another addition turned on for the domain?"; exit 1; }
  done
fi

# the databases: created once, then only brought up to date. A migration must keep the old version working.
for binding in REPORTS BACKUPS; do
  name=$(jq -er ".env.$binding.name" "$config")
  find_id() { cf d1 list --name "$name" | jq -r --arg n "$name" "$rows | map(select(.name == \$n)) | .[0].uuid // empty"; }
  id=$(find_id)
  if [ -z "$id" ]; then
    cf d1 create --name "$name" --primary-location-hint eeur >/dev/null
    id=$(find_id)
  fi
  [ -n "$id" ] || { echo "::error::There is no database $name"; exit 1; }
  cf d1 migrations apply "$id" --dir "migrations/${name#sidewalk-}"
  [ "$binding" != REPORTS ] || reports=$id
  jq --arg id "$id" ".env.$binding.id = \$id" "$config" > "$config.new" && mv "$config.new" "$config"
done
jq --arg v "$sha" '.env.VERSION.value = $v' "$config" > "$config.new" && mv "$config.new" "$config"

# the version to go back to; empty the first time
online() { cf workers deployments list --worker "$worker" 2>/dev/null | jq -r 'if type == "array" then . else .deployments // .result // [] end | .[0].versions // [] | max_by(.percentage) | .version_id // empty' || true; }
before=$(online)
back() {
  [ -n "$before" ] || return 0
  cf workers deployments create --worker "$worker" --strategy percentage --versions "[{\"version_id\":\"$before\",\"percentage\":100}]"
  echo "::error::Went back to the version before it, $before"
}

# the scripts of the versions before, for the pages that are open now
python3 "$(dirname "$0")/keep_older.py" "$address" .cloudflare/output/v1/workers/default/assets || echo "::warning::The scripts of the version before are not kept: pages that are open now may have to be opened again"

cf deploy --prebuilt --message "$sha" 2>&1 | tee deploy.log || {
  echo "::error::Cloudflare did not accept all of $sha"
  [ "$(online)" = "$before" ] || back         # part of it can be online already
  exit 1
}
url=$(grep -oE 'https://[a-z0-9.-]+\.workers\.dev' deploy.log | head -1 || true)
[ -n "$url" ] || { echo "::error::Cloudflare gave no address for the site"; exit 1; }

# Read each answer to its end before looking in it: `| grep -q` stops at the match, and curl then reports a failure.
healthy() {
  local page
  [ "$(curl -fsS -m 10 "$url/api/health" | jq -r 'select(.ok) | .version')" = "$sha" ] &&
    page=$(curl -fsS -m 30 "$url/") && [[ $page == *vendor/leaflet/leaflet.js* ]] &&
    [ "$(curl -fsS -m 60 "$url/segments.json" | jq .n)" -gt 2000 ]
}
# send a report as a visitor would, find it in the database, and take it out again. Too many reports of others, in this minute or today, are no fault of this version.
saves_reports() {
  local note="deploy check $sha" segment deleted answer
  segment=$(curl -fsS -m 60 "$url/segments.json" | jq -r '.cols.id[0]')
  answer=$(curl --fail-with-body -sS -m 20 --retry 2 --retry-delay "$((${WAIT:-5} * 6))" -H "Origin: $url" -H 'Content-Type: application/json' \
    -d "$(jq -nc --arg s "$segment" --arg n "$note" '{segment: $s, part: "other", width: null, note: $n}')" "$url/api/report") || { [[ $answer =~ \"code\":\"(today|minute)\" ]]; return; }
  deleted=$(cf d1 query "$reports" --sql "DELETE FROM reports WHERE note = '$note' RETURNING 'found' AS row") && [[ $deleted == *found* ]]
}
# ask the MCP server for a street, as somebody's Claude would
answers_questions() {
  local answer
  answer=$(curl -fsS -m 20 --retry 3 -H 'Content-Type: application/json' -H 'Accept: application/json, text/event-stream' \
    -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"find_street","arguments":{"town":"athens","name":"Αβέρωφ"}}}' "$url/mcp") &&
    [[ $answer == *'"id\":\"ath-'* ]]
}
for _ in $(seq "${TRIES:-24}"); do
  if healthy 2>/dev/null; then
    answers_questions || { echo "::error::The MCP server does not answer"; break; }
    saves_reports || { echo "::error::The report form does not save"; break; }
    echo "$url is online with $sha"
    [ -z "${GITHUB_OUTPUT:-}" ] || echo "url=$url" >> "$GITHUB_OUTPUT"
    exit 0
  fi
  sleep "${WAIT:-5}"
done

echo "::error::$sha is not healthy at $url"
back
exit 1
