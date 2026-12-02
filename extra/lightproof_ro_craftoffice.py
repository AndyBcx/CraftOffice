# CraftOffice: Romanian sentence checker (MIT OR Apache-2.0), in Lightproof's rule format:
# [pattern, suggestion, message, condition, 0]; a suggestion starting with "=" is an expression,
# "|" separates suggestions, "_" is none; the part of the message after " | " is a link.
# Turned into data by `extra/lightproof_rules.py --own`. The rules follow DOOM2 / the Romanian
# Academy's orthography and punctuation norms and mark errors made of right words (or of
# spacing and punctuation), which the spelling check can't see; each one is kept only if it
# marks nothing in LibreOffice's reviewed Romanian translations.
options = ["grammar", "style", "dup", "punct", "spaces", "quot"]
defaults = options

PART = r"(\w+(?:at|ut|it|ât|ăt|as|is|us|ăs|ers|ins|uns|ors|rs|pt|ft|ns))"
dic = [
    # s-a / m-a / i-a / v-a before a past participle: "sa dus" → "s-a dus"
    [r"(?u)\b([Ss])a " + PART + r"\b", r"\1-a \2",
     "Pronumele și auxiliarul se scriu cu cratimă: s-a.", "option(LOCALE, 'grammar') and spell(LOCALE, m.group(2))", 0],
    [r"(?u)\b([Mm])a " + PART + r"\b", r"\1-a \2",
     "Pronumele și auxiliarul se scriu cu cratimă: m-a.", "option(LOCALE, 'grammar') and spell(LOCALE, m.group(2))", 0],
    [r"(?u)\b([Ii])a " + PART + r"\b", r"\1-a \2",
     "Pronumele și auxiliarul se scriu cu cratimă: i-a.", "option(LOCALE, 'grammar') and spell(LOCALE, m.group(2))", 0],
    [r"(?u)\b([Vv])a " + PART + r"\b", r"\1-a \2",
     "Pronumele și auxiliarul se scriu cu cratimă: v-a (va + infinitiv: va pleca).", "option(LOCALE, 'grammar') and spell(LOCALE, m.group(2))", 0],
    # "nici un / nici o" as an adjective: niciun / nicio (DOOM2), not "nici unul, nici doi"
    [r"(?u)\b([Nn])ici (un|o|unui|unei|una|unul|unuia|uneia)\b(?! dată\b)(?![^.;:!?]*,\s*nici\b)", r"= m.group(1) + 'ici' + m.group(2)",
     "Adjectivul și pronumele negativ se scriu legat: niciun, nicio (DOOM2).", "option(LOCALE, 'grammar')", 0],
    # restrictive "decât" in an affirmative sentence: "am decât doi lei" → "am doar doi lei"
    [r"(?u)\b((?i:am|ai|are|avem|aveți|au|este|e|sunt|era|erau|eram|costă|costa|vreau|vrea|vrem|trebuie|rămâne|rămân|mai are|mai am)) decât\b",
     r"\1 doar",
     "„Decât” restrictiv cere o propoziție negativă: „nu am decât” sau „am doar”.",
     r"option(LOCALE, 'grammar') and not re.search(r'(?i)(\bnu\b|\bn-|\bnici\b|\bniciodată\b)[^.;!?]*$', s[:m.start()])", 0],
    # pleonasms
    [r"(?u)\b(urc\w*) (sus)\b", r"\1", "Pleonasm: „urca” înseamnă deja în sus.", "option(LOCALE, 'style')", 0],
    [r"(?u)\b(cobor\w*) (jos)\b", r"\1", "Pleonasm: „coborî” înseamnă deja în jos.", "option(LOCALE, 'style')", 0],
    [r"(?u)\b(reven\w*|revin\w*|reîntoarce\w*|reîntoarse\w*) (înapoi)\b", r"\1", "Pleonasm: „reveni” înseamnă deja înapoi.", "option(LOCALE, 'style')", 0],
    [r"(?u)\b(avans\w*) (înainte)\b", r"\1", "Pleonasm: „avansa” înseamnă deja înainte.", "option(LOCALE, 'style')", 0],
    [r"(?u)\b(cel|cea|cei|cele) mai (optim|optimă|optimi|optime|maxim|maximă|minim|minimă|ideal|ideală|perfect|perfectă|excelent|excelentă)\b", r"\2",
     "Superlativul nu are grade de comparație (cel mai optim → optim).", "option(LOCALE, 'style')", 0],
    [r"(?u)\b(mai|foarte) (superior|superioară|superiori|superioare|inferior|inferioară|inferiori|inferioare|anterior|anterioară|ulterior|ulterioară)\b", r"\2",
     "Comparativ de origine latină: nu primește „mai/foarte”.", "option(LOCALE, 'style')", 0],
    [r"(?u)\b(prevăz\w*|prevăd\w*|prevede\w*) (dinainte)\b", r"\1", "Pleonasm: „a prevedea” înseamnă deja dinainte.", "option(LOCALE, 'style')", 0],
    [r"(?u)\b(colaborare|colaborarea|colaborări|colaborările) (comună|comune)\b", r"\1", "Pleonasm: colaborarea e întotdeauna comună.", "option(LOCALE, 'style')", 0],
    # "într o / dintr un": the shortened preposition joins the article with a hyphen
    [r"(?u)\b([ÎîDdPp](?:ntr|intr|rintr)) (o|un|una|unul|unei|unui|unuia|uneia|altul|alta|alt|altă|acesta|aceasta|asta|ăsta)\b",
     r"\1-\2", "Forma scurtă a prepoziției se leagă prin cratimă: într-o, dintr-un, printr-o.", "option(LOCALE, 'grammar')", 0],
    # "pe care" for a direct object: "dosarul care l-ați selectat" → "pe care l-ați selectat"
    [r"(?u)(?<![Pp]e )\b([Cc])are (l|o|i|le|ne|v|m)-(am|ai|ați)\b",
     r"pe \1are \2-\3", "Complementul direct cere „pe care”: „pe care l-ați selectat”.", "option(LOCALE, 'grammar')", 0],
    # "fiind că" opening a clause: the conjunction is fiindcă
    [r"(?u)(?:(?<=^)|(?<=[,;] ))([Ff])iind că\b",
     r"\1iindcă", "Conjuncția se scrie legat: fiindcă.", "option(LOCALE, 'grammar')", 0],
    # "odată cu" (at the same time as) / "încă o dată" (once more)
    [r"(?u)\b([Oo]) dată cu\b", r"\1dată cu", "Locuțiunea „odată cu” (în același timp cu) se scrie legat.", "option(LOCALE, 'grammar')", 0],
    [r"(?u)\b([Îî]ncă|[Mm]ai mult de|[Mm]ai mult decât|[Nn]ici măcar) odată\b", r"\1 o dată",
     "Numeralul („o singură dată”) se scrie în două cuvinte: încă o dată.", "option(LOCALE, 'grammar')", 0],
    # "numai" (only) for "nu mai" (no longer) before a verb: "numai pot" → "nu mai pot"
    [r"(?u)\b([Nn])umai (vreau|vrei|vrea|vrem|vreți|vor|pot|poți|poate|putem|puteți|știu|știi|știe|știm|știți|merge|există|funcționează|contează|văd|vede|vine|vin|găsesc|găsește)\b",
     r"\1u mai \2", "Sens de „nu … mai mult”: nu mai.", "option(LOCALE, 'grammar')", 0],
    # "mai mare de cât" in a comparison: decât
    [r"(?u)\b([Mm]ai \w+) de cât\b", r"\1 decât", "În comparații: decât.", "option(LOCALE, 'grammar')", 0],
    # a clitic pronoun after its verb joins it with a hyphen: "spune mi" → "spune-mi"
    [r"(?u)\b(\w+) (mi|ți)\b(?!-)(?! (?:se|s-|le|l-|o|i|l|le-|o-)\b)",
     r"\1-\2", "Pronumele neaccentuat se leagă de verb prin cratimă: spune-mi, dă-mi.",
     "option(LOCALE, 'grammar') and not re.match('(?i)(și|nu|ce|cum|cine|când|unde|dacă|să|că|de|pe|la|în|dar|iar|mai|tot|doar|numai|nici|ori|sau|care)$', m.group(1))", 0],
    # "iar" joining two clauses takes a comma: "Ion pleacă iar ea rămâne" → "Ion pleacă, iar ea rămâne"
    [r"(?u)(\w) iar (eu|tu|el|ea|noi|voi|ei|ele|acesta|aceasta|aceștia|acestea|celălalt|cealaltă|ceilalți|celelalte|restul)\b",
     r"\1, iar \2", "Conjuncția adversativă „iar” se desparte prin virgulă.", "option(LOCALE, 'punct')", 0],
    # more pleonasms
    [r"(?u)\b(colabor\w*|coopera\w*|cooperez\w*|conlucr\w*) (împreună)\b", r"\1", "Pleonasm: colaborarea înseamnă deja lucru împreună.", "option(LOCALE, 'style')", 0],
    [r"(?u)\b(repet\w*|relu\w*|reîncep\w*) (din nou)\b", r"\1", "Pleonasm: „a repeta / a relua” înseamnă deja din nou.", "option(LOCALE, 'style')", 0],
    [r"(?u)\b(ieș\w*|ies|iese|ieșim|ieșiți|ieși) (afară)\b", r"\1", "Pleonasm: „a ieși” înseamnă deja afară.", "option(LOCALE, 'style')", 0],
    [r"(?u)\b(intr\w*) (înăuntru)\b", r"\1", "Pleonasm: „a intra” înseamnă deja înăuntru.", "option(LOCALE, 'style')", 0],
    [r"(?u)\b(întoarce\w*|întors\w*|întoarse\w*) (înapoi)\b", r"\1", "Pleonasm: „a se întoarce” înseamnă deja înapoi.", "option(LOCALE, 'style')", 0],
    # "ci" is always preceded by a comma (nu …, ci …)
    [r"(?u)(\w) ci\b(?! (?:și|că)\b)", r"\1, ci", "Conjuncția adversativă „ci” se desparte prin virgulă.", "option(LOCALE, 'punct')", 0],
    # "dar" linking clauses takes a comma, not the noun "un dar"
    [r"(?u)\b(\w+) dar\b", r"\1, dar", "Conjuncția adversativă „dar” se desparte prin virgulă.",
     "option(LOCALE, 'punct') and not re.match('(?i)(un|ca|în|de|drept|cu|al|cel|acest|alt|primul|ultimul|și|sau|nu|ci|iar|ori)$', m.group(1))", 0],
    # a word repeated
    [r"(?u)(?<![-\w])(\w+) \1(?![-\w])", r"\1", "Cuvânt repetat.",
     "option(LOCALE, 'dup') and not re.match('(?i)(nu|da|foarte|mai|încet|tare|ha|hai|pa|bla|cuc|tic|tac|ce|cine)$', m.group(1))", 0],
    [r"(?u)(?<![-\w])([A-ZĂÂÎȘȚ]\w*) (\w+)(?![-\w])", "_", "Cuvânt repetat.",
     "option(LOCALE, 'dup') and m.group(1).lower() == m.group(2) and not re.match('(?i)(nu|da|foarte|mai)$', m.group(2))", 0],
    # spacing and punctuation
    [r"(?u)(\w) +([,;:!?])(?![\w])", r"\1\2", "Fără spațiu înaintea semnului de punctuație.", "option(LOCALE, 'spaces')", 0],
    [r"(?u)(\w) +\.(?![.\w])", r"\1.", "Fără spațiu înaintea punctului.", "option(LOCALE, 'spaces')", 0],
    [r"(?u)([a-zăâîșțA-ZĂÂÎȘȚ]{2,})([,;])([a-zăâîșțA-ZĂÂÎȘȚ]{2,})", r"\1\2 \3", "Lipsește spațiul după semnul de punctuație.", "option(LOCALE, 'spaces')", 0],
    [r"(?u)(\S)  +(?=\S)", r"\1 ", "Spații în plus.", "option(LOCALE, 'spaces')", 0],
    [r"(?u)(?<![\w.,])(\d+(?:,\d+)?)(kg|mg|km|cm|mm|ml|kW|kWh|Hz|kHz|MHz|GHz|kB|MB|GB|TB|lei)\b", r"\1 \2",
     "Între număr și unitatea de măsură se pune spațiu.", "option(LOCALE, 'spaces')", 0],
    [r"(?u)(?<![\w\"])\"([^\"\n]{1,200})\"(?![\w\"])", r"„\1”", "Ghilimelele românești: „…”.", "option(LOCALE, 'quot')", 0],
    [r"(?u)(\w) - (\w)", r"\1 – \2", "Linia de pauză se scrie cu linie (–), nu cu cratimă.", "option(LOCALE, 'punct')", 0],
]
