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
unsafe extern "C" fn ni_new(learning: *const Learning) -> *mut State {
    Box::into_raw(Box::new(State {
        composer: Composer::new((*learning).clone()),
        commit: CString::default(),
        roman: CString::default(),
        candidates: CString::default(),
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
