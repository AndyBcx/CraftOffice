#!/usr/bin/env python3
"""CraftOffice: LibreOffice's Hungarian / Romanian thesaurus (MyThes .dat), expanded.

Usage: thesaurus_merge.py LO_TH.dat OUT.dat [--omw wn-data-ron.tab --dic ro_RO.dic]

- every synonym relation is made two-way: when `A` lists `B` in a meaning of at most
  TWO_WAY_MAX words, `B` gets `A` (in one meaning per part of speech, of at most MAX_SYNS words).
  LibreOffice's thesauri list many words only one way (`parány` → `részecske`, but `részecske`
  has no `parány`); a word found only on the right side had no synonyms at all. Only small
  meanings count: a long list (`mașină` → … `locomotivă`, `sobă`) is a loose field, not synonyms
  of each other;
- `--omw`: the Romanian WordNet (RACAI, CC BY-SA, as the Open Multilingual Wordnet publishes it,
  omwn/omw-data `wns/ron/wn-data-ron.tab`) adds each synset of 2 to OMW_MAX lemmas as a meaning of
  each of them; a lemma whose words the spelling dictionary (`--dic`, its stems) does not know
  is left out (the data has glued phrases such as `casetăpentrubani`).

The output is MyThes text (UTF-8), the format Writer reads (`th_*.dat`). Antonyms (`≠ …`), notes
in brackets and the Hungarian name days are kept as they are but are not made two-way.
Pinned in CI by LO_DICT_REF and OMW_REF (.github/workflows)."""
import collections
import sys

MAX_SENSES = 8       # meanings one word may get from WordNet (its own are all kept)
MAX_SYNS = 12        # words in one added meaning
TWO_WAY_MAX = 8      # the longest meaning whose words are made two-way
OMW_MAX = 8          # the largest WordNet synset used
OMW_POS = {"n": "(subst)", "v": "(verb)", "a": "(adj)", "s": "(adj)", "r": "(adv)"}


def parse(path):
    lines = open(path, encoding="utf-8", errors="replace").read().split("\n")
    out = collections.OrderedDict()
    i = 1
    while i < len(lines):
        head = lines[i]
        i += 1
        word, sep, n = head.rpartition("|")
        if not sep or not n.strip().isdigit():
            continue
        senses = out.setdefault(word.strip(), [])
        for _ in range(int(n)):
            if i >= len(lines):
                break
            pos, _, rest = lines[i].partition("|")
            i += 1
            syns = [s for s in rest.split("|") if s.strip()]
            senses.append((pos, syns))
    return out


def clean(s):
    """A synonym as a plain word or phrase, or None for an antonym or an annotated one."""
    s = s.strip()
    if not s or s.startswith("≠") or "(" in s or ")" in s:
        return None
    return s


def main():
    src, dst = sys.argv[1], sys.argv[2]
    arg = lambda k: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else None
    omw, dic = arg("--omw"), arg("--dic")
    known = None
    if dic:
        known = set()
        for line in open(dic, encoding="utf-8", errors="replace").read().split("\n")[1:]:
            w = line.split("/", 1)[0].strip()
            if w:
                known.add(w.lower())
    th = parse(src)
    own = {w: len(s) for w, s in th.items()}
    sets = {w: [{c for c in (clean(x) for x in syns) if c} | {w} for _, syns in s] for w, s in th.items()}

    def add(word, pos, syns):
        syns = [s for s in dict.fromkeys(syns) if s != word][:MAX_SYNS]
        if not syns:
            return False
        have = sets.setdefault(word, [])
        new = set(syns) | {word}
        if any(new <= h for h in have):
            return False
        if len(th.get(word, [])) - own.get(word, 0) >= MAX_SENSES:
            return False
        th.setdefault(word, []).append((pos, syns))
        have.append(new)
        return True

    added_omw = 0
    if omw:
        lemmas = collections.defaultdict(list)
        for line in open(omw, encoding="utf-8"):
            if line.startswith("#"):
                continue
            cols = line.rstrip("\n").split("\t")
            if len(cols) >= 3 and cols[1].endswith(":lemma"):
                lemma = cols[2].replace("_", " ").strip()
                if lemma and lemma not in lemmas[cols[0]]:
                    lemmas[cols[0]].append(lemma)
        for sid, ls in sorted(lemmas.items()):
            if known is not None:
                ls = [l for l in ls if all(t.lower() in known for t in l.split())]
            if not 2 <= len(ls) <= OMW_MAX:
                continue
            pos = OMW_POS.get(sid.rsplit("-", 1)[-1], "-")
            for w in ls:
                added_omw += add(w, pos, [x for x in ls if x != w])

    # two-way: B gets A, in one meaning per part of speech
    back = collections.defaultdict(lambda: collections.defaultdict(list))
    for word, senses in list(th.items()):
        for pos, syns in list(senses):
            if pos.startswith("(névnap)"):
                continue
            cs = [c for c in (clean(x) for x in syns) if c and c != word]
            if len(cs) > TWO_WAY_MAX:
                continue
            if known is not None and not all(t.lower() in known for t in word.split()):
                continue
            for b in cs:
                if not any(word in h for h in sets.get(b, [])):
                    back[b][pos].append(word)
    added_rev = 0
    for b, by_pos in back.items():
        for pos, words in by_pos.items():
            words = list(dict.fromkeys(words))[:MAX_SYNS]
            th.setdefault(b, []).append((pos, words))
            sets.setdefault(b, []).append(set(words) | {b})
            added_rev += len(words)

    with open(dst, "w", encoding="utf-8") as f:
        f.write("UTF-8\n")
        for word in sorted(th, key=lambda w: (w.lower(), w)):
            senses = th[word]
            f.write(f"{word}|{len(senses)}\n")
            for pos, syns in senses:
                f.write(pos + "|" + "|".join(syns) + "\n")
    pairs = sum(len({c for _, s in v for c in s}) for v in th.values())
    print(f"{dst}: {len(own)} -> {len(th)} words, +{added_omw} WordNet and +{added_rev} two-way synonyms, {pairs} synonym pairs",
          file=sys.stderr)


if __name__ == "__main__":
    main()
