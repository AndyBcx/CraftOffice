#!/bin/bash
# check2.sh APP: rebase APP like the build does (OLD NEW from /tmp/applist) into /tmp/rt2/c-APP
A=$1; read _ O N < <(grep "^$A " /tmp/applist)
W=/tmp/rt2/c-$A; rm -rf $W; mkdir -p $W; cp -r /tmp/co-push/extra /tmp/tr/patches $W/
cd $W && timeout 800 python3 extra/rebase_app.py $A $O $N appsrc $W/patches/$A.patch $W/extra/$A.patch > log 2>&1 || { echo "$A REBASE FAIL"; tail -5 log; exit 1; }
for P in extra/$A-[0-9]*.patch; do [ -f "$P" ] || continue; (cd appsrc && git apply --whitespace=nowarn "$W/$P" 2>../applyerr) || { echo "$A FAIL $P"; head -5 applyerr; exit 1; }; done
echo "$A OK $(grep -c 'kept where both' log) conflicts"
