#!/bin/bash
# andr.sh <dispatch UTC time, e.g. 2026-12-18T19:00>: Android for each app of /tmp/applist whose
# web build of THIS round is done (the web-<app> artifact must come from a build-web run started
# after the given time, not from an older round). Repeatable; /tmp/tr/android_done remembers.
touch /tmp/tr/android_done
ids=$(gh api "repos/AndyBcx/CraftOffice/actions/workflows/build-web.yml/runs?per_page=50&created=>=$1" --jq '.workflow_runs[].id')
for a in $(awk '{print $1}' /tmp/applist | grep -v anicraft); do
  grep -qx $a /tmp/tr/android_done && continue
  r=$(gh api "repos/AndyBcx/CraftOffice/actions/artifacts?name=web-$a&per_page=1" --jq '.artifacts[0].workflow_run.id')
  echo "$ids" | grep -qx "$r" || continue
  gh api -X POST repos/AndyBcx/CraftOffice/actions/workflows/build-android.yml/dispatches -f ref=main -f "inputs[only]=$a" && echo $a >> /tmp/tr/android_done && echo -n "android:$a "
done; echo
gh api "repos/AndyBcx/CraftOffice/actions/runs?per_page=100&created=>=$1" --jq "[.workflow_runs[] | .name + \":\" + (.conclusion // .status)] | group_by(.) | map({(.[0]): length}) | add"
