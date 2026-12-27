#!/usr/bin/env bash
# Read what CLAUDE.md calls "Signals to act on", or answer one report. Needs CLOUDFLARE_API_TOKEN. GitHub runs this.
# Usage: scripts/signals.sh read
#        scripts/signals.sh answer <report id> <fixed|declined> <why>
# GitHub's logs are public and visitors wrote the reports, so `read` prints them only encrypted.
# scripts/signals.crt can lock them but not open them. The key that opens them is not in this repository.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
cf() { npx --no-install cf "$@"; }
id=$(cf d1 list --name sidewalk-reports | jq -r 'if type == "array" then . else .result // .items // [] end | map(select(.name == "sidewalk-reports")) | .[0].uuid // empty')
[ -n "$id" ] || { echo "::error::There is no database sidewalk-reports"; exit 1; }

case ${1:-} in
  read)
    rows=$(mktemp); trap 'rm -f "$rows"' EXIT
    cf d1 query "$id" --sql "SELECT * FROM reports WHERE status = 'new' ORDER BY id LIMIT 1000;
      SELECT * FROM faults WHERE day >= date('now', '-7 days') ORDER BY count DESC LIMIT 500;
      SELECT * FROM checks WHERE failing_since IS NOT NULL OR changed_at >= datetime('now', '-7 days');
      SELECT kind, place, sum(count) AS count, count(*) AS days FROM misses WHERE day >= date('now', '-7 days') GROUP BY kind, place ORDER BY sum(count) DESC LIMIT 500;
      SELECT town, street, spot, sum(count) AS count, max(count) AS most_in_a_day FROM cant_pass_days WHERE day >= date('now', '-7 days') GROUP BY town, street, spot ORDER BY sum(count) DESC LIMIT 100" > "$rows"
    jq -e . "$rows" >/dev/null 2>&1 || { echo "::error::Cloudflare did not answer with rows"; exit 1; }
    gzip -c "$rows" | openssl cms -encrypt -binary -aes256 -outform PEM "${SIGNALS_CERT:-$here/signals.crt}"
    ;;
  answer)
    [[ ${2:-} =~ ^[0-9]+$ && ${3:-} =~ ^(fixed|declined)$ && -n ${4:-} ]] || { echo "::error::Give a report id, fixed or declined, and why"; exit 1; }
    body=$(jq -nc --arg id "$2" --arg status "$3" --arg why "$4" \
      '{sql: "UPDATE reports SET status = ?, answer = ? WHERE id = ? RETURNING '"'answered'"' AS row", params: [$status, $why, $id]}')
    cf d1 query "$id" --body "$body" | grep -q answered || { echo "::error::There is no report $2"; exit 1; }
    echo "Report $2 is $3"
    ;;
  *) echo "Usage: scripts/signals.sh read | answer <report id> <fixed|declined> <why>"; exit 1 ;;
esac
