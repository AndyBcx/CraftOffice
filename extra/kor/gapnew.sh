#!/bin/bash
# gapnew.sh APP: keys new in the German catalog since the pinned head that hu/ro lack
A=$1; T=/tmp/rt2/c-$A/appsrc
P=$(grep -o "app: $A, *src: rebase:[0-9a-f]*:[0-9a-f]*" /tmp/co-push/.github/workflows/build.yml | head -1 | grep -o '[0-9a-f]\{40\}$')
rm -rf /tmp/rt2/p-$A; mkdir -p /tmp/rt2/p-$A; cd /tmp/rt2/p-$A && git init -q && git fetch -q --depth 1 https://github.com/storytold/$A $P && git checkout -q FETCH_HEAD
python3 - "$T" /tmp/rt2/p-$A <<'PY'
import sys, os, importlib.util
spec=importlib.util.spec_from_file_location('g','/tmp/tr/gap2lib.py'); g=importlib.util.module_from_spec(spec); spec.loader.exec_module(g)
new, old = sys.argv[1], sys.argv[2]
for rel, isdir in g.catalogs(new):
    de_new = g.keys_dir(os.path.join(new, rel, 'de')) if isdir else g.keys_file(os.path.join(new, rel))
    po = os.path.join(old, rel, 'de') if isdir else os.path.join(old, rel)
    de_old = (g.keys_dir(po) if isdir else g.keys_file(po)) if os.path.exists(po) else set()
    added = de_new - de_old
    for L in ('hu', 'ro'):
        p = os.path.join(new, rel, L) if isdir else os.path.join(new, os.path.dirname(rel), L + rel[rel.rindex('/de')+3:] if '/' in rel else L + rel[2:])
        if not os.path.exists(p): continue
        have = g.keys_dir(p) if isdir else g.keys_file(p)
        miss = sorted(added - have)
        print(f'{os.path.relpath(p,new)}: {len(added)} new de keys, {len(miss)} missing')
        for k in miss: print('    ' + repr(k)[:200])
PY
