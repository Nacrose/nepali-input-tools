use std::collections::HashMap;
use std::sync::OnceLock;

pub const MAX_ROMAN: usize = 64;
pub(crate) const CANDIDATES: usize = 5;

const VOWELS: &[(&str, &str, &str)] = &[
    ("aa", "आ", "ा"),
    ("ii", "ई", "ी"),
    ("ee", "ई", "ी"),
    ("uu", "ऊ", "ू"),
    ("oo", "ऊ", "ू"),
    ("ai", "ऐ", "ै"),
    ("au", "औ", "ौ"),
    ("a", "अ", ""),
    ("i", "इ", "ि"),
    ("u", "उ", "ु"),
    ("e", "ए", "े"),
    ("o", "ओ", "ो"),
];
const CONSONANTS: &[(&str, &str)] = &[
    ("ksh", "क्ष"),
    ("chh", "छ"),
    ("kh", "ख"),
    ("gh", "घ"),
    ("ch", "च"),
    ("jh", "झ"),
    ("Th", "ठ"),
    ("Dh", "ढ"),
    ("th", "थ"),
    ("dh", "ध"),
    ("ph", "फ"),
    ("bh", "भ"),
    ("sh", "श"),
    ("Sh", "ष"),
    ("gy", "ज्ञ"),
    ("ng", "ङ"),
    ("T", "ट"),
    ("D", "ड"),
    ("N", "ण"),
    ("k", "क"),
    ("g", "ग"),
    ("c", "च"),
    ("j", "ज"),
    ("t", "त"),
    ("d", "द"),
    ("n", "न"),
    ("p", "प"),
    ("b", "ब"),
    ("m", "म"),
    ("y", "य"),
    ("r", "र"),
    ("l", "ल"),
    ("v", "व"),
    ("w", "व"),
    ("s", "स"),
    ("h", "ह"),
    ("f", "फ"),
    ("z", "ज"),
    ("q", "क"),
    ("x", "क्स"),
];

fn dictionary() -> &'static HashMap<&'static str, Vec<&'static str>> {
    static DICT: OnceLock<HashMap<&str, Vec<&str>>> = OnceLock::new();
    DICT.get_or_init(|| {
        include_str!("../data/words.tsv")
            .lines()
            .filter(|line| !line.is_empty() && !line.starts_with('#'))
            .map(|line| {
                let mut fields = line.split('\t');
                (fields.next().unwrap(), fields.collect())
            })
            .collect()
    })
}

fn phonetic(roman: &str, alternate: bool) -> Option<String> {
    let mut rest = roman;
    let mut pending_consonant = false;
    let mut marked = false;
    let mut alternative_used = false;
    let mut output = String::new();
    while !rest.is_empty() {
        if let Some((key, independent, dependent)) =
            VOWELS.iter().find(|(key, _, _)| rest.starts_with(key))
        {
            let mut vowel = if pending_consonant {
                *dependent
            } else {
                *independent
            };
            if alternate && !alternative_used && matches!(*key, "i" | "u") {
                vowel = match (*key, pending_consonant) {
                    ("i", true) => "ी",
                    ("i", false) => "ई",
                    (_, true) => "ू",
                    (_, false) => "ऊ",
                };
                alternative_used = true;
            }
            output.push_str(vowel);
            rest = &rest[key.len()..];
            pending_consonant = false;
            marked = false;
        } else if let Some((key, letter)) = CONSONANTS.iter().find(|(key, _)| rest.starts_with(key))
        {
            if pending_consonant {
                output.push('्');
            }
            output.push_str(letter);
            rest = &rest[key.len()..];
            pending_consonant = true;
            marked = false;
        } else if !output.is_empty() && !marked && rest.starts_with('*') {
            let (sign, count) = if rest.starts_with("**") {
                ('ँ', 2)
            } else {
                ('ं', 1)
            };
            output.push(sign);
            rest = &rest[count..];
            pending_consonant = false;
            marked = true;
        } else {
            return None;
        }
    }
    Some(output)
}

pub fn candidates(roman: &str) -> Vec<String> {
    if roman.is_empty()
        || roman.len() > MAX_ROMAN
        || !roman
            .bytes()
            .all(|byte| byte.is_ascii_alphabetic() || byte == b'*')
    {
        return Vec::new();
    }
    let lower = roman.to_ascii_lowercase();
    // Uppercase T, D, N and Sh within a word permit deliberate retroflex input.
    // Title-case words with a known spelling still use the dictionary.
    let all_caps = roman.bytes().filter(u8::is_ascii_uppercase).count() > 1
        && !roman.bytes().any(|b| b.is_ascii_lowercase());
    let explicit = !all_caps
        && roman
            .bytes()
            .skip(1)
            .any(|b| matches!(b, b'T' | b'D' | b'N' | b'S'));
    let mut results: Vec<String> = Vec::new();
    if !explicit {
        if let Some(entries) = dictionary().get(lower.as_str()) {
            results.extend(
                entries
                    .iter()
                    .take(CANDIDATES - 1)
                    .map(|word| (*word).to_owned()),
            );
        }
    }
    let spelling = if all_caps { &lower } else { roman };
    let phonetic_input: String = spelling
        .chars()
        .map(|c| match c {
            'T' | 'D' | 'N' | 'S' => c,
            _ => c.to_ascii_lowercase(),
        })
        .collect();
    for alternate in [false, true] {
        if let Some(word) = phonetic(&phonetic_input, alternate) {
            if results.len() < CANDIDATES - 1 && !results.contains(&word) {
                results.push(word);
            }
        }
    }
    // Offer letter forms for a single consonant, with or without its inherent vowel.
    // Short dictionary matches keep their usual priority.
    if let Some((_, letter)) = CONSONANTS.iter().find(|(key, _)| {
        phonetic_input
            .strip_prefix(key)
            .is_some_and(|suffix| matches!(suffix, "" | "a"))
    }) {
        for mark in ['्', 'ँ', 'ं'] {
            let word = format!("{letter}{mark}");
            if results.len() < CANDIDATES - 1 && !results.contains(&word) {
                results.push(word);
            }
        }
    }
    results.push(roman.to_owned());
    results
}

/// Explain one Devanagari spelling using keys the forward engine accepts.
pub fn reverse_keys(nepali: &str) -> Option<Vec<(String, &str)>> {
    if nepali.is_empty() || nepali.chars().take(MAX_ROMAN + 1).count() > MAX_ROMAN {
        return None;
    }
    let mut parts = Vec::new();
    let mut rest = nepali;
    while let Some(first) = rest.chars().next() {
        let before = rest;
        rest = &rest[first.len_utf8()..];
        let letter = &before[..first.len_utf8()];
        let mut roman =
            if let Some((key, _)) = CONSONANTS.iter().find(|(_, output)| *output == letter) {
                let mut roman = (*key).to_owned();
                if let Some(after) = rest.strip_prefix('्') {
                    rest = after;
                    parts.push((roman, &before[..before.len() - rest.len()]));
                    continue;
                }
                let (vowel, sign) = VOWELS
                    .iter()
                    .find(|(_, _, sign)| !sign.is_empty() && rest.starts_with(sign))
                    .map_or(("a", ""), |(key, _, sign)| (*key, *sign));
                roman.push_str(vowel);
                rest = &rest[sign.len()..];
                roman
            } else {
                VOWELS
                    .iter()
                    .find(|(_, independent, _)| *independent == letter)?
                    .0
                    .to_owned()
            };
        if let Some(after) = rest.strip_prefix('ँ') {
            roman.push_str("**");
            rest = after;
        } else if let Some(after) = rest.strip_prefix('ं') {
            roman.push('*');
            rest = after;
        }
        parts.push((roman, &before[..before.len() - rest.len()]));
    }
    let spelling: String = parts.iter().map(|(roman, _)| roman.as_str()).collect();
    candidates(&spelling)
        .iter()
        .any(|word| word == nepali)
        .then_some(parts)
}
