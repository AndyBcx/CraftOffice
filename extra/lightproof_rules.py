#!/usr/bin/env python3
"""LibreOffice's Hungarian sentence checker (Lightproof, László Németh, MPL 1.1 / GPLv3+ /
LGPLv3+) as data for Writer's grammar checking (extra/craft-proof-desktop.patch, lightproof.rs).

Usage: lightproof_rules.py lightproof_hu_HU.py lightproof_opts_hu_HU.py lightproof_impl_hu_HU.py OUT.json [EXTRA.py]

   or: lightproof_rules.py --own RULES.py OUT.json   (a checker of CraftOffice's own, such as
       extra/lightproof_ro_craftoffice.py: `dic`, `options` and `defaults` in one file)

EXTRA.py (extra/lightproof_hu_craftoffice.py) holds CraftOffice's own rules in the same format;
they follow LibreOffice's.

Each rule: {"re": pattern, "ci": case-insensitive, "rep": suggestion template or expression,
"msg": message, "cond": expression or null}. The conditions and the computed suggestions are
Python expressions in Lightproof; they are stored as syntax trees (Python's own parser), which
Writer evaluates with the reference Hunspell engine (analysis, stems, generation). An
expression using anything else stops the conversion, so nothing is silently dropped."""
import ast
import json
import sys

own = sys.argv[1] == "--own"
if own:
    src, out = sys.argv[2:4]
    extra = None
else:
    src, opts_src, impl_src, out = sys.argv[1:5]
    extra = sys.argv[5] if len(sys.argv) > 5 else None
ns = {}
exec(open(src, encoding="utf-8").read(), ns)
xns = {"dic": []}
if extra:
    exec(open(extra, encoding="utf-8").read(), xns)
ons = {}
if not own:
    exec(open(opts_src, encoding="utf-8").read(), ons)

NAMES = {"m", "s", "TEXT", "LOCALE", "re", "str", "abbrev", "paralcap", "option", "morph", "affix", "stem",
         "spell", "suggest", "generate", "word", "wordmin", "measurement", "calc", "suggest_foreign"}


def tree(n):
    if isinstance(n, ast.Expression):
        return tree(n.body)
    if isinstance(n, ast.Constant):
        return {"c": n.value}
    if isinstance(n, ast.Name):
        if n.id not in NAMES:
            raise ValueError(f"name {n.id}")
        return {"n": n.id}
    if isinstance(n, ast.Attribute):
        return {"attr": tree(n.value), "name": n.attr}
    if isinstance(n, ast.Call):
        if n.keywords:
            raise ValueError("keyword arguments")
        return {"call": tree(n.func), "args": [tree(a) for a in n.args]}
    if isinstance(n, ast.Subscript):
        if isinstance(n.slice, ast.Slice):
            if n.slice.step is not None:
                raise ValueError("slice step")
            lo = tree(n.slice.lower) if n.slice.lower else None
            hi = tree(n.slice.upper) if n.slice.upper else None
            return {"slice": tree(n.value), "lo": lo, "hi": hi}
        return {"index": tree(n.value), "i": tree(n.slice)}
    if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add):
        return {"add": [tree(n.left), tree(n.right)]}
    if isinstance(n, ast.BoolOp):
        return {"and" if isinstance(n.op, ast.And) else "or": [tree(v) for v in n.values]}
    if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not):
        return {"not": tree(n.operand)}
    if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
        return {"neg": tree(n.operand)}
    if isinstance(n, ast.Compare):
        if len(n.ops) != 1:
            raise ValueError("chained comparison")
        op = {ast.Eq: "==", ast.NotEq: "!=", ast.In: "in", ast.NotIn: "not in"}[type(n.ops[0])]
        return {"cmp": op, "l": tree(n.left), "r": tree(n.comparators[0])}
    if isinstance(n, (ast.List, ast.Tuple)):
        return {"list": [tree(e) for e in n.elts]}
    raise ValueError(f"syntax {type(n).__name__}")


def expr(text):
    return tree(ast.parse(text.strip(), mode="eval"))


rules = []
for i, r in enumerate(ns["dic"] + xns["dic"]):
    pat, rep, msg, cond, group = r[0], r[1], r[2], r[3], r[4]
    if group != 0:
        raise ValueError(f"rule {i}: group {group}")
    # `(?iu)` marks a rule whose suggestions follow the capital of the match (Lightproof's
    # compile_rules: the pattern itself stays case-sensitive)
    cap = pat.startswith("(?iu)")
    if cap:
        pat = "(?u)" + pat[len("(?iu)"):]
    rule = {"re": pat, "cap": cap, "msg": msg, "cond": expr(cond) if cond else None}
    if isinstance(rep, str) and rep.startswith("="):
        rule["rep_expr"] = expr(rep[1:])
    else:
        rule["rep"] = rep
    if msg.startswith("="):
        raise ValueError(f"rule {i}: computed message")
    rules.append(rule)

if own:
    data = {"source": f"CraftOffice, extra/{src.rsplit('/', 1)[-1]}", "license": "MIT OR Apache-2.0",
            "options": ns["options"], "defaults": ns["defaults"], "rules": rules}
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{out}: {len(rules)} rules", file=sys.stderr)
    sys.exit(0)

# the module-level helpers the rules name: `abbrev`, `paralcap` (regular expressions) and `foreign`
helpers = {}
for node in ast.parse(open(impl_src, encoding="utf-8").read()).body:
    if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
        name, v = node.targets[0].id, node.value
        if name in ("abbrev", "paralcap") and isinstance(v, ast.Call):
            helpers[name] = ast.literal_eval(v.args[0])
        elif name == "foreign":
            helpers[name] = ast.literal_eval(v)
for need in ("abbrev", "paralcap", "foreign"):
    if need not in helpers:
        raise ValueError(f"helper {need} not found")

lang = next(iter(ons["lopts"]))
data = {
    "source": "LibreOffice dictionaries, hu_HU/pythonpath/lightproof_hu_HU.py (Lightproof, László Németh)",
    "license": "MPL 1.1 / GPLv3+ / LGPLv3+",
    "options": ons["lopts"][lang],
    "defaults": ons["lopts_default"][lang],
    "abbrev": helpers["abbrev"],
    "paralcap": helpers["paralcap"],
    "foreign": helpers["foreign"],
    "rules": rules,
}
if extra:
    data["extra"] = f"{len(xns['dic'])} rules at the end: CraftOffice, extra/lightproof_hu_craftoffice.py (MIT OR Apache-2.0)"
with open(out, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
print(f"{out}: {len(rules)} rules", file=sys.stderr)
