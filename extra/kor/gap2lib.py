#!/usr/bin/env python3
"""gap2.py TREE: keys an app's German catalog has that its Hungarian / Romanian ones lack.
Catalogs: <dir>/de.{tsv,toml,json,rs} beside hu.* / ro.*, or <dir>/de/ beside hu/ and ro/."""
import json, os, re, sys, tomllib

def keys_file(p):
    ext = p.rsplit('.', 1)[-1]
    out = set()
    try:
        if ext == 'tsv':
            for l in open(p, encoding='utf-8'):
                if l.startswith('#') or '\t' not in l:
                    continue
                out.add('\t'.join(l.rstrip('\n').split('\t')[:-1]))
        elif ext == 'toml':
            def walk(d, pre=''):
                for k, v in d.items():
                    if isinstance(v, dict) and set(v) <= {'zero', 'one', 'two', 'few', 'many', 'other'}:
                        out.add(pre + k)
                    elif isinstance(v, dict):
                        walk(v, pre + k + '.')
                    else:
                        out.add(pre + k)
            walk(tomllib.load(open(p, 'rb')))
        elif ext == 'json':
            d = json.load(open(p, encoding='utf-8'))
            def walk(d, pre=''):
                for k, v in d.items():
                    if isinstance(v, dict):
                        walk(v, pre + k + '.')
                    else:
                        out.add(pre + k)
            if isinstance(d, dict):
                walk(d)
        elif ext == 'rs':
            for m in re.finditer(r'^\s*"((?:[^"\\]|\\.)*)"\s*=>', open(p, encoding='utf-8').read(), re.M):
                out.add(m.group(1))
    except Exception as e:
        print('  ! cannot read', p, e)
    return out

def keys_dir(d):
    out = set()
    for f in sorted(os.listdir(d)):
        if f.endswith(('.tsv', '.toml', '.json', '.rs')):
            out |= keys_file(os.path.join(d, f))
    return out


def catalogs(tree):
    out=[]
    for root, dirs, files in os.walk(tree):
        dirs[:] = [x for x in dirs if x not in ('.git', 'target', 'node_modules')]
        if 'de' in dirs and ('hu' in dirs or 'ro' in dirs):
            out.append((os.path.relpath(root, tree), True))
        for f in files:
            b, _, ext = f.partition('.')
            if b == 'de' and ext in ('tsv', 'toml', 'json', 'rs'):
                out.append((os.path.relpath(os.path.join(root, f), tree), False))
    return out
