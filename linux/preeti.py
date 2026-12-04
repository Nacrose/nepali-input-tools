"""Offline Preeti-to-Unicode conversion for pasted plain text.

Forward mapping and reordering adapted from legacy-fonts-to-unicode
38597beabe78f9ac4f36a66073eae3194014521f, based on preeti2unicode.
See licenses/preeti-converter-MIT.txt for copyright and license.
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
