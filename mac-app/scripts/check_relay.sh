#!/bin/bash
# The goggles-side relay in a built "Shramko Goggles Link.app" (Goggles -> Mac in service mode): it must be there, at
# the place build_app.sh copies it to, and its SHA-256 must be the pin RELAY_SHA256 of the app's own copy of
# gui/recv/source.py. An app without it is not shipped. check_app.sh runs this first, before the signature check, so a
# missing or changed relay is named as such. Only sed and shasum: tests/test_mac_relay_required.py runs it on Windows.
#
#   scripts/check_relay.sh "dist/Shramko Goggles Link.app/Contents/Resources"
#
# Part of Shramko Goggles Link (AGPL-3.0-or-later).
set -euo pipefail

die() { printf 'ERROR: %s\n' "$1" >&2; exit 1; }
[ $# = 1 ] || die "usage: check_relay.sh <app>/Contents/Resources"
RES="$1"
SOURCE="$RES/upstream/gui/recv/source.py"
RELAY="$RES/upstream/tools/goggles-recv/lvrelay/dist/ggl_lvrelay"
[ -f "$SOURCE" ] || die "goggles-side relay: no gui/recv/source.py in the app, so no RELAY_SHA256 pin"
PIN="$(sed -n "s/^RELAY_SHA256 = '\([0-9a-f]\{64\}\)'.*/\1/p" "$SOURCE")"
[[ "$PIN" =~ ^[0-9a-f]{64}$ ]] || die "goggles-side relay: no RELAY_SHA256 pin (64 hex) in the app's gui/recv/source.py"
[ -f "$RELAY" ] || die "goggles-side relay: no ggl_lvrelay in the app; it is not shippable without it"
GOT="$(shasum -a 256 "$RELAY" | cut -d' ' -f1)"
[ "$GOT" = "$PIN" ] || die "goggles-side relay: ggl_lvrelay in the app is not the pinned build (sha256 $GOT, RELAY_SHA256 $PIN)"
echo "ok  goggles-side relay in the app is the pinned build (sha256 $PIN)"
