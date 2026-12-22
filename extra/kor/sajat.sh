#!/bin/bash
# sajat.sh: a CraftOffice saját programjai (launcher = only craftoffice, Sketch) csak akkor fordulnak,
# ha a forrásuk az utolsó fordításuk óta változott. Az utolsó fordított commit: extra/kor/sajat-utolso.txt.
# Változáskor indítja a buildeket, és a sketch-et a /tmp/applist-be írja (az andr.sh így az Androidot is
# indítja, amikor a web-build kész). A txt frissítését a kör commitolja.
cd /tmp/co-push || exit 1
F=extra/kor/sajat-utolso.txt; H=$(git rev-parse HEAD)
paths() { case $1 in craftoffice) echo "bundle/launcher-src.tar.gz extra/launcher.patch" ;; sketch) echo "sketch" ;; esac; }
for a in craftoffice sketch; do
  last=$(awk -v a=$a '$1==a{print $2}' $F)
  if [ -n "$last" ] && git diff --quiet "$last" "$H" -- $(paths $a); then echo "$a: nincs változás"; continue; fi
  wfs="build.yml build-linux.yml"; [ $a = sketch ] && wfs="$wfs build-web.yml"
  for wf in $wfs; do gh api -X POST repos/AndyBcx/CraftOffice/actions/workflows/$wf/dispatches -f ref=main -f "inputs[only]=$a" && echo "$a: $wf elindítva"; done
  [ $a = sketch ] && { grep -q "^sketch " /tmp/applist 2>/dev/null || echo "sketch - -" >> /tmp/applist; }
  sed -i "s/^$a .*/$a $H/" $F
done
