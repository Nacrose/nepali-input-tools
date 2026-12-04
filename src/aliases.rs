use crate::transliterate::MAX_ROMAN;
use std::collections::HashMap;
use std::fs::File;
use std::io::{Read, Result};
use std::path::Path;

pub(crate) const MAX_FILE_BYTES: u64 = 65_536;

pub fn valid_alias(roman: &str, nepali: &str) -> bool {
    let letters = roman.strip_suffix(';').unwrap_or(roman);
    !letters.is_empty()
        && roman.len() <= MAX_ROMAN
        && letters.bytes().all(|byte| byte.is_ascii_alphabetic())
        && nepali.chars().count() <= 64
        && nepali
            .chars()
            .any(|c| matches!(c, '\u{0904}'..='\u{0939}' | '\u{0958}'..='\u{0961}'))
        && nepali
            .chars()
            .all(|c| matches!(c, '\u{0900}'..='\u{097f}' | '\u{200c}' | '\u{200d}'))
}

pub(crate) fn read(path: &Path) -> Result<HashMap<String, String>> {
    let mut contents = String::new();
    File::open(path)?
        .take(MAX_FILE_BYTES + 1)
        .read_to_string(&mut contents)?;
    if contents.len() as u64 > MAX_FILE_BYTES {
        return Err(std::io::Error::new(
            std::io::ErrorKind::InvalidData,
            "alias file is too large",
        ));
    }
    Ok(contents
        .lines()
        .filter_map(|line| line.split_once('\t'))
        .filter(|(roman, nepali)| valid_alias(roman, nepali))
        .map(|(roman, nepali)| (roman.to_owned(), nepali.to_owned()))
        .collect())
}
