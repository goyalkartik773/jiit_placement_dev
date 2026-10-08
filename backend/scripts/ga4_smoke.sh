#!/usr/bin/env bash
# =============================================================================
# GA4 smoke test — does this deployment's service account actually read data?
#
#   ./backend/scripts/ga4_smoke.sh            full check (recommended)
#   GA4_PROP=123 ./backend/scripts/ga4_smoke.sh
#   GA4_SA=/path/to/key.json ./backend/scripts/ga4_smoke.sh
#
# It signs the service-account JWT with `openssl`, exchanges it for a bearer
# token, then calls the two GA4 Data API methods the dashboard uses, and
# finally re-probes the dimension/metric schema one field at a time.
#
# WHY THIS EXISTS: the two failure modes look identical from the UI — both
# surface as "Analytics could not be loaded" — but they are opposites.
#
#   403 PERMISSION_DENIED  -> the key is fine and the API is enabled; the
#                             service account simply is not a property user.
#                             Fix is in the GA4 console, never in the code.
#   403 "API has not been used in project ... or it is disabled"
#                          -> enable googleapis.com/analyticsdata in Cloud.
#
# The JSON key itself is NEVER printed, logged or required to be in the repo:
# only its path (GA4_SA) travels through here. See docs/DEPLOYMENT.md §13.
# =============================================================================
set -uo pipefail

# This script runs ON THE HOST (bash + openssl + curl + python3), so GA4_SA
# defaults to the host staging path. The backend reads a DIFFERENT path — the
# same file, mounted read-only into the container at
# /var/lib/ga4/service-account.json (docker-compose.yml bind mount, not a
# named volume: deploy-remote.sh fails a deploy if `docker volume ls`
# changes). docs/DEPLOYMENT.md §13.2.
SA="${GA4_SA:-/home/ubuntu/.config/ga4/service-account.json}"
PROP="${GA4_PROP:-557873948}"
SCOPE='https://www.googleapis.com/auth/analytics.readonly'
BASE='https://analyticsdata.googleapis.com/v1beta'

fail() { echo "FAIL: $*" >&2; exit 1; }

[ -f "$SA" ] || fail "service-account JSON not found at $SA (set GA4_SA)"
chmod 600 "$SA" 2>/dev/null || true

EMAIL=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['client_email'])" "$SA") \
  || fail "cannot parse $SA"

# ---- sign a short-lived JWT with openssl (no pip install, no gcloud) --------
KEY=$(mktemp)
trap 'rm -f "$KEY"' EXIT
python3 -c "import json,sys;open(sys.argv[1],'w').write(json.load(open(sys.argv[2]))['private_key'])" "$KEY" "$SA" \
  || fail "cannot read private_key from $SA"
chmod 600 "$KEY"

b64url() { openssl base64 -A | tr '+/' '-_' | tr -d '='; }
NOW=$(date +%s)
HDR=$(printf '%s' '{"alg":"RS256","typ":"JWT"}' | b64url)
PAY=$(printf '%s' "{\"iss\":\"$EMAIL\",\"scope\":\"$SCOPE\",\"aud\":\"https://oauth2.googleapis.com/token\",\"iat\":$NOW,\"exp\":$((NOW+3600))}" | b64url)
SIG=$(printf '%s' "$HDR.$PAY" | openssl dgst -sha256 -sign "$KEY" | b64url)

TOKEN=$(curl -sS -X POST https://oauth2.googleapis.com/token \
  -d 'grant_type=urn:ietf:params:oauth:grant-type:jwt-bearer' \
  -d "assertion=$HDR.$PAY.$SIG" \
  | python3 -c 'import sys,json
try: print(json.load(sys.stdin).get("access_token") or "")
except Exception: print("")')
[ -n "$TOKEN" ] || fail "token exchange failed — wrong key, or clock skew > 15 min"

echo "== service account =="
echo "   $EMAIL"
echo "   property $PROP"
echo "   token OK"
echo

post() { # $1 = method, $2 = body
  curl -sS -X POST "$BASE/properties/$PROP:$1" \
    -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d "$2" \
    | python3 -c 'import sys,json
d=json.load(sys.stdin)
if "error" in d:
    e=d["error"]
    print("  NO   [%s] %s" % (e.get("status"), e.get("message","").split(".")[0][:140]))
    sys.exit(0)
rows=d.get("rowCount")
print("  OK   rowCount=%s  dims=%s  mets=%s" % (
    rows if rows is not None else "absent",
    ",".join(x["name"] for x in d.get("dimensionHeaders",[])) or "-",
    ",".join(x["name"] for x in d.get("metricHeaders",[])) or "-"))'
}

# ---- 1. the four calls the dashboard makes ---------------------------------
echo "== report: KPIs (7 days, 2 ranges) =="
post runReport '{"dateRanges":[{"startDate":"7daysAgo","endDate":"today"},{"startDate":"14daysAgo","endDate":"8daysAgo"}],"metrics":[{"name":"activeUsers"},{"name":"totalUsers"},{"name":"sessions"},{"name":"screenPageViews"},{"name":"engagementRate"},{"name":"userEngagementDuration"}]}'

echo "== report: daily series =="
# NOTE: the request field is `orderBys`, not `order` — that name is rejected
# with a bare "Invalid JSON payload received" (there is no field-level hint).
post runReport '{"dateRanges":[{"startDate":"30daysAgo","endDate":"today"}],"dimensions":[{"name":"date"}],"metrics":[{"name":"activeUsers"}],"orderBys":[{"dimension":{"dimensionName":"date"},"desc":false}]}'

echo "== report: breakdowns =="
for spec in \
  'device|deviceCategory' \
  'source|sessionDefaultChannelGroup' \
  'country|country' \
  'city|city' \
  'event|eventName'; do
  dim=${spec#*|}
  printf '  %-8s ' "${spec%%|*}"
  post runReport "{\"dateRanges\":[{\"startDate\":\"7daysAgo\",\"endDate\":\"today\"}],\"dimensions\":[{\"name\":\"$dim\"}],\"metrics\":[{\"name\":\"activeUsers\"}],\"limit\":5}"
done
printf '  %-8s ' 'page'
post runReport '{"dateRanges":[{"startDate":"7daysAgo","endDate":"today"}],"dimensions":[{"name":"pagePath"},{"name":"pageTitle"}],"metrics":[{"name":"activeUsers"},{"name":"screenPageViews"},{"name":"userEngagementDuration"}],"limit":5}'

# The dashboard sends four single-filters (device/country/source EXACT, page
# CONTAINS) and, when more than one is passed, wraps them in `andGroup` — two
# DIFFERENT envelopes, so probe both shapes rather than assuming one covers
# the other.
echo "== report: filters: single ({filter} envelope) =="
printf '  %-8s ' 'device'
post runReport '{"dateRanges":[{"startDate":"7daysAgo","endDate":"today"}],"dimensions":[{"name":"date"}],"metrics":[{"name":"activeUsers"}],"dimensionFilter":{"filter":{"fieldName":"deviceCategory","stringFilter":{"value":"Mobile","matchType":"EXACT"}}}}'
printf '  %-8s ' 'country'
post runReport '{"dateRanges":[{"startDate":"7daysAgo","endDate":"today"}],"dimensions":[{"name":"date"}],"metrics":[{"name":"activeUsers"}],"dimensionFilter":{"filter":{"fieldName":"country","stringFilter":{"value":"India","matchType":"EXACT"}}}}'
printf '  %-8s ' 'source'
post runReport '{"dateRanges":[{"startDate":"7daysAgo","endDate":"today"}],"dimensions":[{"name":"date"}],"metrics":[{"name":"activeUsers"}],"dimensionFilter":{"filter":{"fieldName":"sessionDefaultChannelGroup","stringFilter":{"value":"Direct","matchType":"EXACT"}}}}'
printf '  %-8s ' 'page'
post runReport '{"dateRanges":[{"startDate":"7daysAgo","endDate":"today"}],"dimensions":[{"name":"date"}],"metrics":[{"name":"activeUsers"}],"dimensionFilter":{"filter":{"fieldName":"pagePath","stringFilter":{"value":"/","matchType":"CONTAINS"}}}}'

echo "== report: filters: combined ({andGroup} envelope) =="
printf '  %-8s ' 'two+'
post runReport '{"dateRanges":[{"startDate":"7daysAgo","endDate":"today"}],"dimensions":[{"name":"date"}],"metrics":[{"name":"activeUsers"}],"dimensionFilter":{"andGroup":{"expressions":[{"filter":{"fieldName":"deviceCategory","stringFilter":{"value":"Mobile","matchType":"EXACT"}}},{"filter":{"fieldName":"pagePath","stringFilter":{"value":"/","matchType":"CONTAINS"}}}]}}}'

# ---- 2. realtime ------------------------------------------------------------
# NOTE: the realtime schema is NOT the reporting schema. `pagePath`,
# `sessions` and `engagementRate` are all rejected here — that is why the live
# panel is country/device based. See docs/DEPLOYMENT.md §13.4.
echo "== realtime: the two shapes the dashboard actually uses =="
printf '  %-22s ' 'headline'
post runRealtimeReport '{"metrics":[{"name":"activeUsers"},{"name":"screenPageViews"}]}'
printf '  %-22s ' 'by country'
post runRealtimeReport '{"dimensions":[{"name":"country"}],"metrics":[{"name":"activeUsers"}],"limit":10}'
printf '  %-22s ' 'by device'
post runRealtimeReport '{"dimensions":[{"name":"deviceCategory"}],"metrics":[{"name":"activeUsers"}],"limit":5}'

# ---- 3. optional: re-derive the schema (slow; GA4 quirk canary) -------------
if [ "${GA4_PROBE_SCHEMA:-0}" = "1" ]; then
  echo
  echo "== schema matrix (GA4_PROBE_SCHEMA=1) =="
  for d in date pagePath pageTitle country city deviceCategory sessionDefaultChannelGroup eventName minutesAgo platform; do
    printf '  report dim %-28s ' "$d"
    post runReport "{\"dateRanges\":[{\"startDate\":\"today\",\"endDate\":\"today\"}],\"dimensions\":[{\"name\":\"$d\"}],\"metrics\":[{\"name\":\"activeUsers\"}]}"
  done
  for d in city country deviceCategory platform minutesAgo eventName pagePath sessions; do
    printf '  realtime dim %-25s ' "$d"
    post runRealtimeReport "{\"dimensions\":[{\"name\":\"$d\"}],\"metrics\":[{\"name\":\"activeUsers\"}]}"
  done
  for m in activeUsers screenPageViews eventCount conversions sessions engagementRate; do
    printf '  realtime met %-25s ' "$m"
    post runRealtimeReport "{\"dimensions\":[{\"name\":\"country\"}],\"metrics\":[{\"name\":\"$m\"}]}"
  done
fi

echo
echo "An empty result set (rowCount absent) is DATA state, not an error: it"
echo "means nothing has been tracked yet. Every line above should say OK."
