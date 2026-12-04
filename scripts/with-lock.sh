#!/usr/bin/env bash
#
# Serializes heavy toolchain runs (type-check, lint, build, test, Playwright)
# so concurrent callers queue instead of piling up and exhausting memory.
#
# Usage: scripts/with-lock.sh <command> [args...]
#
# Environment overrides:
#   QUANT_LOCK_NAME             lock identity; callers sharing a name are mutually exclusive
#   QUANT_LOCK_DIR              directory holding lock files
#   QUANT_LOCK_TIMEOUT_SECONDS  how long to queue before giving up

set -euo pipefail

readonly LOCK_NAME="${QUANT_LOCK_NAME:-quant-platform-heavy-gate}"
readonly LOCK_DIR="${QUANT_LOCK_DIR:-${TMPDIR:-/tmp}/quant-platform-locks}"
readonly LOCK_FILE="${LOCK_DIR}/${LOCK_NAME}.lock"
readonly LOCK_TIMEOUT_SECONDS="${QUANT_LOCK_TIMEOUT_SECONDS:-1800}"
readonly LOCK_PROBE_TIMEOUT_SECONDS=0
readonly LOCK_FILE_DESCRIPTOR=9
readonly EXIT_CODE_USAGE=64
readonly EXIT_CODE_LOCK_TIMEOUT=75

# Advisory BSD locks (flock(2) via lockf(1)) are owned by the open file
# description, so the kernel drops the lock when the holder dies. A lock whose
# owner no longer exists is therefore never observable, and the lock file is
# intentionally never unlinked so queued waiters contend on one inode.

print_usage_and_exit() {
  echo "usage: $(basename "$0") <command> [args...]" >&2
  exit "${EXIT_CODE_USAGE}"
}

release_lock() {
  eval "exec ${LOCK_FILE_DESCRIPTOR}>&-" || true
}

acquire_lock() {
  mkdir -p "${LOCK_DIR}"
  eval "exec ${LOCK_FILE_DESCRIPTOR}>>\"${LOCK_FILE}\""

  if lockf -s -t "${LOCK_PROBE_TIMEOUT_SECONDS}" "${LOCK_FILE_DESCRIPTOR}"; then
    return 0
  fi

  echo "[with-lock] '${LOCK_NAME}' is held by another run; waiting up to ${LOCK_TIMEOUT_SECONDS}s..." >&2
  if ! lockf -s -t "${LOCK_TIMEOUT_SECONDS}" "${LOCK_FILE_DESCRIPTOR}"; then
    echo "[with-lock] timed out after ${LOCK_TIMEOUT_SECONDS}s waiting for '${LOCK_NAME}'" >&2
    exit "${EXIT_CODE_LOCK_TIMEOUT}"
  fi
  echo "[with-lock] acquired '${LOCK_NAME}' after waiting" >&2
}

main() {
  if [ "$#" -eq 0 ]; then
    print_usage_and_exit
  fi

  trap release_lock EXIT INT TERM
  acquire_lock
  "$@"
}

main "$@"
