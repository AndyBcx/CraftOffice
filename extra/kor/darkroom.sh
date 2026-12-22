#!/bin/bash
# darkroom.sh: AndyBcx/craftoffice-darkroom to the lightcraft head of /tmp/applist. The tree in
# /tmp/rt2/c-lightcraft must be that head with the -1 patch (check2.sh lightcraft); run it once the
# lightcraft builds succeeded. Upstream's workflows stay switched off there (the owner's wish: they
# only use up the Actions quota), also new ones upstream brings.
set -e; N=$(awk '$1=="lightcraft"{print $3}' /tmp/applist); H=$(git -C /tmp/rt2/c-lightcraft/appsrc rev-parse HEAD)
[ -n "$N" ] && [ "$N" = "$H" ] || { echo "a c-lightcraft fa (${H:0:7}) nem a cél (${N:0:7}): előbb check2.sh lightcraft"; exit 1; }
M="Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01GiyjhDYrBbi7cecEiuiWhx"
rm -rf /tmp/dr /tmp/lcup; git clone -q https://github.com/AndyBcx/craftoffice-darkroom /tmp/dr
mkdir /tmp/lcup && cd /tmp/lcup && git init -q && git fetch -q --depth 1 https://github.com/storytold/lightcraft $N && git checkout -q FETCH_HEAD
cd /tmp/dr && git checkout -q -b artcraft-upstream origin/artcraft-upstream && git rm -rqf . && git clean -qfdx
(cd /tmp/lcup && git archive $N) | tar x && git add -A
git -c user.name=AndyBcx -c user.email=andybcx@users.noreply.github.com commit -q -m "ArtCraft LightCraft frissítés (upstream ${N:0:7}) [skip ci]

$M"
git checkout -q main && cp CRAFTOFFICE.md /tmp/CRAFTOFFICE.md.keep && { git merge -q -s ours --no-commit artcraft-upstream || true; }
git rm -rqf . && git clean -qfdx
(cd /tmp/rt2/c-lightcraft/appsrc && tar c --exclude=.git --exclude=./target --exclude='*.rej' --exclude='*.orig' --exclude='*.on-old' .) | tar x
cp /tmp/CRAFTOFFICE.md.keep CRAFTOFFICE.md && git add -A
git -c user.name=AndyBcx -c user.email=andybcx@users.noreply.github.com commit -q -m "ArtCraft LightCraft ${N:0:7} beolvasztva a CraftOffice Darkroomba [skip ci]

$M"
git push -q origin artcraft-upstream main 2>&1 | grep -v "negotiation\|acknowledgments" || true
git fetch -q; [ "$(git rev-parse main)" = "$(git rev-parse origin/main)" ] || { echo "Darkroom: a push nem sikerült"; exit 1; }
git log --oneline -1 origin/main
for id in $(gh api repos/AndyBcx/craftoffice-darkroom/actions/workflows --jq '.workflows[] | select(.state=="active") | .id'); do
  gh api -X PUT repos/AndyBcx/craftoffice-darkroom/actions/workflows/$id/disable && echo "workflow kikapcsolva: $id"; done
