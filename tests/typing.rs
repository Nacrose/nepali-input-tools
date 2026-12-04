use nepali_input::{candidates, Composer, Key, Learning};

fn type_word(composer: &mut Composer, roman: &str) {
    for letter in roman.chars() {
        assert!(composer.process(Key::Character(letter)).consumed);
    }
}

#[test]
fn common_words_and_devanagari_sequences() {
    for (roman, nepali) in [
        ("namaste", "नमस्ते"),
        ("mero", "मेरो"),
        ("naam", "नाम"),
        ("tapailai", "तपाईंलाई"),
        ("chha", "छ"),
        ("chhu", "छु"),
        ("chan", "छन्"),
        ("hu", "हुँ"),
        ("nepali", "नेपाली"),
        ("KATHMANDU", "काठमाडौं"),
        ("ki", "\u{0915}\u{093f}"),
        ("sukrit", "सुक्रित"),
        ("Dhakaa", "ढका"),
        ("ku*", "कुं"),
        ("ku**", "कुँ"),
        ("ksha", "क्ष"),
    ] {
        let words = candidates(roman);
        assert_eq!(words[0], nepali, "{roman}");
        assert_eq!(words.last().unwrap(), roman);
        assert!(words.len() <= 5);
    }
    assert!(candidates("").is_empty());
    assert!(candidates("नाम").is_empty());
}

#[test]
fn spaces_corrections_and_punctuation() {
    let mut composer = Composer::new(Learning::default());
    type_word(&mut composer, "mero");
    assert_eq!(composer.process(Key::Character(' ')).commit, "मेरो ");
    type_word(&mut composer, "naax");
    assert!(composer.process(Key::Backspace).commit.is_empty());
    type_word(&mut composer, "m");
    assert_eq!(composer.process(Key::Character(' ')).commit, "नाम ");
    type_word(&mut composer, "din");
    assert_eq!(composer.process(Key::Character('2')).commit, "दीन");
    assert!(!composer.process(Key::Character('2')).consumed);
    type_word(&mut composer, "namaste");
    assert_eq!(composer.process(Key::Character('!')).commit, "नमस्ते!");
}

#[test]
fn period_inserts_danda_only_in_nepali_mode() {
    let mut composer = Composer::new(Learning::default());
    assert_eq!(composer.process(Key::Character('.')).commit, "।");
    type_word(&mut composer, "namaste");
    assert_eq!(composer.process(Key::Character('.')).commit, "नमस्ते।");
    assert!(composer.roman().is_empty());
    composer.process(Key::Toggle);
    let period = composer.process(Key::Character('.'));
    assert!(!period.consumed);
    assert!(period.commit.is_empty());
}

#[test]
fn letter_candidates_include_halant_and_nasal_marks() {
    for roman in ["k", "ka", "KA"] {
        assert_eq!(candidates(roman), ["क", "क्", "कँ", "कं", roman]);
    }
    assert_eq!(candidates("kha"), ["ख", "ख्", "खँ", "खं", "kha"]);
    assert_eq!(&candidates("ma")[..2], ["म", "मा"]);
    assert_eq!(candidates("kra")[0], "क्र");
    assert_eq!(candidates("ka**")[0], "कँ");

    let mut composer = Composer::new(Learning::default());
    type_word(&mut composer, "ka");
    assert_eq!(composer.process(Key::Character('2')).commit, "क\u{094d}");
    type_word(&mut composer, "ka");
    assert_eq!(composer.process(Key::Character('3')).commit, "क\u{0901}");
}

#[test]
fn reverse_guide_explains_conjuncts_and_only_offers_working_keys() {
    use nepali_input::reverse_keys;

    assert_eq!(
        reverse_keys("ङ्ग").unwrap(),
        [("ng".to_owned(), "ङ्"), ("ga".to_owned(), "ग")]
    );
    for (nepali, roman) in [("मोरङ्ग", "morangga"), ("क्", "k"), ("किँ", "ki**")]
    {
        let spelling: String = reverse_keys(nepali)
            .unwrap()
            .into_iter()
            .map(|(keys, _)| keys)
            .collect();
        assert_eq!(spelling, roman);
        assert!(candidates(&spelling).contains(&nepali.to_owned()));
    }
    assert!(reverse_keys("not Nepali").is_none());
    assert!(reverse_keys("स्ह").is_none());
}

#[test]
fn aliases_take_effect_on_the_next_word_and_keep_literal_punctuation() {
    let directory = std::env::temp_dir().join(format!("nepali-alias-test-{}", std::process::id()));
    std::fs::create_dir_all(&directory).unwrap();
    let path = directory.join("aliases.tsv");
    let mut composer = Composer::new(Learning::default()).with_alias_file(path.clone());
    std::fs::write(&path, "k;\tक्\nnaam\tनामदेव\n").unwrap();
    type_word(&mut composer, "k");
    assert_eq!(composer.process(Key::Character(';')).commit, "क्");
    type_word(&mut composer, "naam");
    assert_eq!(&composer.candidates()[..2], ["नामदेव", "नाम"]);
    assert_eq!(composer.process(Key::KeepRoman).commit, "naam");

    std::fs::write(&path, "").unwrap();
    type_word(&mut composer, "k");
    assert_eq!(composer.process(Key::Character(';')).commit, "क;");
    type_word(&mut composer, "naam");
    assert_eq!(composer.process(Key::Accept).commit, "नाम");
    assert!(!nepali_input::valid_alias("ab;c", "अब"));
    assert!(!nepali_input::valid_alias("ka;", "।"));
    std::fs::remove_dir_all(directory).unwrap();
}

#[test]
fn alternate_commit_keep_roman_and_focus_reset() {
    let mut composer = Composer::new(Learning::default());
    type_word(&mut composer, "din");
    composer.process(Key::Next);
    assert_eq!(composer.process(Key::Accept).commit, "दीन");
    type_word(&mut composer, "naam");
    assert_eq!(composer.process(Key::KeepRoman).commit, "naam");
    type_word(&mut composer, "din");
    assert_eq!(composer.process(Key::Toggle).commit, "din");
    assert!(!composer.process(Key::Character('h')).consumed);
    composer.process(Key::Toggle);
    type_word(&mut composer, "nepal");
    assert!(composer.process(Key::Cancel).commit.is_empty());
    assert!(composer.roman().is_empty());
    assert!(!composer.process(Key::Backspace).consumed);
}

#[test]
fn learns_explicit_choices_and_persists_across_restarts() {
    let directory = std::env::temp_dir().join(format!("nepali-input-test-{}", std::process::id()));
    let path = directory.join("learned.tsv");
    let learning = Learning::at(path.clone()).unwrap();
    learning.clear().unwrap();
    let mut composer = Composer::new(learning.clone());
    type_word(&mut composer, "din");
    assert_eq!(composer.process(Key::Character(' ')).commit, "दिन ");
    for _ in 0..2 {
        type_word(&mut composer, "din");
        assert_eq!(composer.choose(1).commit, "दीन");
    }
    assert_eq!(std::fs::read_to_string(&path).unwrap(), "din\tदीन\t2\n");
    let reloaded = Learning::at(path).unwrap();
    let mut composer = Composer::new(reloaded.clone());
    type_word(&mut composer, "din");
    assert_eq!(composer.process(Key::Character(' ')).commit, "दीन ");
    reloaded.clear().unwrap();
    type_word(&mut composer, "din");
    assert_eq!(composer.candidates()[0], "दिन");
    std::fs::remove_dir(directory).unwrap();
}
