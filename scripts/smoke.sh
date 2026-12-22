#!/usr/bin/env bash
# Smoke test: checks that a running API answers its main endpoints.
# Usage: scripts/smoke.sh [BASE_URL]   (default http://localhost:8000)
set -euo pipefail

BASE_URL="${1:-http://localhost:8000}"

fail() { echo "FAIL: $*" >&2; exit 1; }

# Prints the status code and leaves the body in $body.
call() {
  local method=$1 path=$2 data=${3:-}
  local out
  if [ -n "$data" ]; then
    out=$(curl -sS -X "$method" "$BASE_URL$path" -H 'content-type: application/json' \
      -d "$data" -w '\n%{http_code}')
  else
    out=$(curl -sS -X "$method" "$BASE_URL$path" -w '\n%{http_code}')
  fi
  body=${out%$'\n'*}
  status=${out##*$'\n'}
}

expect() {
  [ "$status" = "$1" ] || fail "$2: expected $1, got $status (body: $body)"
  echo "ok   $2"
}

call GET /health
expect 200 "GET /health"
[[ $body == *'"ok"'* ]] || fail "GET /health: unexpected body $body"

call POST /items '{"name":"smoke","description":"cd smoke test"}'
expect 201 "POST /items"
id=$(sed -E 's/.*"id":([0-9]+).*/\1/' <<<"$body")
[[ $id =~ ^[0-9]+$ ]] || fail "POST /items: no id in $body"

call GET "/items/$id"
expect 200 "GET /items/$id"

call GET /items
expect 200 "GET /items"

call DELETE "/items/$id"
expect 204 "DELETE /items/$id"

call GET "/items/$id"
expect 404 "GET /items/$id after delete"

call GET /metrics
expect 200 "GET /metrics"
for metric in items_created_total items_stored http_requests_total; do
  [[ $body == *"$metric"* ]] || fail "GET /metrics: $metric missing"
done
echo "ok   /metrics exposes the API metrics"

echo "smoke test passed against $BASE_URL"
