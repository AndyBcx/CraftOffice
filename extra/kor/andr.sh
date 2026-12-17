#!/bin/bash
for a in $(awk '{print $1}' /tmp/applist | grep -v anicraft); do
  grep -qx $a /tmp/tr/android_done && continue
  t=$(gh api "repos/AndyBcx/CraftOffice/actions/artifacts?name=web-$a&per_page=1" --jq '.artifacts[0].created_at')
  if [[ "$t" > "$1" ]]; then gh api -X POST repos/AndyBcx/CraftOffice/actions/workflows/build-android.yml/dispatches -f ref=main -f "inputs[only]=$a" && echo $a >> /tmp/tr/android_done && echo -n "android:$a "; fi
done; echo
gh api 'repos/AndyBcx/CraftOffice/actions/runs?per_page=100' --jq "[.workflow_runs[] | select(.created_at >= \"$1\") | .name + \":\" + (.conclusion // .status)] | group_by(.) | map({(.[0]): length}) | add"
