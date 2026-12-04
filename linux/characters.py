"""Browse Devanagari characters and assemble a consonant cluster."""
from unicodedata import name

from gi.repository import Gdk, Gtk

from guide import box, devanagari, label, typing_recipe

VOWELS = "अ आ इ ई उ ऊ ऋ ए ऐ ओ औ".split()
CONSONANTS = "क ख ग घ ङ च छ ज झ ञ ट ठ ड ढ ण त थ द ध न प फ ब भ म य र ल व श ष स ह".split()
VOWEL_SIGNS = "ा ि ी ु ू ृ े ै ो ौ".split()
ENDING_MARKS = "् ँ ं ः".split()
CONJUNCTS = {
    "ङ्ग": "Nga + ga",
    "क्र": "Ka + ra",
    "क्ष": "Ka + ssa",
    "त्र": "Ta + ra",
    "ज्ञ": "Ja + nya",
    "श्र": "Sha + ra",
    "क्त": "Ka + ta",
    "द्ध": "Da + dha",
    "न्न": "Na + na",
    "न्द": "Na + da",
}
CONJUNCT_SPELLINGS = {"ज्ञ": "gya", "क्ष": "ksha"}


def character_name(character):
    if character in CONJUNCTS:
        return f"{CONJUNCTS[character]} conjunct"
    return name(character).removeprefix("DEVANAGARI ").capitalize()


def combining(character):
    return character in VOWEL_SIGNS or character in ENDING_MARKS


def combo(values, empty=None):
    result = Gtk.ComboBoxText()
    if empty:
        result.append("none", empty)
    for character in values:
        display = "◌" + character if combining(character) else character
        result.append(character, f"{display}   {character_name(character)}")
    result.set_active(0)
    return result


def active(field):
    value = field.get_active_id()
    return "" if value in (None, "none") else value


class Result:
    def __init__(self, composer):
        self.composer = composer
        self.value = ""
        self.widget = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        self.shape = label("")
        self.shape.set_selectable(True)
        devanagari(self.shape, "label")
        self.keys = label("")
        self.keys.set_selectable(True)
        devanagari(self.keys, "label")
        self.copy = Gtk.Button(label="Copy")
        self.copy.set_sensitive(False)
        self.copy.set_halign(Gtk.Align.START)
        self.copy.connect("clicked", self.copy_text)
        self.status = label("")
        for widget in (self.shape, self.keys, self.copy, self.status):
            self.widget.pack_start(widget, False, False, 0)

    def show(self, value, title="", example=""):
        self.value = value
        self.status.set_text("")
        shape = "◌" + value if example else value
        self.shape.set_text(f"{shape}   {title}".strip())
        target = example or value
        recipe = typing_recipe(self.composer, target, CONJUNCT_SPELLINGS.get(target, ""))
        if recipe:
            description = recipe[1]
            if example:
                description = "With क as an example\n" + description
        elif example:
            description = f"Example with क gives {example}. No verified Roman keys."
        else:
            description = "No verified Roman keys for this form. You can copy its Unicode text."
        self.keys.set_text(description)
        self.copy.set_sensitive(bool(value))

    def copy_text(self, *_):
        if self.value:
            Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(self.value, -1)
            self.status.set_text("Copied.")


class CharacterChart:
    def __init__(self, composer):
        self.widget = box()
        self.result = Result(composer)
        self.tiles = {}
        self.widget.pack_start(label("Choose a shape to see its name and how to type it."), False, False, 0)
        groups = Gtk.Notebook()
        for title, letters in [
            ("Vowels", VOWELS),
            ("Consonants", CONSONANTS),
            ("Vowel signs and marks", VOWEL_SIGNS + ENDING_MARKS),
            ("Conjuncts", CONJUNCTS),
        ]:
            page = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE)
            page.set_min_children_per_line(5)
            page.set_max_children_per_line(9)
            page.set_row_spacing(5)
            page.set_column_spacing(5)
            page.set_border_width(8)
            for letter in letters:
                tile = Gtk.Button(label="◌" + letter if combining(letter) else letter)
                tile.set_tooltip_text(character_name(letter))
                tile.get_accessible().set_name(character_name(letter))
                devanagari(tile, "button label")
                tile.connect("clicked", lambda _, value=letter: self.select(value))
                self.tiles[letter] = (tile, groups.get_n_pages())
                page.add(tile)
            scroll = Gtk.ScrolledWindow()
            scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            scroll.add(page)
            groups.append_page(scroll, Gtk.Label(label=title))
        self.groups = groups
        self.widget.pack_start(groups, True, True, 0)
        self.widget.pack_start(self.result.widget, False, False, 0)
        self.select("अ")

    def select(self, letter):
        _, page = self.tiles[letter]
        self.groups.set_current_page(page)
        example = f"क{letter}" if combining(letter) else ""
        self.result.show(letter, character_name(letter), example)


class CharacterBuilder:
    def __init__(self, composer):
        self.widget = box()
        self.widget.pack_start(label(
            "Start with a consonant. Join another with a halant, or add a vowel sign and an ending mark."
        ), False, False, 0)
        self.first = combo(CONSONANTS)
        self.second = combo(CONSONANTS, "None")
        self.vowel = combo(VOWEL_SIGNS, "None")
        self.ending = combo(ENDING_MARKS, "None")
        self.result = Result(composer)

        grid = Gtk.Grid(row_spacing=8, column_spacing=10)
        for row, (title, field) in enumerate([
            ("First consonant", self.first),
            ("Join a consonant with halant", self.second),
            ("Vowel sign", self.vowel),
            ("Ending mark", self.ending),
        ]):
            heading = label(title)
            heading.set_mnemonic_widget(field)
            field.set_hexpand(True)
            grid.attach(heading, 0, row, 1, 1)
            grid.attach(field, 1, row, 1, 1)
            field.connect("changed", self.update)
        self.widget.pack_start(grid, False, False, 0)

        example = Gtk.Button(label="Try ङ् + ग")
        example.set_halign(Gtk.Align.START)
        example.connect("clicked", lambda *_: self.run_example())
        self.widget.pack_start(example, False, False, 0)
        self.widget.pack_start(self.result.widget, False, False, 0)
        self.update()

    def run_example(self):
        self.vowel.set_active_id("none")
        self.ending.set_active_id("none")
        self.first.set_active_id("ङ")
        self.second.set_active_id("ग")

    def update(self, *_):
        value = active(self.first)
        second = active(self.second)
        if second:
            value += f"्{second}"
        ending = active(self.ending)
        self.vowel.set_sensitive(ending != "्")
        if ending != "्":
            value += active(self.vowel)
        self.result.show(value + ending)


class Characters:
    def __init__(self, core):
        self.composer = core.composer()
        self.widget = Gtk.Notebook()
        self.chart = CharacterChart(self.composer)
        self.builder = CharacterBuilder(self.composer)
        self.widget.append_page(self.chart.widget, Gtk.Label(label="Character chart"))
        self.widget.append_page(self.builder.widget, Gtk.Label(label="Build a character"))

    def show_example(self):
        self.widget.set_current_page(0)
        self.chart.select("ङ्ग")
