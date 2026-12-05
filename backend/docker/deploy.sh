#!/usr/bin/env bash
# Rolling deploy on one host. Run on the server, in the folder with docker-compose.production.yml.
#
#   docker/deploy.sh deploy <image tag>   migrate, replace the containers one by one, check, and
#                                         go back to the previous images if the new ones fail
#   docker/deploy.sh rollback             go back to the release before the current one
#
# A rollback changes images only. The database is never downgraded, so every migration must keep
# the previous release working (docs/runbook.md).
set -euo pipefail
cd "$(dirname "$0")/.."

compose() { docker compose -f docker-compose.production.yml "$@"; }

wait_ready() {
  local service=$1
  for _ in $(seq 1 30); do
    if compose exec -T "$service" python -c \
      "import urllib.request; urllib.request.urlopen('http://localhost:8000/health/ready', timeout=4)" \
      >/dev/null 2>&1; then
      return 0
    fi
    sleep 3
  done
  echo "$service did not become ready" >&2
  compose logs --tail 50 "$service" >&2 || true
  return 1
}

# Start the images of one release: API containers one at a time, so one always answers.
# Every step returns on failure by itself: "set -e" does not work inside an "if roll" call.
roll() {
  export IMAGE_TAG=$1
  compose up -d --no-deps meilisearch || return 1
  for service in api1 api2; do
    compose up -d --no-deps --force-recreate "$service" || return 1
    wait_ready "$service" || return 1
    compose up -d --no-deps nginx || return 1
    compose exec -T nginx nginx -s reload || return 1 # a new container has a new address
  done
  compose up -d --no-deps --force-recreate worker beat || return 1
  sleep 10
  [ -n "$(compose ps --status running -q worker)" ] || return 1
  [ -n "$(compose ps --status running -q beat)" ] || return 1
}

current=$(cat .release 2>/dev/null || true)

case "${1:-}" in
  deploy)
    new=${2:?usage: deploy.sh deploy <image tag>}
    export IMAGE_TAG=$new
    compose pull api1 worker
    # one-off job; if it fails nothing has been replaced yet
    compose run --rm migrate
    if roll "$new"; then
      if [ -n "$current" ] && [ "$current" != "$new" ]; then echo "$current" >.release.previous; fi
      echo "$new" >.release
      echo "Release $new is live."
    else
      echo "Release $new failed." >&2
      if [ -n "$current" ]; then
        echo "Going back to $current." >&2
        roll "$current" || echo "ROLLBACK FAILED. Act now: docs/runbook.md" >&2
      fi
      exit 1
    fi
    ;;
  rollback)
    previous=$(cat .release.previous 2>/dev/null || true)
    [ -n "$previous" ] || { echo "No previous release is recorded." >&2; exit 1; }
    roll "$previous"
    echo "$previous" >.release
    [ -z "$current" ] || echo "$current" >.release.previous
    echo "Rolled back to $previous."
    ;;
  *)
    echo "usage: deploy.sh deploy <image tag> | rollback" >&2
    exit 2
    ;;
esac
