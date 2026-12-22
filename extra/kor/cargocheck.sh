#!/bin/bash
# cargocheck.sh APP: `cargo check` of the rebased tree (/tmp/rt2/c-APP/appsrc, after check2.sh) before
# pushing, for the apps whose -1 patch carries code (lightcraft, cadcraft): an upstream API change
# then shows here, not as a failed build an hour later. Writer's craft-proof patch: see README.
A=$1; T=/tmp/rt2/c-$A/appsrc; [ -d "$T" ] || { echo "nincs $T (előbb check2.sh $A)"; exit 1; }
python3 /tmp/co-push/extra/egui_hooks.py "$T" /home/claude /tmp/tr/patches/egui.patch /tmp/co-push/VERSION > /dev/null || exit 1
P="-p $A-ui-egui"; [ "$A" = lightcraft ] && P="$P -p lightcraft"
cd "$T" && CARGO_TARGET_DIR=/tmp/cargo-target-$A timeout 1500 cargo check -q $P 2>&1 | grep -E "^error|-->" -A6 | head -40
r=${PIPESTATUS[0]}; git checkout -q -- Cargo.lock 2>/dev/null; [ $r = 0 ] && echo "$A cargo check OK" || echo "$A CARGO CHECK HIBA ($r)"; exit $r
