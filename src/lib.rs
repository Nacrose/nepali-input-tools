mod aliases;
mod ffi;
mod learning;
mod transliterate;

pub use aliases::valid_alias;
pub use learning::Learning;
use std::collections::HashMap;
use std::path::PathBuf;
pub use transliterate::{candidates, reverse_keys};
use transliterate::{CANDIDATES, MAX_ROMAN};

#[derive(Clone, Copy)]
pub enum Key {
    Character(char),
    Backspace,
    Next,
    Previous,
    Accept,
    KeepRoman,
    Boundary,
    Toggle,
    Cancel,
}

#[derive(Debug, Default, PartialEq, Eq)]
pub struct Outcome {
    pub consumed: bool,
    pub commit: String,
}

impl Outcome {
    fn consume() -> Self {
        Self {
            consumed: true,
            ..Self::default()
        }
    }
}

pub struct Composer {
    roman: String,
    candidates: Vec<String>,
    selected: usize,
    nepali: bool,
    learning: Learning,
    alias_path: Option<PathBuf>,
    aliases: HashMap<String, String>,
}

impl Composer {
    pub fn new(learning: Learning) -> Self {
        Self {
            roman: String::new(),
            candidates: Vec::new(),
            selected: 0,
            nepali: true,
            learning,
            alias_path: None,
            aliases: HashMap::new(),
        }
    }

    pub fn with_alias_file(mut self, path: PathBuf) -> Self {
        self.alias_path = Some(path);
        self
    }

    pub fn roman(&self) -> &str {
        &self.roman
    }
    pub fn candidates(&self) -> &[String] {
        &self.candidates
    }
    pub fn selected(&self) -> usize {
        self.selected
    }
    pub fn nepali(&self) -> bool {
        self.nepali
    }

    pub fn reset(&mut self) {
        self.roman.clear();
        self.candidates.clear();
        self.selected = 0;
    }

    fn refresh(&mut self) {
        self.candidates = candidates(&self.roman);
        self.learning.rank(&self.roman, &mut self.candidates);
        if let Some(alias) = self.aliases.get(&self.roman) {
            self.candidates.retain(|word| word != alias);
            if self.candidates.len() == CANDIDATES {
                // Preserve the final Roman candidate, also used by Escape.
                self.candidates.remove(CANDIDATES - 2);
            }
            self.candidates.insert(0, alias.clone());
        }
        self.selected = 0;
    }

    fn commit(&mut self, index: usize, learn: bool, suffix: &str, consumed: bool) -> Outcome {
        let mut word = self.candidates[index].clone();
        if learn && word != self.roman {
            self.learning.record(&self.roman, &word);
        }
        word.push_str(suffix);
        self.reset();
        Outcome {
            consumed,
            commit: word,
        }
    }

    pub fn choose(&mut self, index: usize) -> Outcome {
        if index < self.candidates.len() {
            return self.commit(index, true, "", true);
        }
        Outcome::default()
    }

    pub fn process(&mut self, key: Key) -> Outcome {
        match key {
            Key::Cancel => {
                self.reset();
                return Outcome::default();
            }
            Key::Toggle => {
                let commit = std::mem::take(&mut self.roman);
                self.reset();
                self.nepali = !self.nepali;
                return Outcome {
                    consumed: true,
                    commit,
                };
            }
            _ => {}
        }
        if !self.nepali {
            return Outcome::default();
        }

        if matches!(key, Key::Character('.')) {
            return if self.roman.is_empty() {
                Outcome {
                    consumed: true,
                    commit: "।".to_owned(),
                }
            } else {
                self.commit(self.selected, false, "।", true)
            };
        }

        if matches!(key, Key::Character(';')) && !self.roman.is_empty() {
            let shortcut = format!("{};", self.roman);
            if let Some(word) = self.aliases.get(&shortcut).cloned() {
                self.reset();
                return Outcome {
                    consumed: true,
                    commit: word,
                };
            }
        }

        if let Key::Character(letter) = key {
            if letter.is_ascii_alphabetic() || (letter == '*' && !self.roman.is_empty()) {
                if self.roman.is_empty() || self.roman.len() == MAX_ROMAN {
                    self.aliases = self
                        .alias_path
                        .as_deref()
                        .and_then(|path| aliases::read(path).ok())
                        .unwrap_or_default();
                }
                let result = if self.roman.len() == MAX_ROMAN {
                    self.commit(self.selected, false, "", true)
                } else {
                    Outcome::consume()
                };
                self.roman.push(letter);
                self.refresh();
                return result;
            }
        }

        if self.roman.is_empty() {
            return Outcome::default();
        }
        match key {
            Key::Backspace => {
                self.roman.pop();
                self.refresh();
                Outcome::consume()
            }
            Key::Next => {
                self.selected = (self.selected + 1) % self.candidates.len();
                Outcome::consume()
            }
            Key::Previous => {
                self.selected = (self.selected + self.candidates.len() - 1) % self.candidates.len();
                Outcome::consume()
            }
            Key::KeepRoman => self.commit(self.candidates.len() - 1, false, "", true),
            Key::Accept => self.commit(self.selected, self.selected != 0, "", true),
            Key::Character(' ') => self.commit(self.selected, self.selected != 0, " ", true),
            Key::Character(c @ '1'..='5')
                if (c as usize - '1' as usize) < self.candidates.len() =>
            {
                self.choose(c as usize - '1' as usize)
            }
            Key::Character(c) => {
                self.commit(self.selected, false, c.encode_utf8(&mut [0; 4]), true)
            }
            Key::Boundary => self.commit(self.selected, false, "", false),
            Key::Cancel | Key::Toggle => unreachable!(),
        }
    }
}
