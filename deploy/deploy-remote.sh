#!/usr/bin/env bash
# =============================================================================
# JIIT Placement — remote half of a production deploy (runs ON the EC2 box).
#
# Invoked by .github/workflows/production-deploy.yml over SSH:
#
#   cat <env assignments> deploy/deploy-remote.sh |
#     ssh user@host 'bash -s -- <backend ref> <frontend ref> <sha> <owner/repo>'
#
#   $1  full backend image ref   ghcr.io/<owner>/<repo>/jiit-placement-backend:production-<sha>
#   $2  full frontend image ref  ghcr.io/<owner>/<repo>/jiit-placement-frontend:production-<sha>
#   $3  full chatbot image ref   ghcr.io/<owner>/<repo>/jiit-placement-chatbot:production-<sha>
#   $4  git commit SHA being deployed
#   $5  GitHub repository, owner/name
#
# Environment (set by the workflow, may both be empty):
#   GHCR_USER, GHCR_TOKEN   GHCR credentials — only needed for a private package
#
# Safety rules this script enforces:
#   * it NEVER builds an image — the box has 2 GB RAM, it only pulls
#   * it NEVER starts/restarts the `db` service and never touches a volume
#   * it NEVER runs SQL against the data (it only reads a row count to compare)
#   * it rolls the application containers back to the previous SHA if the
#     health checks fail, then still exits non-zero so the run is reported FAILED
#   * `.env` is read and edited in place (two image keys only) and never printed
#   * it survives being piped over stdin (see the re-exec guard below)
#
# Also runnable by hand on the box — see docs/DEPLOYMENT.md §12.
# =============================================================================
set -euo pipefail

# --- stdin safety ------------------------------------------------------------
# The invocation above feeds this whole file on stdin (`... | ssh host bash -s`).
# bash executes it straight from that pipe, so the first child process that
# reads stdin would swallow the rest of the source. `docker compose exec` does
# exactly that, which silently truncated the deploy after the first few steps.
# When we are running from stdin (BASH_SOURCE empty), copy the remaining source
# to a temp file and re-exec from it: every child then sees EOF on stdin and
# the script always runs to the end. File runs take the normal path.
if [ -z "${BASH_SOURCE[0]:-}" ]; then
  _self="$(mktemp)"
  cat > "$_self"
  exec env _JIIT_DEPLOY_SELF="$_self" \
    GHCR_USER="${GHCR_USER:-}" GHCR_TOKEN="${GHCR_TOKEN:-}" \
    GH_FETCH_TOKEN="${GH_FETCH_TOKEN:-}" \
    bash "$_self" "$@"
fi
# Remove that temp copy on every exit path, including `die`.
trap 'if [ -n "${_JIIT_DEPLOY_SELF:-}" ]; then rm -f "$_JIIT_DEPLOY_SELF"; fi' EXIT

BACKEND_REF="${1:?backend image ref (ghcr.io/...:production-<sha>)}"
FRONTEND_REF="${2:?frontend image ref}"
CHATBOT_REF="${3:?chatbot image ref}"
SHA="${4:?commit sha}"
REPO="${5:?owner/repo}"

APP_DIR="${APP_DIR:-/home/ubuntu/jiit_placement_alerts}"
DOMAIN="${DEPLOY_DOMAIN:-jiitplacements.duckdns.org}"
# The application containers only. `db` is deliberately NOT in this list.
APP_SERVICES=(backend frontend proxy chatbot)

log() { printf '\n[deploy] %s\n' "$*"; }
die() { printf '\n[deploy] FAILED: %s\n' "$*" >&2; exit 1; }

BACKEND_REPO="${BACKEND_REF%:production-*}"
FRONTEND_REPO="${FRONTEND_REF%:production-*}"
CHATBOT_REPO="${CHATBOT_REF%:production-*}"

command -v docker >/dev/null 2>&1 || die "docker is not on PATH"
cd "$APP_DIR" || die "application directory not found: $APP_DIR"
[ -f docker-compose.yml ] || die "$APP_DIR/docker-compose.yml is missing"
[ -f .env ] || die "$APP_DIR/.env is missing — refusing to deploy without it"

# ---- 1. source: put the checkout on exactly this commit -------------------
# Build the remote URL: use a token if available (required for private repos).
_REPO_URL="https://github.com/${REPO}.git"
if [ -n "${GH_FETCH_TOKEN:-}" ]; then
  _REPO_URL="https://x-access-token:${GH_FETCH_TOKEN}@github.com/${REPO}.git"
fi
log "checkout: $(git rev-parse --short HEAD 2>/dev/null || echo '?') -> $SHA"
Caddyfile_before="$(git show HEAD:Caddyfile 2>/dev/null | sha256sum | cut -d' ' -f1 || echo none)"
if ! GIT_TERMINAL_PROMPT=0 git fetch --quiet "$_REPO_URL" "$SHA" 2>/dev/null; then
  GIT_TERMINAL_PROMPT=0 git fetch --quiet "$_REPO_URL" \
    "+refs/heads/*:refs/remotes/ci/*" || die "git fetch from github.com failed"
fi
unset _REPO_URL   # do not leave the token in env after this point
git cat-file -e "${SHA}^{commit}" 2>/dev/null || die "commit $SHA is not present after fetch"
git reset --hard --quiet "$SHA"
git rev-parse HEAD
Caddyfile_after="$(sha256sum Caddyfile | cut -d' ' -f1)"

# ---- 2. images: pull the exact refs (no build happens on this box) --------
log "disk before pull: $(df -h / | awk 'NR==2 {print $3 " used, " $4 " free (" $5 ")"}')"
# Always clean dangling/partial layers from any prior failed pull first.
docker image prune -f >/dev/null 2>&1 || true
docker builder prune -af >/dev/null 2>&1 || true
# If < 5 GB free on /, prune all unused images (never touches running containers or volumes).
_free_kb="$(df -Pk / | awk 'NR==2 {print $4}')"
if [ "${_free_kb:-0}" -lt 5242880 ]; then
  log "low disk (< 5 GB free) — pruning unused images before pull"
  docker image prune -af 2>&1 | sed 's/^/    /' || true
  log "disk after pre-pull prune: $(df -h / | awk 'NR==2 {print $3 " used, " $4 " free (" $5 ")"}')"
fi

if [ -n "${GHCR_TOKEN:-}" ]; then
  log "docker login ghcr.io (credentials supplied by the workflow)"
  printf '%s' "$GHCR_TOKEN" | docker login ghcr.io -u "${GHCR_USER:-github-actions}" --password-stdin \
    || die "GHCR login failed"
fi
log "pull $BACKEND_REF"
docker pull "$BACKEND_REF" || die "cannot pull $BACKEND_REF
  Either the GHCR package is private — add the GHCR_TOKEN secret (a PAT with
  read:packages) or make the package public — or the image was not pushed.
  The production containers were NOT touched."
log "pull $FRONTEND_REF"
docker pull "$FRONTEND_REF" || die "cannot pull $FRONTEND_REF"
log "pull $CHATBOT_REF"
docker pull "$CHATBOT_REF" || die "cannot pull $CHATBOT_REF
  The chatbot image is larger than the others; check free disk with df -h /."

# ---- 3. remember what is running now, so we can roll back ----------------
PREV_SHA="$(cat .deployed-sha 2>/dev/null || true)"
log "deploying $SHA  (previous: ${PREV_SHA:-none recorded})"

volumes_before="$(docker volume ls -q | sort | tr '\n' ' ')"
emails_before="$(docker compose exec -T db sh -c \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tAc "select count(*) from emails"' \
  | tr -cd '0-9' || true)"
log "emails rows before: ${emails_before:-unknown}"

# ---- 4. point compose at the SHA-tagged images ---------------------------
set_image() {
  local key="$1" value="$2"
  if grep -q "^${key}=" .env; then
    sed -i "s|^${key}=.*|${key}=${value}|" .env
  else
    printf '\n# Written by deploy/deploy-remote.sh — immutable image tags, not a secret.\n%s=%s\n' \
      "$key" "$value" >> .env
  fi
}
set_image BACKEND_IMAGE "$BACKEND_REF"
set_image FRONTEND_IMAGE "$FRONTEND_REF"
set_image CHATBOT_IMAGE "$CHATBOT_REF"

# ---- 5. validate the composed configuration BEFORE restarting anything ----
docker compose config --quiet || die "docker compose config is invalid — nothing was restarted"

# ---- 6. recreate only the application containers -------------------------
log "docker compose up -d --no-build ${APP_SERVICES[*]}"
docker compose up -d --no-build "${APP_SERVICES[@]}"

# ---- 6b. the Caddyfile is a bind mount: restart the proxy BEFORE health -----
# Caddy routes /api/chat* only after picking up the mounted Caddyfile. Always
# restart proxy on deploy (don't rely on comparing HEAD before/after, because
# a retried deploy starts with HEAD already at the target SHA while the running
# proxy container still holds the previous Caddyfile in memory).
log "restarting proxy to ensure current Caddyfile is loaded"
docker compose restart proxy || die "proxy restart failed"

# ---- 7. health checks -----------------------------------------------------
HTTPS_PORT="$(grep -E '^HTTPS_PORT=' .env | head -1 | cut -d= -f2- | tr -d '\r "' || true)"
HTTPS_PORT="${HTTPS_PORT:-443}"
BASE_URL="https://${DOMAIN}"
[ "$HTTPS_PORT" = "443" ] || BASE_URL="https://${DOMAIN}:${HTTPS_PORT}"

health() {
  local path="$1" want="$2" code="000" i err=""
  for i in $(seq 1 40); do
    err=""
    code="$(curl -sS -o /dev/null -w '%{http_code}' --max-time 10 \
      --resolve "${DOMAIN}:${HTTPS_PORT}:127.0.0.1" "${BASE_URL}${path}" 2>/tmp/curl_health.err || true)"
    if [ "$code" = "000" ]; then
      code="$(curl -sS -o /dev/null -w '%{http_code}' --max-time 10 \
        "${BASE_URL}${path}" 2>/tmp/curl_health.err || true)"
    fi
    [ "$code" = "$want" ] && return 0
    sleep 3
  done
  err="$(cat /tmp/curl_health.err 2>/dev/null || true)"
  printf '[deploy]   health FAILED %s (last status %s, wanted %s, err=%s)\n' "$path" "$code" "$want" "${err:-none}" >&2
  return 1
}

containers_ok() {
  local running s
  running=" $(docker compose ps --status running --services | tr '\n' ' ') "
  for s in "$@" db; do
    case "$running" in
      *" $s "*) ;;
      *) printf '[deploy]   container not running: %s\n' "$s" >&2; return 1 ;;
    esac
  done
}

report_failure() {
  echo "----- docker compose ps -----"
  docker compose ps || true
  echo "----- last 120 log lines per application container -----"
  for s in "${APP_SERVICES[@]}"; do
    echo "### $s"
    docker compose logs --tail 120 "$s" 2>&1 | sed 's/^/    /' || true
  done
  echo "----- image refs in use -----"
  docker compose images 2>/dev/null || true
}

rollback() {
  local backend_prev frontend_prev chatbot_prev have_chatbot=0
  local rollback_services=(backend frontend proxy)
  [ -n "$PREV_SHA" ] || return 0
  [ "$PREV_SHA" != "$SHA" ] || return 0
  backend_prev="${BACKEND_REPO}:production-${PREV_SHA}"
  frontend_prev="${FRONTEND_REPO}:production-${PREV_SHA}"
  chatbot_prev="${CHATBOT_REPO}:production-${PREV_SHA}"
  log "ROLLING BACK to $PREV_SHA"
  docker image inspect "$backend_prev" >/dev/null 2>&1 || docker pull "$backend_prev" || true
  docker image inspect "$frontend_prev" >/dev/null 2>&1 || docker pull "$frontend_prev" || true
  set_image BACKEND_IMAGE "$backend_prev"
  set_image FRONTEND_IMAGE "$frontend_prev"
  if docker image inspect "$chatbot_prev" >/dev/null 2>&1 \
      || docker pull "$chatbot_prev" >/dev/null 2>&1; then
    have_chatbot=1
    rollback_services+=(chatbot)
    set_image CHATBOT_IMAGE "$chatbot_prev"
  else
    # First chatbot release: there is no previous chatbot image to return to.
    # Remove the chat route and stop the service; the rest of the site rolls
    # back normally. The next deploy resets the working tree.
    log "no previous chatbot image — removing the chat route and stopping the chatbot"
    git show "$PREV_SHA:Caddyfile" > Caddyfile 2>/dev/null || true
    docker compose stop chatbot >/dev/null 2>&1 || true
    set_image CHATBOT_IMAGE "$CHATBOT_REF"
  fi
  docker compose config --quiet || true
  docker compose up -d --no-build "${rollback_services[@]}" || true
  docker compose restart proxy >/dev/null 2>&1 || true
  if health / 200 && health /api/jobs 200 \
      && containers_ok "${rollback_services[@]}"; then
    log "rollback to $PREV_SHA succeeded — production is on the previous version"
  else
    log "rollback to $PREV_SHA did NOT become healthy — investigate by hand"
  fi
  return 0
}

if ! ( health / 200 && health /api/jobs 200 \
       && health /api/chat/capabilities 200 \
       && containers_ok "${APP_SERVICES[@]}" ); then
  log "HEALTH CHECKS FAILED for $SHA"
  report_failure
  rollback
  die "deployment of $SHA failed — see the log above (production rolled back when possible)"
fi

# ---- 8. data safety assertions (read-only) --------------------------------
volumes_after="$(docker volume ls -q | sort | tr '\n' ' ')"
[ "$volumes_after" = "$volumes_before" ] || die "the volume set changed! before: $volumes_before / after: $volumes_after"
emails_after="$(docker compose exec -T db sh -c \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tAc "select count(*) from emails"' \
  | tr -cd '0-9' || true)"
if [ -n "$emails_before" ] && [ -n "$emails_after" ]; then
  [ "$emails_after" -ge "$emails_before" ] || die "emails row count dropped ($emails_before -> $emails_after)"
fi

# ---- 9. housekeeping: reclaim disk space (never fails the deploy) ---------
# Every deploy pulls two new images and leaves the previous tags behind. On
# 2026-11-10 they filled the 19 GB root volume to 100% and PostgreSQL stopped
# accepting connections (57P03), so reclaiming space is part of a deploy now
# instead of a manual chore nobody remembers.
#
# Scope: `docker image prune` NEVER touches an image a container is running,
# and 168h (7 days) keeps the previous production-<sha> around far longer than
# anyone would use it for a rollback. Volumes — pgdata above all — are not
# images and are never touched by prune.
log "prune: images unused for 24h"
docker image prune -a -f --filter "until=24h" 2>&1 | sed 's/^/    /' || log "prune skipped (not fatal)"
log "disk: $(df -h / | awk 'NR==2 {print $3 " used, " $4 " free (" $5 ")"}')"
_disk_pct="$(df -P / | awk 'NR==2 {gsub(/%/, "", $5); print $5}')"
if [ "${_disk_pct:-0}" -ge 90 ]; then
  log "WARNING: root filesystem is ${_disk_pct}% full — resize the EBS volume (docs/DEPLOYMENT.md)"
fi

# ---- 10. record what is live (these files are git-ignored) ----------------
printf '%s\n' "$SHA" > .deployed-sha
date -u +%Y-%m-%dT%H:%M:%SZ > .deployed-at
{
  printf 'commit=%s\n' "$SHA"
  printf 'backend=%s\n' "$BACKEND_REF"
  printf 'frontend=%s\n' "$FRONTEND_REF"
  printf 'chatbot=%s\n' "$CHATBOT_REF"
} > .deployed-images

log "LIVE: commit $SHA"
printf '[deploy]   deployed at   %s\n' "$(cat .deployed-at)"
printf '[deploy]   backend ref   %s\n' "$BACKEND_REF"
printf '[deploy]   frontend ref  %s\n' "$FRONTEND_REF"
printf '[deploy]   chatbot ref   %s\n' "$CHATBOT_REF"
printf '[deploy]   emails rows   %s (before %s)\n' "${emails_after:-?}" "${emails_before:-?}"
printf '[deploy]   volumes       %s\n' "$volumes_after"
docker compose ps
