use std::cell::RefCell;
use std::collections::BTreeMap;
use std::fs;
use std::io::{self, Write};
use std::path::{Path, PathBuf};
use std::rc::Rc;

type Choices = BTreeMap<(String, String), u16>;
const MAX_CHOICES: usize = 4096;

#[derive(Clone, Default)]
pub struct Learning(Option<Rc<RefCell<Stored>>>);

struct Stored {
    path: PathBuf,
    choices: Choices,
}

impl Learning {
    pub fn at(path: PathBuf) -> io::Result<Self> {
        let mut choices = Choices::new();
        match fs::read_to_string(&path) {
            Ok(data) => {
                for line in data.lines().take(MAX_CHOICES) {
                    let mut columns = line.split('\t');
                    if let (Some(roman), Some(word), Some(count), None) = (
                        columns.next(),
                        columns.next(),
                        columns.next(),
                        columns.next(),
                    ) {
                        if let Ok(count) = count.parse::<u16>() {
                            choices.insert((roman.to_owned(), word.to_owned()), count);
                        }
                    }
                }
            }
            Err(error) if error.kind() == io::ErrorKind::NotFound => {}
            Err(error) => return Err(error),
        }
        Ok(Self(Some(Rc::new(RefCell::new(Stored { path, choices })))))
    }

    pub fn rank(&self, roman: &str, candidates: &mut [String]) {
        if let (Some(storage), Some((_, words))) = (&self.0, candidates.split_last_mut()) {
            let storage = storage.borrow();
            let key = roman.to_ascii_lowercase();
            words.sort_by_cached_key(|word| {
                let count = *storage
                    .choices
                    .get(&(key.clone(), word.clone()))
                    .unwrap_or(&0);
                std::cmp::Reverse(if count >= 2 { count } else { 0 })
            });
        }
    }

    pub fn record(&self, roman: &str, word: &str) {
        let Some(storage) = &self.0 else { return };
        let mut storage = storage.borrow_mut();
        let key = (roman.to_ascii_lowercase(), word.to_owned());
        if storage.choices.len() >= MAX_CHOICES && !storage.choices.contains_key(&key) {
            return;
        }
        let count = storage.choices.entry(key).or_default();
        *count = count.saturating_add(1);
        if let Err(error) = save(&storage) {
            eprintln!("Unable to save Nepali Input preferences: {error}");
        }
    }

    pub fn clear(&self) -> io::Result<()> {
        if let Some(storage) = &self.0 {
            let mut storage = storage.borrow_mut();
            match fs::remove_file(&storage.path) {
                Ok(()) => {}
                Err(error) if error.kind() == io::ErrorKind::NotFound => {}
                Err(error) => return Err(error),
            }
            storage.choices.clear();
        }
        Ok(())
    }
}

fn save(storage: &Stored) -> io::Result<()> {
    let parent = storage
        .path
        .parent()
        .filter(|p| !p.as_os_str().is_empty())
        .unwrap_or_else(|| Path::new("."));
    fs::create_dir_all(parent)?;
    let temporary = storage
        .path
        .with_extension(format!("{}.tmp", std::process::id()));
    let mut options = fs::OpenOptions::new();
    options.write(true).create_new(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.mode(0o600);
    }
    let mut file = options.open(&temporary)?;
    let result = (|| {
        for ((roman, word), count) in &storage.choices {
            writeln!(file, "{roman}\t{word}\t{count}")?;
        }
        file.sync_all()?;
        fs::rename(&temporary, &storage.path)
    })();
    if result.is_err() {
        let _ = fs::remove_file(temporary);
    }
    result
}
