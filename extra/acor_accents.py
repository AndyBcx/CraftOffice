#!/usr/bin/env python3
"""AutoCorrect entries that put back missing accents in Hungarian and Romanian, for Writer's
acor_*.dat lists (extra/acor_lists.py merges them after LibreOffice's own entries).

Usage: acor_accents.py DICT_DIR LANG [OUT.tsv]      (LANG: hu or ro)

DICT_DIR holds LibreOffice's Hunspell dictionary (hu_HU.aff/.dic, ro_RO.aff/.dic) and the word
frequency list (hu_HU.freq, ro_RO.freq: hermitdave/FrequencyWords, pinned by FREQ_REF), as the
dictionaries job puts them in `szotarak`. Needs libhunspell (Debian/Ubuntu: libhunspell-1.7-0);
an English Hunspell dictionary (hunspell-en-us) is used if present.

An entry "unaccented → accented" is made only when it can't change a right word:
- the accented word is in the frequency list (at least MIN_COUNT times) and Hunspell accepts it;
- the unaccented form is not a word (Hunspell rejects it in lowercase and capitalised, and
  English rejects it, so English words in a Hungarian or Romanian text stay);
- of every way of putting accents on the unaccented form, Hunspell accepts exactly one (so
  "kerek" stays: kerek, kerék, kérek are all words).
Hungarian also gets the ô/õ and û/ũ forms of ő and ű (Latin-1 keyboards and fonts) and Romanian
the cedilla forms ş/ţ of ș/ț (old keyboards), which are never right.
The output is deterministic: sorted, one "from<TAB>to" line per entry."""
import ctypes
import ctypes.util
import itertools
import os
import sys

MIN_COUNT = 30
MAX_FORMS = 4096

# accentable letter -> its forms (the plain letter first)
FORMS = {
    "hu": {"a": "aá", "e": "eé", "i": "ií", "o": "oóöő", "u": "uúüű"},
    "ro": {"a": "aăâ", "i": "iî", "s": "sș", "t": "tț"},
}
STRIP = {
    "hu": str.maketrans("áéíóöőúüű", "aeiooouuu"),
    "ro": str.maketrans("ăâîșțşţ", "aaistst"),
}
CEDILLA = str.maketrans("şţŞŢ", "șțȘȚ")


def load_lib():
    for name in [ctypes.util.find_library("hunspell-1.7"), ctypes.util.find_library("hunspell"),
                 "libhunspell-1.7.so.0", "libhunspell.so"]:
        if not name:
            continue
        try:
            lib = ctypes.CDLL(name)
        except OSError:
            continue
        lib.Hunspell_create.restype = ctypes.c_void_p
        lib.Hunspell_create.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
        lib.Hunspell_spell.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        return lib
    sys.exit("acor_accents: libhunspell not found")


class Speller:
    def __init__(self, lib, base):
        self.lib = lib
        self.h = lib.Hunspell_create((base + ".aff").encode(), (base + ".dic").encode())
        self.cache = {}

    def ok(self, w):
        r = self.cache.get(w)
        if r is None:
            r = self.cache[w] = bool(self.lib.Hunspell_spell(self.h, w.encode("utf-8")))
        return r


def forms(plain, table):
    slots = [table.get(c, c) for c in plain]
    n = 1
    for s in slots:
        n *= len(s)
        if n > MAX_FORMS:
            return None
    return ("".join(p) for p in itertools.product(*slots))


def entries(dict_dir, lang):
    lib = load_lib()
    base = os.path.join(dict_dir, "hu_HU" if lang == "hu" else "ro_RO")
    sp = Speller(lib, base)
    en = None
    for d in [dict_dir, "/usr/share/hunspell", "/usr/share/myspell", "/usr/share/myspell/dicts"]:
        if os.path.exists(os.path.join(d, "en_US.dic")):
            en = Speller(lib, os.path.join(d, "en_US"))
            break
    if en is None:
        print("acor_accents: no English dictionary, English words not excluded", file=sys.stderr)
    words = {}
    with open(base + ".freq", encoding="utf-8") as f:
        for line in f:
            parts = line.split()
            if len(parts) != 2 or not parts[1].isdigit() or int(parts[1]) < MIN_COUNT:
                continue
            w = parts[0].translate(CEDILLA) if lang == "ro" else parts[0]
            words[w] = words.get(w, 0) + int(parts[1])
    table, strip = FORMS[lang], STRIP[lang]
    out = {}
    for w in sorted(words, key=lambda x: (-words[x], x)):
        if not w.isalpha() or w != w.lower() or not sp.ok(w):
            continue
        plain = w.translate(strip)
        if plain == w or len(plain) < 2 or plain in out:
            continue
        if sp.ok(plain) or sp.ok(plain.capitalize()) or (en and (en.ok(plain) or en.ok(plain.capitalize()))):
            continue
        cands = forms(plain, table)
        if cands is None:
            continue
        good = [c for c in cands if sp.ok(c)]
        if good == [w]:
            out[plain] = w
    # forms that are never right: Hungarian ô/õ/û/ũ, Romanian cedillas
    extra = {}
    for w in words:
        if not w.isalpha() or w != w.lower() or not sp.ok(w):
            continue
        if lang == "hu" and ("ő" in w or "ű" in w):
            for a, b in [("ô", "û"), ("õ", "ũ")]:
                v = w.replace("ő", a).replace("ű", b)
                extra.setdefault(v, w)
        if lang == "ro" and ("ș" in w or "ț" in w):
            extra.setdefault(w.replace("ș", "ş").replace("ț", "ţ"), w)
    for k, v in extra.items():
        out.setdefault(k, v)
    return sorted(out.items())


def main():
    dict_dir, lang = sys.argv[1], sys.argv[2]
    if lang not in FORMS:
        sys.exit("LANG: hu or ro")
    pairs = entries(dict_dir, lang)
    text = "".join(f"{a}\t{b}\n" for a, b in pairs)
    if len(sys.argv) > 3:
        with open(sys.argv[3], "w", encoding="utf-8") as f:
            f.write(text)
    else:
        sys.stdout.write(text)
    print(f"acor_accents {lang}: {len(pairs)} entries", file=sys.stderr)


if __name__ == "__main__":
    main()
