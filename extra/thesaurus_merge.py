#!/usr/bin/env python3
"""CraftOffice: LibreOffice's Hungarian / Romanian thesaurus (MyThes .dat), expanded.

Usage: thesaurus_merge.py LO_TH.dat OUT.dat [--omw WORDNET.tab]... [--dic X.dic [--aff X.aff]]
                          [--drop-narrower] [--confirm]

- every synonym relation is made two-way: when `A` lists `B` in a meaning of at most
  TWO_WAY_MAX words, `B` gets `A` (in one meaning per part of speech, of at most MAX_SYNS words).
  LibreOffice's thesauri list many words only one way (`parány` → `részecske`, but `részecske`
  has no `parány`); a word found only on the right side had no synonyms at all. Only small
  meanings count: a long list (`mașină` → … `locomotivă`, `sobă`) is a loose field, not synonyms
  of each other;
- `--omw`: the Romanian WordNet (RACAI, CC BY-SA, as the Open Multilingual Wordnet publishes it,
  omwn/omw-data `wns/ron/wn-data-ron.tab`) adds each synset of 2 to OMW_MAX lemmas as a meaning of
  each of them; a lemma whose words the spelling dictionary (`--dic`, its stems) does not know
  is left out (the data has glued phrases such as `casetăpentrubani`). `--omw` may be given more
  than once: for Hungarian, the Wiktionary-derived wordnet (Bond & Foster 2013, CC BY-SA, omw-data
  `wns/wikt/wn-wikt-hun.tab`), whose synsets group the Hungarian translations of one English
  Wiktionary sense;
- `--drop-narrower`: a WordNet lemma that is another one with a part put before it (`autógumi`
  under `gumi`, `osztályterem` under `terem`) is not offered for it: in the translation-derived
  Hungarian data these are kinds of the thing, not synonyms (Hungarian verbal prefixes excepted);
- `--confirm`: a WordNet pair whose two words are both headwords of LibreOffice's thesaurus is
  used only if there they share a synonym. When LibreOffice lists both words and doesn't link
  them, the translation-derived Hungarian data is mostly wrong (`durva` / `rövid`, `kefe` /
  `seprű`): on a hand-checked sample of 180 added pairs this took the right ones from 84% to 90%,
  keeping 88% of them; the pairs with a word LibreOffice lacks are 90% right;
- `--aff`: with it a lemma must pass the spelling check (libhunspell through ctypes), not only be
  a stem in the .dic: Hungarian compounds (`forráskód`, `tejcukor`) are rarely stems. Without
  libhunspell the stems are used.

The output is MyThes text (UTF-8), the format Writer reads (`th_*.dat`). Antonyms (`≠ …`), notes
in brackets and the Hungarian name days are kept as they are but are not made two-way.
Pinned in CI by LO_DICT_REF and OMW_REF (.github/workflows)."""
import collections
import ctypes
import ctypes.util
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


VERB_PREFIXES = ("meg", "el", "ki", "be", "fel", "föl", "le", "át", "össze", "vissza", "szét", "rá", "oda", "ide",
                 "hozzá", "hátra", "előre", "fölé", "alá")


def narrower(a, b):
    """Whether one lemma is the other with a part put before it (`autógumi`, `osztályterem`,
    `távolsági busz` under `gumi`, `terem`, `busz`): a kind of it, not a synonym. A Hungarian
    verbal prefix (`megváltozik` / `változik`) doesn't count."""
    if len(a) < len(b):
        a, b = b, a
    if a == b + "nő":  # táncosnő under táncos: the female one
        return True
    if a == b or not a.endswith(b):
        return False
    head = a[: -len(b)].rstrip(" -")
    return head not in VERB_PREFIXES


def speller(aff, dic):
    """libhunspell's spell check of one word, or None when the library is missing."""
    name = ctypes.util.find_library("hunspell-1.7") or ctypes.util.find_library("hunspell")
    for cand in ([name] if name else []) + ["libhunspell-1.7.so.0", "libhunspell-1.7.so", "libhunspell.so"]:
        try:
            lib = ctypes.CDLL(cand)
            break
        except OSError:
            continue
    else:
        return None
    lib.Hunspell_create.restype = ctypes.c_void_p
    lib.Hunspell_create.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
    lib.Hunspell_spell.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
    h = lib.Hunspell_create(aff.encode(), dic.encode())
    return lambda w: bool(lib.Hunspell_spell(h, w.encode("utf-8")))


def main():
    src, dst = sys.argv[1], sys.argv[2]
    arg = lambda k: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else None
    omws = [sys.argv[i + 1] for i, a in enumerate(sys.argv[:-1]) if a == "--omw"]
    dic, aff = arg("--dic"), arg("--aff")
    drop_narrower = "--drop-narrower" in sys.argv
    confirm = "--confirm" in sys.argv
    known = None
    if dic:
        known = set()
        for line in open(dic, encoding="utf-8", errors="replace").read().split("\n")[1:]:
            w = line.split("/", 1)[0].strip()
            if w:
                known.add(w.lower())
    spell = speller(aff, dic) if aff and dic else None
    if aff and dic and spell is None:
        print("thesaurus_merge: no libhunspell, WordNet lemmas are checked against the stems", file=sys.stderr)

    def word_ok(lemma):
        if len(lemma) < 2:
            return False
        if spell is not None:
            return all(spell(t) for t in lemma.split())
        return known is None or all(t.lower() in known for t in lemma.split())
    th = parse(src)
    own = {w: len(s) for w, s in th.items()}
    sets = {w: [{c for c in (clean(x) for x in syns) if c} | {w} for _, syns in s] for w, s in th.items()}
    # LibreOffice's own synonyms of each word, both ways (for --confirm)
    lo_nb = collections.defaultdict(set)
    for w, ss in sets.items():
        for st in ss:
            lo_nb[w] |= st - {w}
            for c in st - {w}:
                lo_nb[c].add(w)

    def confirmed(a, b):
        return not confirm or a not in lo_nb or b not in lo_nb or bool(lo_nb[a] & lo_nb[b])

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
    for omw in omws:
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
            ls = [l for l in ls if word_ok(l)]
            if not 2 <= len(ls) <= OMW_MAX:
                continue
            pos = OMW_POS.get(sid.rsplit("-", 1)[-1], "-")
            for w in ls:
                added_omw += add(w, pos, [x for x in ls if x != w and not (drop_narrower and narrower(x, w)) and confirmed(w, x)])

    # two-way: B gets A, in one meaning per part of speech
    back = collections.defaultdict(lambda: collections.defaultdict(list))
    for word, senses in list(th.items()):
        for pos, syns in list(senses):
            if pos.startswith("(névnap)"):
                continue
            cs = [c for c in (clean(x) for x in syns) if c and c != word]
            if len(cs) > TWO_WAY_MAX:
                continue
            if known is not None and not word_ok(word):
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
