# Nepali Phonetic

An offline Roman-to-Unicode Nepali input method. The prototype runs on desktop Linux through IBus. The transliteration, ranking, editing state and learning are in Rust. A small Python/PyGObject adapter talks to IBus. There are no Cargo dependencies or runtime network services.

## Try on Linux

On Ubuntu or Debian, the runtime needs IBus, system Python 3, PyGObject and the IBus typelibs. Use an IBus desktop session. The optional preview needs GTK 3 and its typelibs. Building from source requires Rust and Cargo.

```sh
sudo apt install ibus python3-gi gir1.2-ibus-1.0 gir1.2-gtk-3.0
cargo build --release --offline
```

For a temporary session, keep the following first command running. In a second terminal, select the registered engine. After trying it, switch to another input source before stopping the engine.

```sh
/usr/bin/python3 linux/ibus_engine.py
```

```sh
ibus engine nepali-phonetic
/usr/bin/python3 linux/preview.py
```

### Add it to the desktop input menu

On Debian or Ubuntu, build the package for your architecture and install it through APT. Building the package uses the Debian packaging tools and `readelf` from binutils.

```sh
sh linux/build-deb.sh
```

Install the generated package using its path. For example, on amd64:

```sh
sudo apt install ./target/nepali-phonetic_0.1.9_amd64.deb
```

Sign out and back in, then open GNOME **Settings → Keyboard → Input Sources**, add **Nepali Phonetic** under Nepali, and switch to it. Other IBus desktops can add it through `ibus-setup`. Open the installed preview with `/usr/lib/nepali-input/preview.py`.

If GNOME only shows **Other** after a fresh install, the running IBus service may still have the old registry. On Ubuntu GNOME, restart the user service or sign out and back in. Then reopen Settings and check for the engine.

```sh
systemctl --user restart org.freedesktop.IBus.session.GNOME.service
ibus list-engine | grep -F nepali-phonetic
```

To remove it, remove it from your input sources, run `sudo apt remove nepali-phonetic`, and sign out and back in. Learning data is per user and can be cleared separately.

## Typing

| Text or key | Behavior |
|---|---|
| `mero naam` then Space | `मेरो नाम `. Space inserts one separator. |
| `ma nepali hu` | `म नेपाली हुँ` as words are committed. |
| `din` | Offers `दिन` and `दीन`. Press a displayed number, click, or use ↑/↓ and Enter. Number and mouse selection commit the word directly. |
| `ka` | Offers `क`, `क्` (halant), `कँ` (chandrabindu), and `कं` (anusvara). Press a number to insert a form without adding a space. Type `kra` for the conjunct `क्र`. |
| Backspace | Edit the Roman letters while the word is still being composed. |
| Escape | Keep the current word in Roman letters. |
| Ctrl+Shift+Space | Toggle between Nepali and literal entry. The panel mode menu provides the same action. |
| `.` | Insert Nepali full stop `।`. In English mode or fields that use literal typing, it enters a regular period. |
| `*` or `**` after a sound | Add anusvara `ं` or chandrabindu `ँ`. Use English mode to type a literal asterisk. |
| `aa`, `ii`, `uu`, `T`, `Th`, `D`, `Dh`, `N`, `Sh` | Specify a long vowel or an explicit retroflex sound in phonetic fallback. |

Punctuation commits the current word. Changing focus clears an unfinished word. A field that reports a password, PIN, private hint, URL, email, phone or numeric purpose receives literal typing. For mixed-language text in other fields, use English mode as needed.

Explicitly choosing the same candidate twice can move it to the top for that Roman spelling. Local counts live in `${XDG_STATE_HOME:-~/.local/state}/nepali-input/learned.tsv`. Use **Clear learned choices** in the IBus panel menu to delete them. Launch the engine with `NEPALI_INPUT_LEARNING=0` to disable learning for that process.

## Fonts

The bundled typing preview uses **Kalimati** by default, with Noto Sans Devanagari as its fallback. Install Kalimati as a system or user font if it is missing. Check font resolution with `fc-match Kalimati`. The font file is supplied by your system.

IBus delegates candidate rendering to the desktop panel. The standalone IBus GTK panel offers **Use custom font** in IBus Preferences. Choose Kalimati there if you want the popup to match. GNOME Shell draws its own panel and can apply its own fonts. Committed Unicode text uses the destination application's document font.

## Development and scope

```sh
cargo test --offline
cargo clippy --offline --all-targets -- -D warnings
cargo build --release --offline
dbus-run-session -- /usr/bin/python3 tests/ibus_smoke.py
sh linux/stage.sh target/stage
dbus-run-session -- /usr/bin/python3 tests/ibus_smoke.py --stage target/stage
```

Add `--gtk` to the smoke test on a desktop with GTK 3 to verify guide lookup and confirm IBus can use shortcuts saved in GTK.

The starter dictionary in `data/words.tsv` is a small, hand-curated list. The phonetic fallback handles unseen words, but informal Roman spelling can map to several valid Nepali spellings. Aksharantar ingestion, human language evaluation, and context-aware ranking are future milestones. macOS InputMethodKit, Windows TSF, and Fcitx5 are separate integrations that remain to be built and tested.

[IBus component registry](https://ibus.github.io/docs/ibus-1.5/IBusRegistry.html) · [IBus engine API](https://ibus.github.io/docs/ibus-1.5/IBusEngine.html) · [Aksharantar licensing](https://huggingface.co/datasets/ai4bharat/Aksharantar#licensing-information)

## Releases and automatic updates

GitHub builds the Linux package and publishes release files when a matching version tag is pushed. The signed APT archive is deployed separately by running the release workflow from the default branch. This keeps the update channel on the maintained version when historical releases are added.

### Enable updates on Ubuntu or Debian

Install a current Debian package from [GitHub Releases](https://github.com/Nacrose/nepali-input-tools/releases/latest) first. The official update archive uses the signing fingerprint `AE9BB411EE1A7746ACA51C5E9F80EE247EA98027`.

```sh
sudo apt install unattended-upgrades
curl -fL -o nepali-input-tools.asc https://nacrose.github.io/nepali-input-tools/nepali-input-tools.asc
sudo /usr/lib/nepali-input/enable-updates.sh nepali-input-tools.asc AE9BB411EE1A7746ACA51C5E9F80EE247EA98027
sudo apt update
apt-cache policy nepali-phonetic
```

With the system's periodic package refresh and unattended upgrades enabled, future releases install on that schedule. The APT source has its own signing key and the configuration allows only Nepali Phonetic packages from the Pages host. The input engine itself continues to work offline. Restart the IBus session or sign out and back in to use an installed upgrade.

To opt out, remove the dedicated files `/etc/apt/sources.list.d/nepali-input-tools.sources`, `/etc/apt/preferences.d/nepali-input-tools`, `/etc/apt/apt.conf.d/52nepali-input-tools`, and `/etc/apt/keyrings/nepali-input-tools.gpg`. This preserves the installed package.

### Maintainer setup

In the repository's Pages settings, select **GitHub Actions**. Set the repository secret `NEPALI_APT_SIGNING_KEY` to an ASCII-armored export of the project's dedicated unattended OpenPGP signing key. Keep a protected backup. Set `NEPALI_APT_SIGNING_FINGERPRINT` as a repository Actions variable to the key's full primary fingerprint. Publish that fingerprint through a separate trusted channel for users to verify at setup. Push version tags from the maintained branch in increasing order. Keep the `github-pages` environment restricted to the default branch. Run **Release Linux package** from that branch to publish the current APT archive. To backfill releases from preserved source commits, pass comma-separated `version=commit` pairs in the **backfill** input, oldest first.

[GitHub Pages workflow setup](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages) · [Ubuntu unattended upgrades](https://documentation.ubuntu.com/security/security-updates/)

## Typing guide and personal shortcuts

Open **Nepali Phonetic** from your app launcher or choose **Typing guide and shortcuts** from the IBus menu. On a source checkout, run `/usr/bin/python3 linux/preview.py --guide` after building the library.

Search the guide by Roman keys or paste a Nepali letter, conjunct, or word to look up a verified key sequence. For example, `ङ्ग` shows `ngga` and the parts `ng + ga` → `ङ् + ग`. Select an example or type a combination into the live field to see its current candidates in Kalimati.

In **Shortcuts**, enter a Roman shortcut and paste or type its Nepali output. A letters-only shortcut such as `aakash` → **आकाश** puts that spelling first. A shortcut ending in a semicolon, such as `k;` → **क्**, inserts the output immediately without a space. When no matching shortcut exists, the semicolon acts as punctuation. Shortcuts are case-sensitive and apply to exact spellings. The keyboard reloads them at the start of each word.

To edit an existing mapping, select it in the list and save a replacement. **Remove shortcut** deletes the selected mapping. **Reset shortcuts** clears the list after confirmation. Shortcuts are stored offline in `${XDG_CONFIG_HOME:-~/.config}/nepali-input/aliases.tsv`.

## Paste Preeti

Open the **Preeti converter** tab and select **Preeti → Unicode**. Paste the plain text copied from a Preeti document into **Preeti source**, then choose **Convert to Unicode**. The output is Unicode Devanagari rendered in Kalimati. Click a letter, click a conjunct, or select a word to see its Roman key sequence where the typing engine can verify one. **Copy Unicode** copies the entire converted text.

For example, the legacy text `df]/Ë` converts to **मोरङ्ग**. Click **ङ्ग** in the output to see `ngga` and its breakdown `ng + ga` → `ङ् + ग`.

Conversion runs offline. Paste only the Preeti portions of mixed-language documents because plain-text paste loses font information and Preeti shares codes with English letters. Existing Unicode Nepali runs are preserved. Use selectable text from the source document.

For **Unicode → Preeti**, paste Unicode Nepali and choose **Convert to Preeti**. Click **Copy Preeti**, paste as plain text into the destination app, and apply the Preeti font. If the font is installed, the preview shows its glyphs. Otherwise, it shows the encoded characters. Unsupported Unicode characters are preserved and reported so you can review the copy.

The mappings and reshaping rules are adapted from [legacy-fonts-to-unicode at 38597be](https://github.com/osamamumtaz01/legacy-fonts-to-unicode/blob/38597beabe78f9ac4f36a66073eae3194014521f/src/preeti.ts), based on preeti2unicode and unicode-to-preeti. The upstream notices are in `licenses/preeti-converter-MIT.txt` and `licenses/preeti-reverse-ISC.txt`.

## Native macOS and Windows development

See [native system-wide input methods](native/README.md) for development builds, installation for testing, and release signing requirements.

## Find or build a character

Open **Nepali Phonetic** to see the start screen. Its three actions open a working example for the typing pad, the character chart, or Preeti conversion. An example leaves existing typing and Preeti text intact.

In **Characters → Character chart**, select a vowel, consonant, vowel sign, mark, or conjunct to see its name, a verified Roman sequence when available, and a **Copy** button. For combining marks, the guide shows how the mark works with **क** and copies the mark itself.

In **Characters → Build a character**, choose a consonant, optionally join another consonant with a halant, and add a vowel sign or ending mark. **Try ङ् + ग** builds **ङ्ग** and shows **ngga**. Forms without a verified Roman sequence can still be copied as Unicode.
