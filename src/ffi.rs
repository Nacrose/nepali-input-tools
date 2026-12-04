// The IBus adapter owns these handles and uses them on the GLib main thread.
// Returned string pointers are borrowed until the next event or free.
use crate::{Composer, Key, Learning, Outcome};
use std::ffi::{c_char, CStr, CString};
use std::path::PathBuf;

struct State {
    composer: Composer,
    commit: CString,
    roman: CString,
    candidates: CString,
    reverse: CString,
}

impl State {
    fn update(&mut self, outcome: Outcome) -> bool {
        self.commit = CString::new(outcome.commit).unwrap_or_default();
        self.roman = CString::new(self.composer.roman()).unwrap_or_default();
        self.candidates = CString::new(self.composer.candidates().join("\n")).unwrap_or_default();
        outcome.consumed
    }
}

#[no_mangle]
unsafe extern "C" fn ni_learning_new(path: *const c_char) -> *mut Learning {
    let learning = if path.is_null() {
        Learning::default()
    } else {
        let path = PathBuf::from(CStr::from_ptr(path).to_string_lossy().into_owned());
        Learning::at(path).unwrap_or_else(|error| {
            eprintln!("Unable to read Nepali Input preferences: {error}");
            Learning::default()
        })
    };
    Box::into_raw(Box::new(learning))
}

#[no_mangle]
unsafe extern "C" fn ni_learning_clear(learning: *mut Learning) -> bool {
    match (*learning).clear() {
        Ok(()) => true,
        Err(error) => {
            eprintln!("Unable to clear Nepali Input preferences: {error}");
            false
        }
    }
}

#[no_mangle]
unsafe extern "C" fn ni_learning_free(learning: *mut Learning) {
    drop(Box::from_raw(learning));
}

#[no_mangle]
unsafe extern "C" fn ni_new(learning: *const Learning, alias_path: *const c_char) -> *mut State {
    let mut composer = Composer::new((*learning).clone());
    if !alias_path.is_null() {
        #[cfg(unix)]
        {
            use std::os::unix::ffi::OsStrExt;
            composer = composer.with_alias_file(PathBuf::from(std::ffi::OsStr::from_bytes(
                CStr::from_ptr(alias_path).to_bytes(),
            )));
        }
        #[cfg(not(unix))]
        {
            composer = composer.with_alias_file(PathBuf::from(
                CStr::from_ptr(alias_path).to_string_lossy().into_owned(),
            ));
        }
    }
    Box::into_raw(Box::new(State {
        composer,
        commit: CString::default(),
        roman: CString::default(),
        candidates: CString::default(),
        reverse: CString::default(),
    }))
}

#[no_mangle]
unsafe extern "C" fn ni_free(state: *mut State) {
    drop(Box::from_raw(state));
}

#[no_mangle]
unsafe extern "C" fn ni_key(state: *mut State, action: u32, character: u32) -> bool {
    let key = match action {
        0 => match char::from_u32(character) {
            Some(character) if !character.is_control() => Key::Character(character),
            _ => return false,
        },
        1 => Key::Backspace,
        2 => Key::Next,
        3 => Key::Previous,
        4 => Key::Accept,
        5 => Key::KeepRoman,
        6 => Key::Boundary,
        7 => Key::Toggle,
        8 => Key::Cancel,
        _ => return false,
    };
    let state = &mut *state;
    let outcome = state.composer.process(key);
    state.update(outcome)
}

#[no_mangle]
unsafe extern "C" fn ni_choose(state: *mut State, index: usize) -> bool {
    let state = &mut *state;
    let outcome = state.composer.choose(index);
    state.update(outcome)
}

#[no_mangle]
unsafe extern "C" fn ni_commit(state: *const State) -> *const c_char {
    (*state).commit.as_ptr()
}
#[no_mangle]
unsafe extern "C" fn ni_roman(state: *const State) -> *const c_char {
    (*state).roman.as_ptr()
}
#[no_mangle]
unsafe extern "C" fn ni_candidates(state: *const State) -> *const c_char {
    (*state).candidates.as_ptr()
}
#[no_mangle]
unsafe extern "C" fn ni_selected(state: *const State) -> usize {
    (*state).composer.selected()
}
#[no_mangle]
unsafe extern "C" fn ni_nepali(state: *const State) -> bool {
    (*state).composer.nepali()
}

#[no_mangle]
unsafe extern "C" fn ni_valid_alias(roman: *const c_char, nepali: *const c_char) -> bool {
    match (
        CStr::from_ptr(roman).to_str(),
        CStr::from_ptr(nepali).to_str(),
    ) {
        (Ok(roman), Ok(nepali)) => crate::valid_alias(roman, nepali),
        _ => false,
    }
}

#[no_mangle]
unsafe extern "C" fn ni_reverse_keys(state: *mut State, nepali: *const c_char) -> *const c_char {
    use std::fmt::Write;

    let mut result = String::new();
    if let Some(parts) = CStr::from_ptr(nepali)
        .to_str()
        .ok()
        .and_then(crate::reverse_keys)
    {
        for (keys, letters) in parts {
            writeln!(result, "{keys}\t{letters}").expect("writing into a String");
        }
    }
    (*state).reverse = CString::new(result).unwrap_or_default();
    (*state).reverse.as_ptr()
}
