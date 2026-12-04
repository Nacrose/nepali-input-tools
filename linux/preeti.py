"""Offline conversion between Preeti and Unicode for pasted plain text.

Mapping and reordering adapted from legacy-fonts-to-unicode
38597beabe78f9ac4f36a66073eae3194014521f, based on preeti2unicode and
unicode-to-preeti. See the MIT and ISC notices in licenses/.
"""
import re
import unicodedata

PREETI = str.maketrans({
    'a': 'ब',
    'b': 'द',
    'c': 'अ',
    'd': 'म',
    'e': 'भ',
    'f': 'ा',
    'g': 'न',
    'h': 'ज',
    'i': 'ष्',
    'j': 'व',
    'k': 'प',
    'l': 'ि',
    'n': 'ल',
    'o': 'य',
    'p': 'उ',
    'q': 'त्र',
    'r': 'च',
    's': 'क',
    't': 'त',
    'u': 'ग',
    'v': 'ख',
    'w': 'ध',
    'x': 'ह',
    'y': 'थ',
    'z': 'श',
    'A': 'ब्',
    'B': 'द्य',
    'C': 'ऋ',
    'D': 'म्',
    'E': 'भ्',
    'F': 'ँ',
    'G': 'न्',
    'H': 'ज्',
    'I': 'क्ष्',
    'J': 'व्',
    'K': 'प्',
    'L': 'ी',
    'M': 'ः',
    'N': 'ल्',
    'O': 'इ',
    'P': 'ए',
    'Q': 'त्त',
    'R': 'च्',
    'S': 'क्',
    'T': 'त्',
    'U': 'ग्',
    'V': 'ख्',
    'W': 'ध्',
    'X': 'ह्',
    'Y': 'थ्',
    'Z': 'श्',
    '0': 'ण्',
    '1': 'ज्ञ',
    '2': 'द्द',
    '3': 'घ',
    '4': 'द्ध',
    '5': 'छ',
    '6': 'ट',
    '7': 'ठ',
    '8': 'ड',
    '9': 'ढ',
    ')': '०',
    '!': '१',
    '@': '२',
    '#': '३',
    '$': '४',
    '%': '५',
    '^': '६',
    '&': '७',
    '*': '८',
    '(': '९',
    '[': 'ृ',
    ']': 'े',
    '{': '{',
    '}': 'ै',
    '\\': '्',
    '|': '्र',
    ';': 'स',
    ':': 'स्',
    "'": 'ु',
    '"': 'ू',
    ',': ',',
    '.': '।',
    '/': 'र',
    '<': '?',
    '>': 'श्र',
    '?': 'रु',
    '=': '.',
    '+': 'ं',
    '-': '(',
    '_': ')',
    '`': 'ञ',
    '~': 'ञ्',
    '¿': 'रू',
    '§': 'ट्ट',
    '£': 'घ्',
    '•': 'ड्ड',
    '«': '्र',
    '„': 'ध्र',
    'ˆ': 'फ्',
    'Î': 'ङ्ख',
    '¶': 'ठ्ठ',
    '¢': 'द्घ',
    'ª': 'ङ',
    'Ý': 'ट्ठ',
    'Å': 'हृ',
    'Í': 'ङ्क',
    '¥': 'र्\u200d',
    '¡': 'ज्ञ्',
    '©': 'र',
    '‘': 'ॅ',
    '˜': 'ऽ',
    'Ø': '्य',
    'Ì': 'न्न',
    '´': 'झ',
    '°': 'ङ्ढ',
    '‹': 'ङ्घ',
    '¤': 'झ्',
    '‰': 'झ्',
    '›': 'द्र',
    'å': 'द्व',
    'ß': 'द्म',
    'Ë': 'ङ्ग',
    'ç': 'ॐ',
    'Þ': '़',
    '÷': '/',
    '×': '×',
    '±': '+',
    'Ö': '=',
    'Û': '!',
    'Ü': '%',
    'Ù': ';',
    'Ú': '’',
    '…': '‘',
    'æ': '“',
    'Æ': '”',
})

CONSONANT = r"[\u0915-\u0939\u0958-\u095f\u0978-\u097f]़?"
CLUSTER = rf"(?:{CONSONANT}्)*{CONSONANT}"
MARKS = r"[\u0900-\u0903\u093a\u093b\u093e-\u094c\u094e\u094f\u0955-\u0957\u0962\u0963]"
DEVANAGARI = re.compile(r"([\u0900-\u097f\u200c\u200d]+|\s+)")

M_GLYPH = {"त्र": "क्र", "त्त": "क्त", "उ": "ऊ", "भ": "झ", "प": "फ"}
M_JOIN = re.compile(r"(त्र|त्त|उ|भ|प)(्र)?([\u093e-\u094c\u0901-\u0903]*)m")
SHORT_I = re.compile(rf"ि({CLUSTER})")
REPH = re.compile(rf"({CLUSTER}{MARKS}*)\{{")
NASAL_SIGN = re.compile(r"([ंँ])([ािीुूृेैोौः]+)")
VISARGA = re.compile(r"(?<![\u0900-\u094f\u0955-\u0963])ः")
CLEANUPS = (
    ("ँँ", "ँ"), ("ंं", "ं"), ("ेे", "े"), ("ैै", "ै"), ("ुु", "ु"), ("ूू", "ू"),
    ("टृ", "ट्ट"), ("ेा", "ाे"), ("ैा", "ाै"), ("अाे", "ओ"), ("अाै", "औ"),
    ("अा", "आ"), ("एे", "ऐ"), ("ाे", "ो"), ("ाै", "ौ"),
)

# Match an entire orthographic syllable rather than splitting a conjunct into
# separate characters when the user clicks the conversion output.
AKSHARA = re.compile(
    rf"(?:{CONSONANT}(?:्[\u200c\u200d]?{CONSONANT})*(?:्[\u200c\u200d]?)?"
    rf"|[\u0904-\u0914\u0960\u0961]){MARKS}*"
)


def _convert_run(run):
    text = run.translate(PREETI).replace("्ा", "")
    text = M_JOIN.sub(lambda match: M_GLYPH[match[1]] + (match[2] or "") + match[3], text)
    text = text.replace("इ{", "ई")
    text = SHORT_I.sub(r"\g<1>ि", text)
    if "{" in text:
        text = REPH.sub(r"र्\g<1>", text).replace("{", "र्")
    text = NASAL_SIGN.sub(r"\2\1", text)
    for before, after in CLEANUPS:
        text = text.replace(before, after)
    return unicodedata.normalize("NFC", VISARGA.sub(":", text))


def to_unicode(source):
    """Convert legacy runs while preserving whitespace and existing Unicode Nepali."""
    runs = DEVANAGARI.split(source.replace("\r\n", "\n").replace("\r", "\n"))
    return "".join(run if index % 2 else _convert_run(run) for index, run in enumerate(runs))


# The inverse has its own mappings because some Unicode letters need two keys.
INVERSE_CONSONANTS = {
    'क': 's',
    'ख': 'v',
    'ग': 'u',
    'घ': '3',
    'ङ': 'ª',
    'च': 'r',
    'छ': '5',
    'ज': 'h',
    'झ': '´',
    'ञ': '`',
    'ट': '6',
    'ठ': '7',
    'ड': '8',
    'ढ': '9',
    'ण': '0f',
    'त': 't',
    'थ': 'y',
    'द': 'b',
    'ध': 'w',
    'न': 'g',
    'प': 'k',
    'फ': 'km',
    'ब': 'a',
    'भ': 'e',
    'म': 'd',
    'य': 'o',
    'र': '/',
    'ल': 'n',
    'व': 'j',
    'श': 'z',
    'ष': 'if',
    'स': ';',
    'ह': 'x',
}
INVERSE = {
    **INVERSE_CONSONANTS,
    'अ': 'c',
    'आ': 'cf',
    'इ': 'O',
    'ई': 'O{',
    'उ': 'p',
    'ऊ': 'pm',
    'ऋ': 'C',
    'ए': 'P',
    'ऐ': 'P]',
    'ओ': 'cf]',
    'औ': 'cf}',
    'ऑ': 'cf‘',
    'ॐ': 'ç',
    'क्': 'S',
    'ख्': 'V',
    'ग्': 'U',
    'घ्': '£',
    'च्': 'R',
    'ज्': 'H',
    'झ्': '‰',
    'ञ्': '~',
    'ण्': '0',
    'त्': 'T',
    'थ्': 'Y',
    'ध्': 'W',
    'न्': 'G',
    'प्': 'K',
    'फ्': 'ˆ',
    'ब्': 'A',
    'भ्': 'E',
    'म्': 'D',
    'ल्': 'N',
    'व्': 'J',
    'श्': 'Z',
    'ष्': 'i',
    'स्': ':',
    'ह्': 'X',
    'क्ष': 'If',
    'क्ष्': 'I',
    'त्र': 'q',
    'ज्ञ': '1',
    'ज्ञ्': '¡',
    'श्र': '>',
    'द्द': '2',
    'द्ध': '4',
    'द्य': 'B',
    'द्व': 'å',
    'द्म': 'ß',
    'द्घ': '¢',
    'द्र': '›',
    'ध्र': '„',
    'ट्ट': '§',
    'ट्ठ': 'Ý',
    'ड्ड': '•',
    'ठ्ठ': '¶',
    'त्त': 'Q',
    'क्त': 'Qm',
    'क्र': 'qm',
    'फ्र': 'k|m',
    'न्न': 'Ì',
    'ङ्क': 'Í',
    'ङ्ख': 'Î',
    'ङ्ग': 'Ë',
    'ङ्घ': '‹',
    'हृ': 'Å',
    'रु': '?',
    'रू': '¿',
    'ट्र': '6«',
    'ठ्र': '7«',
    'ड्र': '8«',
    'ढ्र': '9«',
    '्र': '|',
    '्य': 'Ø',
    'ा': 'f',
    'ी': 'L',
    'ु': "'",
    'ू': '"',
    'ृ': '[',
    'े': ']',
    'ै': '}',
    'ो': 'f]',
    'ौ': 'f}',
    'ॉ': 'f‘',
    'ॅ': '‘',
    'ं': '+',
    'ँ': 'F',
    'ः': 'M',
    '्': '\\',
    '़': 'Þ',
    'ऽ': '˜',
    '०': ')',
    '१': '!',
    '२': '@',
    '३': '#',
    '४': '$',
    '५': '%',
    '६': '^',
    '७': '&',
    '८': '*',
    '९': '(',
    '0': ')',
    '1': '!',
    '2': '@',
    '3': '#',
    '4': '$',
    '5': '%',
    '6': '^',
    '7': '&',
    '8': '*',
    '9': '(',
    '।': '.',
    '॥': '..',
    '.': '=',
    ',': ',',
    '?': '<',
    '/': '÷',
    '(': '-',
    ')': '_',
    ';': 'Ù',
    ':': 'M',
    '!': 'Û',
    '%': 'Ü',
    '=': 'Ö',
    '+': '±',
    '‘': '…',
    '’': 'Ú',
    '“': 'æ',
    '”': 'Æ',
    "'": 'Ú',
    '"': 'Æ',
    '-': '–',
}
ROUND_CONSONANTS = "टठडढछ"
for letter, keys in INVERSE_CONSONANTS.items():
    INVERSE.setdefault(letter + "्र", keys + ("«" if letter in ROUND_CONSONANTS else "|"))
INVERSE["र्\u200d"] = "¥"
INVERSE_KEY_LENGTH = max(map(len, INVERSE))
EYELASH_RA = "र्\u200d"
SYLLABLE = re.compile(rf"{EYELASH_RA}|(र्(?={CONSONANT}))?({CLUSTER})({MARKS}*)")


def _encode(text):
    """Match complete ligatures first, then single letters and signs."""
    result = []
    position = 0
    while position < len(text):
        for length in range(min(INVERSE_KEY_LENGTH, len(text) - position), 0, -1):
            keys = INVERSE.get(text[position:position + length])
            if keys is not None:
                result.append(keys)
                position += length
                break
        else:
            result.append(text[position])
            position += 1
    return "".join(result)


def from_unicode(source):
    """Encode supported Unicode Nepali as Preeti text for a legacy document."""
    source = unicodedata.normalize("NFC", source.replace("\r\n", "\n").replace("\r", "\n"))
    converted = []
    end = 0
    for match in SYLLABLE.finditer(source):
        if end < match.start():
            converted.append(_encode(source[end:match.start()]))
        reph, cluster, marks = match.groups()
        # Do not isolate reph or split short-i across an explicit joiner.
        if match[0] == EYELASH_RA or (
            (match.end() < len(source) and source[match.end()] in "\u200c\u200d")
            or (
                match.start() > 0 and source[match.start() - 1] in "\u200c\u200d"
                and not source.endswith(EYELASH_RA, 0, match.start())
            )
        ):
            converted.append(_encode(match[0]))
        else:
            short_i = "l" if "ि" in marks else ""
            nasal = "".join(mark for mark in marks if mark in "ंँ")
            vowel = "".join(mark for mark in marks if mark not in "िंँ")
            converted.append(short_i + _encode(cluster + vowel) + ("{" if reph else "") + _encode(nasal))
        end = match.end()
    converted.append(_encode(source[end:]))
    return "".join(converted)
