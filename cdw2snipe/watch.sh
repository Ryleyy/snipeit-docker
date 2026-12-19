#!/usr/bin/env bash
# Poll an inbox directory for CDW order exports and feed them to cdw2snipe.
#
# Polls rather than using inotify: filesystem events do not propagate across
# the Windows -> WSL2 bind mount under Docker Desktop.

set -uo pipefail

INBOX="${INBOX:-/data/inbox}"
PROCESSED="${PROCESSED:-/data/processed}"
REVIEW="${REVIEW:-/data/review}"
POLL_SECONDS="${POLL_SECONDS:-60}"
STABLE_WAIT="${STABLE_WAIT:-10}"
CDW2SNIPE_ARGS="${CDW2SNIPE_ARGS:-}"

mkdir -p "$INBOX" "$PROCESSED" "$REVIEW"

log() { printf '%s %s\n' "$(date -u '+%Y-%m-%d %H:%M:%SZ')" "$*"; }

# A file still being copied in will keep growing. Only touch it once its
# size has held steady across a gap.
is_stable() {
    local f="$1" a b
    a=$(stat -c %s "$f" 2>/dev/null) || return 1
    sleep "$STABLE_WAIT"
    b=$(stat -c %s "$f" 2>/dev/null) || return 1
    [ "$a" = "$b" ] && [ "$a" != "0" ]
}

log "watching $INBOX every ${POLL_SECONDS}s (args: ${CDW2SNIPE_ARGS:-none})"

while true; do
    shopt -s nullglob nocaseglob
    for f in "$INBOX"/*.xlsx; do
        base=$(basename "$f")

        # Excel writes ~$name.xlsx lock files while a workbook is open.
        case "$base" in '~$'*) continue ;; esac

        if ! is_stable "$f"; then
            log "still being written, will retry: $base"
            continue
        fi

        log "processing $base"
        # shellcheck disable=SC2086
        if cdw2snipe sync $CDW2SNIPE_ARGS "$f"; then
            rc=0
        else
            rc=$?
            log "cdw2snipe exited $rc on $base"
        fi

        # Runs regardless: cdw2snipe v1.0.0 exits non-zero on a response-parse
        # bug even when the writes landed, so supplier still needs setting.
        set_supplier.py || log "supplier pass reported errors"

        if [ "$rc" -eq 0 ]; then
            mv -f "$f" "$PROCESSED/$(date -u '+%Y%m%dT%H%M%SZ')-$base"
            log "ok: $base"
        else
            mv -f "$f" "$REVIEW/$base"
            log "REVIEW: $base -- cdw2snipe reported errors, check above"
        fi
    done
    shopt -u nullglob nocaseglob

    sleep "$POLL_SECONDS"
done
