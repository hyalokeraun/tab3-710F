#!/usr/bin/env bash
# setup_build_env.sh — idempotently bring up the pinned M1 build environment.
# Encodes the trusty quirks documented in docs/10-reproduction-guide.md §3 and
# docs/09-installed-software.md (decision D10). Safe to re-run at any time.
#
# Usage:  scripts/setup_build_env.sh          # create/repair env + snapshot image
#         scripts/setup_build_env.sh --check  # read-only state report
set -euo pipefail

CONTAINER="${CONTAINER:-tab3build}"
IMAGE="${IMAGE:-docker.io/library/ubuntu:14.04}"
SNAPSHOT="${SNAPSHOT:-localhost/tab3build:trusty-gcc48-m1}"
PROJ_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PKGS="build-essential gcc-arm-linux-gnueabihf bc bison flex libssl-dev"

check_state() {
    echo "== build environment check =="
    command -v podman >/dev/null || { echo "FAIL: podman not found"; return 1; }
    if podman container exists "$CONTAINER" 2>/dev/null; then
        echo "container $CONTAINER: $(podman inspect -f '{{.State.Status}}' "$CONTAINER")"
    else
        echo "container $CONTAINER: MISSING (run without --check to create)"
    fi
    echo "images:"; podman images --format '  {{.Repository}}:{{.Tag}} {{.Size}}' | grep -E 'tab3build|ubuntu' || echo "  (none)"
    podman start "$CONTAINER" >/dev/null 2>&1 || true
    echo "toolchain probe:"
    podman exec "$CONTAINER" bash -c \
        'arm-linux-gnueabihf-gcc --version | head -1; gcc --version | head -1; make --version | head -1' 2>/dev/null \
        || echo "  probe failed (container not set up?)"
}

if [[ "${1:-}" == "--check" ]]; then check_state; exit 0; fi

echo "== pulling base image =="
podman pull "$IMAGE"

if ! podman container exists "$CONTAINER" 2>/dev/null; then
    echo "== creating container $CONTAINER (project mounted at same path) =="
    podman run -dit --name "$CONTAINER" -v "$PROJ_DIR":"$PROJ_DIR" "$IMAGE" sleep infinity
else
    echo "== container $CONTAINER exists; ensuring it is running =="
    podman start "$CONTAINER" >/dev/null
fi

echo "== trusty apt fixes (D10): drop ESM lists, pin archive.ubuntu.com =="
podman exec "$CONTAINER" bash -c '
rm -f /etc/apt/sources.list.d/*
printf "%s\n" \
  "deb http://archive.ubuntu.com/ubuntu/ trusty main restricted universe multiverse" \
  "deb http://archive.ubuntu.com/ubuntu/ trusty-updates main restricted universe multiverse" \
  "deb http://archive.ubuntu.com/ubuntu/ trusty-backports main restricted universe multiverse" \
  > /etc/apt/sources.list
'
podman exec "$CONTAINER" apt-get update
echo "== installing toolchain packages =="
# shellcheck disable=SC2086
podman exec "$CONTAINER" apt-get install -y $PKGS

echo "== verifying toolchain (expect gcc 4.8.4, make 3.81) =="
podman exec "$CONTAINER" bash -c \
    'arm-linux-gnueabihf-gcc --version | head -1; gcc --version | head -1; make --version | head -1; arm-linux-gnueabihf-ld --version | head -1'

echo "== snapshotting image for preservation =="
podman commit "$CONTAINER" "$SNAPSHOT"
podman images --format '{{.Repository}}:{{.Tag}} {{.Size}}' | grep tab3build || true

echo "DONE. Next: scripts/build_kernel.sh"