#!/usr/bin/env python3
"""LibreOffice's Hungarian and Romanian AutoCorrect lists as acor_*.dat files (zips, as an
installed LibreOffice has them) for the package's `szotarak` folder, where Writer finds them.
Usage: acor_lists.py OUTDIR [DICT_DIR]  (pinned by LO_CORE_REF)

With DICT_DIR (the Hunspell dictionaries and word frequencies, see extra/acor_accents.py),
CraftOffice's entries that put back missing accents follow LibreOffice's in DocumentList.xml;
where both have an entry for the same word, LibreOffice's stays."""
import html
import io
import os
import re
import sys
import urllib.request
import zipfile

out = sys.argv[1]
dict_dir = sys.argv[2] if len(sys.argv) > 2 else None
os.makedirs(out, exist_ok=True)


def with_accents(xml, lang):
    """LibreOffice's DocumentList.xml with CraftOffice's accent entries added at its end."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import acor_accents

    text = xml.decode("utf-8")
    have = {html.unescape(m) for m in re.findall(r'block-list:abbreviated-name="([^"]*)"', text)}
    try:
        made = acor_accents.entries(dict_dir, lang)
    except FileNotFoundError as e:
        print(f"autocorr {lang}: no accent entries ({e})", file=sys.stderr)
        return xml
    pairs = [(a, b) for a, b in made if a not in have and a.capitalize() not in have]
    lines = "".join(
        f'  <block-list:block block-list:abbreviated-name="{html.escape(a)}" block-list:name="{html.escape(b)}"/>\n'
        for a, b in pairs
    )
    end = text.rindex("</block-list:block-list>")
    print(f"autocorr {lang}: {len(pairs)} accent entries added (CraftOffice)", file=sys.stderr)
    return (text[:end] + lines + text[end:]).encode("utf-8")


CORE = "https://raw.githubusercontent.com/LibreOffice/core/" + os.environ["LO_CORE_REF"]
for lang, tag in [("hu", "hu-HU"), ("ro", "ro-RO")]:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name in ["DocumentList.xml", "SentenceExceptList.xml", "WordExceptList.xml"]:
            try:
                with urllib.request.urlopen(f"{CORE}/extras/source/autocorr/lang/{lang}/{name}", timeout=120) as r:
                    data = r.read()
            except Exception as e:
                print(f"autocorr {lang}/{name}: {e}", file=sys.stderr)
                continue
            if name == "DocumentList.xml" and dict_dir:
                data = with_accents(data, lang)
            z.writestr(name, data)
    path = os.path.join(out, f"acor_{tag}.dat")
    with open(path, "wb") as f:
        f.write(buf.getvalue())
    print(f"{path}: {len(buf.getvalue())} bytes", file=sys.stderr)
