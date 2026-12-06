#!/usr/bin/env python3
"""Hungarian and Romanian language data built into Writer for the browser and Android.

Usage: writer_langdata.py PROOF_DICTS_DIR ENGINE_LANGDATA_DIR

- hyphenation: LibreOffice's hyph_hu_HU.dic / hyph_ro_RO.dic as plain Liang patterns
  (charset and keyword lines, comments and the non-standard `ssz/sz=sz,1,3` patterns dropped)
  -> PROOF_DICTS_DIR/hyph_{hu,ro}.pat.z  (craft-proof, extra/craft-proof-desktop.patch)
- word frequencies (hermitdave/FrequencyWords, FREQ_REF) for ordering the spelling suggestions
  -> PROOF_DICTS_DIR/{hu_HU,ro_RO}.freq.z  (empty without FREQ_REF)
- thesaurus: th_hu_HU_v2.dat / th_ro_RO_v2.dat (MyThes), expanded by extra/thesaurus_merge.py
  (two-way synonyms; the Romanian WordNet and the Wiktionary-derived Hungarian wordnet, pinned
  by OMW_REF) -> ENGINE_LANGDATA_DIR/th_{hu,ro}.z
- AutoCorrect: LibreOffice's autocorr lists (DocumentList, SentenceExceptList, WordExceptList)
  zipped like an acor_*.dat -> ENGINE_LANGDATA_DIR/acor_{hu,ro}.z  (extra/wordcraft-4.patch);
  with FREQ_REF set and libhunspell installed, CraftOffice's entries that put back missing
  accents (extra/acor_accents.py) follow LibreOffice's, as on the desktop (extra/acor_lists.py)

Everything is zlib-compressed. Pinned by LO_DICT_REF (LibreOffice/dictionaries), LO_CORE_REF
(LibreOffice/core), OMW_REF and FREQ_REF (hermitdave/FrequencyWords)."""
import io
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
import zlib

proof_dir, engine_dir = sys.argv[1], sys.argv[2]
os.makedirs(proof_dir, exist_ok=True)
os.makedirs(engine_dir, exist_ok=True)
DICT = "https://raw.githubusercontent.com/LibreOffice/dictionaries/" + os.environ["LO_DICT_REF"]
CORE = "https://raw.githubusercontent.com/LibreOffice/core/" + os.environ["LO_CORE_REF"]


def get(url):
    with urllib.request.urlopen(url, timeout=120) as r:
        return r.read()


def put(path, data):
    z = zlib.compress(data, 9)
    with open(path, "wb") as f:
        f.write(z)
    print(f"{path}: {len(data)} -> {len(z)} bytes", file=sys.stderr)


def liang(text):
    out = []
    for n, line in enumerate(text.splitlines()):
        line = line.split("%", 1)[0].strip()
        if not line or n == 0:
            continue
        for tok in line.split():
            if "/" in tok or "-" in tok or re.fullmatch(r"[A-Z_0-9]+", tok):
                continue
            out.append(tok)
    return ("\n".join(out) + "\n").encode("utf-8")


for lang, path in [("hu", "hu_HU/hyph_hu_HU.dic"), ("ro", "ro/hyph_ro_RO.dic")]:
    put(os.path.join(proof_dir, f"hyph_{lang}.pat.z"), liang(get(f"{DICT}/{path}").decode("utf-8", "replace")))

FREQ = "https://raw.githubusercontent.com/hermitdave/FrequencyWords/" + os.environ.get("FREQ_REF", "") + "/content/2018"

# the word frequencies the desktop keeps beside the dictionaries (`word count` lines), for craft-proof
# to order its suggestions by: closest first, then the more frequent word
for lang, base in [("hu", "hu_HU"), ("ro", "ro_RO")]:
    put(os.path.join(proof_dir, f"{base}.freq.z"), get(f"{FREQ}/{lang}/{lang}_50k.txt") if os.environ.get("FREQ_REF") else b"")

OMW = "https://raw.githubusercontent.com/omwn/omw-data/" + os.environ["OMW_REF"] + "/wns/"
# the Romanian WordNet (RACAI) and the Wiktionary-derived Hungarian wordnet (Bond & Foster), CC BY-SA
OMW_TAB = {"ro": "ron/wn-data-ron.tab", "hu": "wikt/wn-wikt-hun.tab"}
with tempfile.TemporaryDirectory() as tmp:
    for lang, path, dic in [("hu", "hu_HU/th_hu_HU_v2.dat", "hu_HU/hu_HU.dic"), ("ro", "ro/th_ro_RO_v2.dat", "ro/ro_RO.dic")]:
        src, out, d, a = (os.path.join(tmp, f"{lang}.{x}") for x in ("in", "out", "dic", "aff"))
        open(src, "wb").write(get(f"{DICT}/{path}"))
        open(d, "wb").write(get(f"{DICT}/{dic}"))
        args = [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "thesaurus_merge.py"), src, out, "--dic", d]
        omw = os.path.join(tmp, f"{lang}.tab")
        open(omw, "wb").write(get(OMW + OMW_TAB[lang]))
        args += ["--omw", omw]
        if lang == "hu":
            # the lemmas through the spelling check where libhunspell is installed, else the stems
            open(a, "wb").write(get(f"{DICT}/{dic[:-4]}.aff"))
            args += ["--aff", a, "--drop-narrower", "--confirm"]
        subprocess.run(args, check=True)
        put(os.path.join(engine_dir, f"th_{lang}.z"), open(out, "rb").read())



def accent_entries(lang):
    """CraftOffice's accent-restoring AutoCorrect entries, or [] without FREQ_REF / libhunspell."""
    if not os.environ.get("FREQ_REF"):
        return []
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import acor_accents
    import ctypes.util
    if not (ctypes.util.find_library("hunspell-1.7") or ctypes.util.find_library("hunspell")):
        print(f"autocorr {lang}: no libhunspell, no accent entries", file=sys.stderr)
        return []
    base = {"hu": "hu_HU", "ro": "ro_RO"}[lang]
    lo = {"hu": "hu_HU/hu_HU", "ro": "ro/ro_RO"}[lang]
    with tempfile.TemporaryDirectory() as d:
        for ext in ("aff", "dic"):
            open(os.path.join(d, f"{base}.{ext}"), "wb").write(get(f"{DICT}/{lo}.{ext}"))
        # FrequencyWords' "word count" lines, as the desktop's dictionaries job keeps them
        open(os.path.join(d, f"{base}.freq"), "wb").write(get(f"{FREQ}/{lang}/{lang}_50k.txt"))
        return acor_accents.entries(d, lang)


def with_accents(xml, lang):
    import html
    text = xml.decode("utf-8")
    have = {html.unescape(m) for m in re.findall(r'block-list:abbreviated-name="([^"]*)"', text)}
    pairs = [(a, b) for a, b in accent_entries(lang) if a not in have and a.capitalize() not in have]
    if not pairs:
        return xml
    lines = "".join(
        f'  <block-list:block block-list:abbreviated-name="{html.escape(a)}" block-list:name="{html.escape(b)}"/>\n'
        for a, b in pairs
    )
    end = text.rindex("</block-list:block-list>")
    print(f"autocorr {lang}: {len(pairs)} accent entries added (CraftOffice)", file=sys.stderr)
    return (text[:end] + lines + text[end:]).encode("utf-8")


for lang in ["hu", "ro"]:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name in ["DocumentList.xml", "SentenceExceptList.xml", "WordExceptList.xml"]:
            try:
                data = get(f"{CORE}/extras/source/autocorr/lang/{lang}/{name}")
                if name == "DocumentList.xml":
                    data = with_accents(data, lang)
                z.writestr(name, data)
            except Exception as e:  # a language without one of the lists
                print(f"autocorr {lang}/{name}: {e}", file=sys.stderr)
    put(os.path.join(engine_dir, f"acor_{lang}.z"), buf.getvalue())
