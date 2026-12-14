#!/usr/bin/env bash
# build_kernel.sh — build the vendor 3.10.54 kernel inside the tab3build container
# (milestone M1 recipe; docs/10-reproduction-guide.md §4).
#
# Usage:  scripts/build_kernel.sh            # defconfig + full build (-j$JOBS) + verify
#         scripts/build_kernel.sh --check    # read-only preflight
# Env:    CONTAINER=tab3build  JOBS=2  MTK_PROJECT=hq8127_tb_b2b_l
set -euo pipefail

CONTAINER="${CONTAINER:-tab3build}"
MTK_PROJECT="${MTK_PROJECT:-hq8127_tb_b2b_l}"
JOBS="${JOBS:-2}"    # -j4 OOMs at the xzkern stage on small-RAM hosts (guide §6)
KREL="extracted/src/tree/Andy-lite-wifi-OSC/kernel-3.10"
PROJ_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
KDIR="$PROJ_DIR/$KREL"
MAK="$KDIR/${MTK_PROJECT}_mtk_cust.mak"

preflight() {
    echo "== build preflight =="
    local ok=1
    [[ -d "$KDIR" ]] && echo "kernel dir: OK" || { echo "kernel dir: MISSING ($KREL) — extract source first (guide §2)"; ok=0; }
    [[ -f "$MAK" ]] && echo "F14 build glue: OK ($(basename "$MAK"))" || { echo "F14 build glue: MISSING — restore from git"; ok=0; }
    [[ -f "$KDIR/arch/arm/configs/${MTK_PROJECT}_defconfig" ]] && echo "defconfig: OK" || { echo "defconfig: MISSING"; ok=0; }
    podman container exists "$CONTAINER" 2>/dev/null && echo "container: OK" || { echo "container: MISSING — run scripts/setup_build_env.sh"; ok=0; }
    return $((1 - ok))
}

if [[ "${1:-}" == "--check" ]]; then preflight; exit 0; fi
preflight

podman start "$CONTAINER" >/dev/null
podman exec "$CONTAINER" bash -c "
    cd '$KDIR' &&
    make ARCH=arm CROSS_COMPILE=arm-linux-gnueabihf- ${MTK_PROJECT}_defconfig &&
    make ARCH=arm CROSS_COMPILE=arm-linux-gnueabihf- MTK_PROJECT=$MTK_PROJECT -j$JOBS ${2:-}
"
echo "== verifying output (expect UTS_RELEASE 3.10.54, ARM zImage) =="
podman exec "$CONTAINER" bash -c "
    cd '$KDIR' &&
    cat include/generated/utsrelease.h &&
    file arch/arm/boot/zImage &&
    strings vmlinux | grep -m1 'Linux version'
"
echo "BUILD SCRIPT DONE"