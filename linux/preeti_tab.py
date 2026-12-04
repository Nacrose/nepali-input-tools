"""Paste legacy text, then inspect the resulting Unicode Devanagari."""
from bisect import bisect_right
import re

from gi.repository import Gdk, Gtk

from guide import box, devanagari, label, scroller, typing_recipe
from preeti import AKSHARA, from_unicode, to_unicode

MAX_INPUT = 20_000
UNRESOLVED_ASCII = re.compile(r"[A-Za-z]")
UNRESOLVED_DEVANAGARI = re.compile(r"[\u0900-\u097f\u200c\u200d]")
INSPECT_HINT = "Click a letter or conjunct in the Unicode result to see its Roman keys."


def text_view(editable):
    view = Gtk.TextView(editable=editable, wrap_mode=Gtk.WrapMode.WORD_CHAR)
    view.props.im_module = "gtk-im-context-simple"
    view.set_left_margin(10)
    view.set_right_margin(10)
    view.set_top_margin(8)
    view.set_bottom_margin(8)
    return view


def buffer_text(buffer):
    return buffer.get_text(*buffer.get_bounds(), False)


class PreetiTab:
    def __init__(self, core):
        self.composer = core.composer()
        self.widget = box()
        self.direction = Gtk.ComboBoxText(halign=Gtk.Align.START)
        self.direction.append("to-unicode", "Preeti → Unicode")
        self.direction.append("to-preeti", "Unicode → Preeti")
        self.direction.get_accessible().set_name("Conversion direction")
        self.widget.pack_start(self.direction, False, False, 0)
        self.instructions = label("")
        self.widget.pack_start(self.instructions, False, False, 0)
        self.source = text_view(editable=True)
        self.output = text_view(editable=False)
        devanagari(self.output, "textview")
        preeti_style = Gtk.CssProvider()
        preeti_style.load_from_data(b'textview.preeti-result { font-family: "Preeti", monospace; }')
        self.output.get_style_context().add_provider(preeti_style, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.source_buffer = self.source.get_buffer()
        self.output_buffer = self.output.get_buffer()
        self.result = ""
        self.units = []
        self.starts = []
        self.mode = None
        self.sources = {"to-unicode": "", "to-preeti": ""}
        self.headings = []

        panes = Gtk.Paned(orientation=Gtk.Orientation.VERTICAL)
        for view, title, pack in [
            (self.source, "Preeti source", panes.pack1),
            (self.output, "Unicode result", panes.pack2),
        ]:
            group = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
            heading = label(title)
            heading.set_mnemonic_widget(view)
            self.headings.append(heading)
            group.pack_start(heading, False, False, 0)
            group.pack_start(scroller(view), True, True, 0)
            group.set_size_request(-1, 100)
            pack(group, True, False)
        self.widget.pack_start(panes, True, True, 0)

        actions = Gtk.Box(spacing=8)
        self.convert = Gtk.Button(label="Convert Preeti")
        self.convert.set_sensitive(False)
        self.convert.connect("clicked", self.convert_text)
        self.copy = Gtk.Button(label="Copy Unicode")
        self.copy.set_sensitive(False)
        self.copy.connect("clicked", self.copy_text)
        for button in (self.convert, self.copy):
            actions.pack_start(button, False, False, 0)
        self.widget.pack_start(actions, False, False, 0)

        self.status = label("")
        self.recipe = label(INSPECT_HINT)
        self.recipe.set_selectable(True)
        devanagari(self.recipe, "label")
        self.widget.pack_start(self.status, False, False, 0)
        self.widget.pack_start(self.recipe, False, False, 0)
        self.source_buffer.connect("changed", self.source_changed)
        self.output_buffer.connect("mark-set", self.inspect_cursor)
        self.direction.connect("changed", self.direction_changed)
        self.direction.set_active_id("to-unicode")

    @property
    def to_preeti(self):
        return self.mode == "to-preeti"

    def direction_changed(self, *_):
        if self.mode:
            self.sources[self.mode] = buffer_text(self.source_buffer)
        self.mode = self.direction.get_active_id()
        style = self.output.get_style_context()
        if self.to_preeti:
            self.instructions.set_text("Paste Unicode Nepali. Apply the Preeti font to the copied result in your document.")
            self.headings[0].set_text("Unicode source")
            self.headings[1].set_text("Preeti result")
            self.convert.set_label("Convert to Preeti")
            self.copy.set_label("Copy Preeti")
            style.add_class("preeti-result")
        else:
            self.instructions.set_text("Paste plain text from a Preeti document. Paste only the Preeti portion of mixed-language text.")
            self.headings[0].set_text("Preeti source")
            self.headings[1].set_text("Unicode result")
            self.convert.set_label("Convert to Unicode")
            self.copy.set_label("Copy Unicode")
            style.remove_class("preeti-result")
        self.source_buffer.set_text(self.sources[self.mode])
        self.source_changed(self.source_buffer)

    def source_changed(self, buffer):
        self.convert.set_sensitive(buffer.get_char_count() > 0)
        self.copy.set_sensitive(False)
        self.result = ""
        self.starts.clear()
        self.units.clear()
        self.output_buffer.set_text("")
        self.status.set_text("")
        self.recipe.set_text("" if self.to_preeti else INSPECT_HINT)

    def convert_text(self, *_):
        if self.source_buffer.get_char_count() > MAX_INPUT:
            self.status.set_text("Paste up to 20,000 characters at a time.")
            return
        source = buffer_text(self.source_buffer)
        if self.to_preeti:
            self.result = from_unicode(source)
            self.output_buffer.set_text(self.result)
            self.copy.set_sensitive(bool(self.result))
            warnings = []
            families = self.output.get_pango_context().list_families()
            if not any(family.get_name().casefold() == "preeti" for family in families):
                warnings.append("The Preeti font is missing, so the preview shows the encoded characters.")
            if UNRESOLVED_DEVANAGARI.search(self.result):
                warnings.append("Some Unicode characters could not be encoded as Preeti.")
            self.status.set_text(" ".join(warnings))
            return
        self.result = to_unicode(source)
        self.units = list(AKSHARA.finditer(self.result))
        self.starts = [unit.start() for unit in self.units]
        self.output_buffer.set_text(self.result)
        self.recipe.set_text(INSPECT_HINT)
        self.copy.set_sensitive(bool(self.result))
        self.status.set_text(
            "Some characters remained in Latin script. Check them against the original."
            if UNRESOLVED_ASCII.search(self.result) else ""
        )

    def inspect_cursor(self, buffer, _location, mark):
        if self.to_preeti or mark not in (buffer.get_insert(), buffer.get_selection_bound()) or not self.result:
            return
        selection = buffer.get_selection_bounds()
        if selection:
            query = buffer.get_text(*selection, False).strip()
        else:
            offset = buffer.get_iter_at_mark(buffer.get_insert()).get_offset()
            index = bisect_right(self.starts, offset) - 1
            if index < 0 or offset > self.units[index].end():
                self.recipe.set_text(INSPECT_HINT)
                return
            query = self.units[index].group()
        recipe = typing_recipe(self.composer, query)
        self.recipe.set_text(recipe[1] if recipe else f"No verified Roman keys for {query}.")

    def copy_text(self, *_):
        if self.result:
            Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(self.result, -1)
            self.status.set_text("Preeti text copied. Apply the Preeti font after pasting." if self.to_preeti else "Unicode copied.")
