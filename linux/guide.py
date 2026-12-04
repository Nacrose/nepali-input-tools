"""Searchable phonetic guide and personal shortcut settings."""
import re

from gi.repository import Gtk

import aliases
from core import Key

GROUPS = (
    ("Vowels", "a aa i ii u uu e ai o au"),
    ("Consonants", "ka kha ga gha nga cha chha ja jha Ta Tha Da Dha Na ta tha da dha na pa pha ba bha ma ya ra la va sha Sha sa ha"),
    ("Vowel signs with क", "ka kaa ki kii ku kuu ke kai ko kau"),
    ("Conjuncts", "kra ksha gya tra ngga"),
    ("Nasal marks", "ka* ka**"),
    ("Common words", "namaste mero naam nepal"),
)
SPELLING = re.compile(r"[A-Za-z]+(?:\*{1,2}|;)?")


def box():
    widget = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    widget.set_border_width(14)
    return widget


def label(value):
    widget = Gtk.Label(label=value, xalign=0)
    widget.set_line_wrap(True)
    return widget


def roman_entry(text):
    entry = Gtk.Entry(placeholder_text=text)
    entry.props.im_module = "gtk-im-context-simple"
    entry.set_max_length(64)
    return entry


def devanagari(widget, selector):
    css = Gtk.CssProvider()
    css.load_from_data(
        f'{selector} {{ font-family: "Kalimati", "Noto Sans Devanagari", sans-serif; font-size: 17pt; }}'.encode()
    )
    widget.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


def scroller(widget):
    result = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
    result.add(widget)
    return result


def columns(store, titles, nepali_column):
    tree = Gtk.TreeView(model=store)
    for index, title in enumerate(titles):
        renderer = Gtk.CellRendererText()
        if index == nepali_column:
            renderer.set_property("font", "Kalimati, Noto Sans Devanagari 16")
        tree.append_column(Gtk.TreeViewColumn(title, renderer, text=index))
    return tree


def inspect(composer, spelling):
    composer.key(Key.CANCEL)
    if not SPELLING.fullmatch(spelling) or len(spelling) > 64:
        return []
    committed = []
    for letter in spelling:
        if composer.key(Key.CHARACTER, ord(letter)):
            if composer.commit:
                committed.append(composer.commit)
        else:
            committed.append(letter)
    prefix = "".join(committed)
    return [prefix + word for word in composer.candidates] if composer.candidates else [prefix]


def typing_recipe(composer, nepali, suggested_spelling=""):
    parts = composer.reverse_keys(nepali)
    derived = "".join(keys for keys, _ in parts)
    for spelling in dict.fromkeys((suggested_spelling, derived)):
        if not spelling:
            continue
        options = inspect(composer, spelling)
        if nepali not in options:
            continue
        candidate = options.index(nepali) + 1
        action = "Press Space" if candidate == 1 else f"Choose {candidate}"
        description = f"{spelling} → {nepali}   ·   {action}"
        if spelling == derived and len(parts) > 1:
            roman_parts = " + ".join(keys for keys, _ in parts)
            letters = " + ".join(letter for _, letter in parts)
            description += f"\n{roman_parts} → {letters}"
        return spelling, description
    return None


class Guide:
    def __init__(self, core):
        self.composer = core.composer()
        self.widget = box()
        self.widget.pack_start(label("Search by Roman keys or Nepali output. Select a row to try it."), False, False, 0)
        self.search = Gtk.SearchEntry(placeholder_text="Paste Nepali, e.g. ङ्ग, or search Roman keys")
        self.search.props.im_module = "gtk-im-context-simple"
        self.widget.pack_start(self.search, False, False, 0)
        self.lookup = label("")
        self.lookup.set_selectable(True)
        devanagari(self.lookup, "label")
        self.widget.pack_start(self.lookup, False, False, 0)
        self.try_field = roman_entry("Try a combination, e.g. ka**")
        self.result = label("")
        self.result.set_selectable(True)
        devanagari(self.result, "label")
        self.widget.pack_start(self.try_field, False, False, 0)
        self.widget.pack_start(self.result, False, False, 0)
        self.store = Gtk.ListStore(str, str, str)
        self.filter = self.store.filter_new()
        self.filter.set_visible_func(self.matches)
        tree = columns(self.filter, ("Roman keys", "Nepali output", "Type"), 1)
        tree.get_selection().connect("changed", self.select)
        self.widget.pack_start(scroller(tree), True, True, 0)
        self.search.connect("search-changed", self.search_changed)
        self.try_field.connect("changed", self.update)
        self.refresh({})
        self.try_field.set_text("ka")

    def matches(self, model, row, _data):
        query = self.search.get_text().strip().casefold()
        return any(query in value.casefold() for value in model[row])

    def search_changed(self, *_):
        self.filter.refilter()
        query = self.search.get_text().strip()
        self.lookup.set_text("")
        recipe = typing_recipe(self.composer, query)
        if recipe:
            spelling, description = recipe
            self.lookup.set_text(description)
            self.try_field.set_text(spelling)

    def select(self, selection):
        model, row = selection.get_selected()
        if row is not None:
            self.try_field.set_text(model[row][0])

    def update(self, *_):
        spelling = self.try_field.get_text()
        values = inspect(self.composer, spelling)
        self.result.set_text("  ·  ".join(values) if values else "Enter one Roman combination.")

    def refresh(self, shortcuts):
        self.store.clear()
        for category, keys in GROUPS:
            for spelling in keys.split():
                values = inspect(self.composer, spelling)
                if values:
                    self.store.append((spelling, values[0], category))
                    if category == "Consonants":
                        for value in values:
                            if value.endswith("्"):
                                self.store.append((spelling, value, "Halant · choose this candidate"))
        for spelling, nepali in sorted(shortcuts.items()):
            self.store.append((spelling, nepali, "Personal shortcut"))
        self.update()


class ShortcutSettings:
    def __init__(self, core, guide):
        self.core = core
        self.guide = guide
        self.widget = box()
        self.widget.pack_start(label(
            "Use Roman letters and an optional final semicolon. A shortcut ending in ; inserts immediately. "
            "A letters-only shortcut becomes the first suggestion."
        ), False, False, 0)
        self.roman = roman_entry("Roman shortcut, e.g. k;")
        self.nepali = Gtk.Entry(placeholder_text="Nepali output, e.g. क्", max_length=64)
        devanagari(self.nepali, "entry")
        fields = Gtk.Box(spacing=8)
        fields.pack_start(self.roman, True, True, 0)
        fields.pack_start(self.nepali, True, True, 0)
        self.widget.pack_start(fields, False, False, 0)
        buttons = Gtk.Box(spacing=8)
        for text, action in [("Save shortcut", self.save), ("Remove shortcut", self.remove), ("Reset shortcuts", self.reset)]:
            button = Gtk.Button(label=text)
            button.connect("clicked", action)
            buttons.pack_start(button, False, False, 0)
        self.widget.pack_start(buttons, False, False, 0)
        self.status = label("")
        self.widget.pack_start(self.status, False, False, 0)
        self.store = Gtk.ListStore(str, str)
        tree = columns(self.store, ("Roman shortcut", "Nepali output"), 1)
        tree.get_selection().connect("changed", self.select)
        self.widget.pack_start(scroller(tree), True, True, 0)
        try:
            self.refresh(self.load())
        except (OSError, ValueError) as error:
            self.status.set_text(str(error))

    def load(self):
        return aliases.load(self.core.alias_file, self.core.valid_alias)

    def refresh(self, rows):
        self.store.clear()
        for roman, nepali in sorted(rows.items()):
            self.store.append((roman, nepali))
        self.guide.refresh(rows)

    def select(self, selection):
        model, row = selection.get_selected()
        if row is not None:
            self.roman.set_text(model[row][0])
            self.nepali.set_text(model[row][1])

    def confirm(self, message):
        dialog = Gtk.MessageDialog(
            transient_for=self.widget.get_toplevel(), modal=True,
            message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.OK_CANCEL, text=message,
        )
        accepted = dialog.run() == Gtk.ResponseType.OK
        dialog.destroy()
        return accepted

    def persist(self, rows, message):
        aliases.save(self.core.alias_file, rows)
        self.refresh(rows)
        self.status.set_text(message)

    def save(self, *_):
        roman, nepali = self.roman.get_text().strip(), self.nepali.get_text().strip()
        if not self.core.valid_alias(roman, nepali):
            self.status.set_text("Enter Roman letters, an optional final ;, and a Devanagari output.")
            return
        try:
            rows = self.load()
            if roman in rows and rows[roman] != nepali:
                if not self.confirm(f"Replace {roman} → {rows[roman]} with {roman} → {nepali}?"):
                    return
            elif roman not in rows and not roman.endswith(";"):
                current = inspect(self.guide.composer, roman)
                if current and current[0] != nepali:
                    if not self.confirm(f"Make {nepali} the first suggestion for {roman}? "
                                        f"The current first suggestion is {current[0]}."):
                        return
            rows[roman] = nepali
            self.persist(rows, f"Saved {roman} → {nepali}.")
        except (OSError, ValueError) as error:
            self.status.set_text(str(error))

    def remove(self, *_):
        roman = self.roman.get_text().strip()
        try:
            rows = self.load()
            if roman not in rows:
                self.status.set_text("Select a saved shortcut to remove.")
                return
            del rows[roman]
            self.persist(rows, f"Removed {roman}.")
            self.roman.set_text("")
            self.nepali.set_text("")
        except (OSError, ValueError) as error:
            self.status.set_text(str(error))

    def reset(self, *_):
        if not self.confirm("Remove all personal shortcuts?"):
            return
        try:
            self.persist({}, "Personal shortcuts reset.")
            self.roman.set_text("")
            self.nepali.set_text("")
        except (OSError, ValueError) as error:
            self.status.set_text(str(error))
