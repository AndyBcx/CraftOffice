# CraftOffice: Hungarian sentence-checker rules added to LibreOffice's Lightproof rules
# (MIT OR Apache-2.0). Same format as lightproof_hu_HU.py: [pattern, suggestion, message,
# condition, 0]; a suggestion starting with "=" is an expression, "|" separates suggestions, the
# part of the message after " | " is a link. Conditions use only what extra/lightproof_rules.py
# converts (no `if … else`, no `<`/`>`), and each rule names its option group, so Writer's
# switches cover it. They mark errors made of right words, which the spelling check can't see.
AKH = "https://helyesiras.mta.hu/helyesiras/default/akh12"
VAN = (r"(vagyok|van|vagyunk|vagytok|vannak|voltam|voltál|volt|voltunk|voltatok|voltak|lakom|lakik|"
       r"lakunk|laknak|élek|él|élünk|élnek|dolgozom|dolgozik|dolgozunk|dolgoznak|maradok|marad|maradunk|"
       r"maradnak|tartózkodik|tartózkodnak|található|találhatók|találhatóak)")
MEGY = (r"(megyek|mész|megy|megyünk|mentek|mennek|mentem|mentél|ment|mentünk|mentetek|mentek|elmegyek|"
        r"elmész|elmegy|elmegyünk|elmennek|elmentem|elment|elmentünk|elmentek|jövök|jössz|jön|jövünk|jönnek|"
        r"jöttem|jött|jöttünk|jöttek|eljövök|eljön|eljöttem|eljött|elmennék|elmenne|menj|menjen|menjünk|"
        r"menjenek|menni|elmenni|elmegyünk)")
END = r"(?=[.,!?;:…)]|$)"
# the relative words that open a clause
REL = (r"(amely(?:et|ek|eket|eknek|nek|ben|re|ből|hez|től|ről|nél|be)?|amellyel|amelyekkel|"
       r"ami(?:t|nek|ben|re|ből|vel|hez|től|ről|nél|be)?|aki(?:t|k|ket|nek|knek|vel|kkel|hez|re|ben|től|ről|nél)?|"
       r"ahol|ahová|ahonnan|amikor|amíg|ahogyan|ahogy)")
# the words after which a relative word goes without a comma (a conjunction is there already)
REL_OK = (r"(?i)(mint|és|s|meg|vagy|de|ha|hogy|sem|se|is|akár|illetve|ill|azaz|vagyis|mégpedig|például|pl|"
          r"főleg|főként|kivéve|különösen|csak|pedig|nem|olya\w*|még|amíg|mert|majd|ám|tehát|így|aztán)$")
dic = [
    # Hol? → -ban/-ben, not -ba/-be ("Budapestbe vagyok"); not the passive "a dobozba van téve"
    [r"(?u)\b(\w[\w-]*?)ba " + VAN + r"\b(?!(?:-e)? \w+(?:va|ve)\b)",
     r"\1ban \2",
     "Hol? kérdésre -ban (helyhatározó), nem -ba. | " + AKH,
     "option(LOCALE, 'grammar') and morph(LOCALE, m.group(1) + 'ba', 'is:ILL', False) and spell(LOCALE, m.group(1) + 'ban')", 0],
    [r"(?u)\b(\w[\w-]*?)be " + VAN + r"\b(?!(?:-e)? \w+(?:va|ve)\b)",
     r"\1ben \2",
     "Hol? kérdésre -ben (helyhatározó), nem -be. | " + AKH,
     "option(LOCALE, 'grammar') and morph(LOCALE, m.group(1) + 'be', 'is:ILL', False) and spell(LOCALE, m.group(1) + 'ben')", 0],
    # Hová? → -hoz/-hez/-höz, not -nál/-nél ("megyek a fodrásznál."), at the end of the clause
    [r"(?u)\b((?i:" + MEGY[1:-1] + r")) (a|az) (\w[\w-]*?)nál" + END,
     r"\1 \2 \3hoz",
     "Hová? kérdésre -hoz, nem -nál.",
     "option(LOCALE, 'grammar') and spell(LOCALE, m.group(3) + 'hoz')", 0],
    [r"(?u)\b((?i:" + MEGY[1:-1] + r")) (a|az) (\w[\w-]*?[öőüű][^\Waáeéiíoóöőuúüű]*)nél" + END,
     r"\1 \2 \3höz",
     "Hová? kérdésre -höz, nem -nél.",
     "option(LOCALE, 'grammar') and spell(LOCALE, m.group(3) + 'höz')", 0],
    [r"(?u)\b((?i:" + MEGY[1:-1] + r")) (a|az) (\w[\w-]*?[eéií][^\Waáeéiíoóöőuúüű]*)nél" + END,
     r"\1 \2 \3hez",
     "Hová? kérdésre -hez, nem -nél.",
     "option(LOCALE, 'grammar') and spell(LOCALE, m.group(3) + 'hez')", 0],
    # the question particle -e written apart from its verb ("nem tudom, jön e")
    [r"(?u)\b(\w+) e(?=[,.?!;:…]|$| hogy\b| vagy\b| sem\b| nem\b)",
     r"\1-e",
     "A kérdő -e szócskát kötőjellel kapcsoljuk az igéhez. | " + AKH + "#134",
     "option(LOCALE, 'grammar') and morph(LOCALE, m.group(1), 'po:vrb', False)", 0],
    # months and days of the week inside a sentence take a small initial
    [r"(?u)(?<![.!?:] )(?<![.!?:]  )(?<!^)(?<![„\"(“'])\b(Január|Február|Március|Április|Május|Június|Július|Augusztus|Szeptember|Október|November|December|Hétfő|Kedd|Szerd[aá]|Csütörtök|Péntek|Szombat|Vasárnap)(\w*)\b(?! \d+\. (?:utca|út|tér))",
     "= m.group(1).lower() + m.group(2)",
     "A hónapok és a hét napjainak nevét kisbetűvel írjuk. | " + AKH + "#145",
     "option(LOCALE, 'cap')", 0],
    # a number glued to its unit: 5kg → 5 kg (a suffix after a hyphen stays: 100 m-es)
    [r"(?u)(?<![\w.,])(\d+(?:,\d+)?)(kg|dkg|mg|km|cm|mm|dl|cl|ml|Ft|kW|kWh|Hz|kHz|MHz|GHz|kB|MB|GB|TB)\b",
     r"\1 \2",
     "A szám és a mértékegység közé szóközt teszünk. | " + AKH + "#293",
     "option(LOCALE, 'spaces')", 0],
    # a comparison after a comparative: "jobb mint" → "jobb, mint" (not "több mint száz", 'over')
    [r"(?u)\b(\w+bb(?:an|en)?) mint\b",
     r"\1, mint",
     "Hasonlításban a „mint” elé vesszőt teszünk. | " + AKH + "#249",
     "option(LOCALE, 'comma') and not re.match('(?i)(több|kevesebb|inkább)$', m.group(1)) and morph(LOCALE, m.group(1), 'bb_COMPARATIVE', False)", 0],
    # a comma before the relative word that opens a clause: "a fájl amelyet" → "a fájl, amelyet"
    [r"(?u)(?<![-\w.])(\w+) " + REL + r"\b",
     r"\1, \2",
     "Hiányzó vessző a mellékmondat előtt? | " + AKH + "#241",
     "option(LOCALE, 'comma') and not re.match(" + repr(REL_OK) + ", m.group(1))", 0],
] + [
    # an acronym with a bare -al/-el: the v of -val/-vel assimilates to a consonant at the end of
    # it as it is read (PDF-fel, HTML-lel, ENSZ-szel) and stays after a vowel (CD-vel, NATO-val)
    [r"(?u)\b([A-ZÁÉÍÓÖŐÚÜŰ]+" + end + r")-(al|el)\b",
     r"\1-" + suf,
     "A -val/-vel rag v-je a betűszó kiejtett végéhez igazodik: PDF-fel, HTML-lel, CD-vel, NATO-val. | " + AKH + "#219",
     "option(LOCALE, 'grammar')", 0]
    for end, suf in [("F", "fel"), ("L", "lel"), ("M", "mel"), ("N", "nel"), ("R", "rel"), ("(?<!S)S", "sel"),
                     ("SZ", "szel"), ("X", "szel"), ("Y", "nal"), ("[AÁHKOÓQUÚ]", "val"),
                     ("[BCDEÉGIÍJPTVWÖŐÜŰ]", "vel"), ("(?<!S)Z", "vel")]
]
