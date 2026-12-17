#!/bin/bash
# regen2.sh APP FILE...: new APP-1.patch = fresh build-style rebase -> old -1 (if it applies) -> FILEs from the g- tree
A=$1; shift
W=/tmp/rt2/r-$A; rm -rf $W; mkdir -p $W; cp -r /tmp/co-push/extra /tmp/tr/patches $W/
read _ O N < <(grep "^$A " /tmp/applist)
cd $W && python3 extra/rebase_app.py $A $O $N appsrc $W/patches/$A.patch $W/extra/$A.patch > log 2>&1 || { echo "$A REBASE FAIL"; exit 1; }
cd appsrc; git add -A >/dev/null 2>&1; git -c user.name=b -c user.email=b@b commit -qm base --no-verify
[ -f /tmp/co-push/extra/$A-1.patch ] && { git apply --whitespace=nowarn /tmp/co-push/extra/$A-1.patch 2>/dev/null && echo "$A old -1 applied" || echo "$A old -1 does not apply"; }
for f in "$@"; do if [ -e /tmp/rt2/g-$A/appsrc/$f ]; then mkdir -p "$(dirname $f)"; cp /tmp/rt2/g-$A/appsrc/$f $f; else rm -f $f; fi; done
git add -A >/dev/null 2>&1; git diff --cached -M HEAD > /tmp/tr/new-$A-1.patch; git reset -q --hard HEAD; git clean -qfd
git apply --whitespace=nowarn /tmp/tr/new-$A-1.patch && echo "$A new -1 applies on the fresh rebase"
echo "$A: $(grep -c '^diff --git' /tmp/tr/new-$A-1.patch) files"
