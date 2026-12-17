import html
import json
import os
import subprocess
from PyQt6.QtCore import Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QTextEdit, QVBoxLayout, QWidget
from PyQt6.sip import isdeleted


def get_notes_theme(is_dark):
    text_primary = "#ffffff" if is_dark else "#000000"
    btn_bg = "rgba(128, 128, 128, 35)"
    btn_hover = "rgba(128, 128, 128, 65)"
    return f"""
    QLabel#NotesHeaderLabel {{
        color: {text_primary};
        font-family: 'Menlo';
        font-size: 10px;
        font-weight: bold;
    }}
    QTextEdit#NotesTextEditor {{
        background: transparent;
        color: {text_primary};
        font-family: 'Menlo';
        font-size: 11px;
        border: none;
        padding: 0px;
        margin: 0px;
    }}
    QPushButton#NotesCreateBtn {{
        color: {text_primary};
        background: {btn_bg};
        border-radius: 4px;
        font-family: 'Menlo';
        font-size: 9px;
        font-weight: bold;
        border: none;
        padding: 1px 7px;
        height: 16px;
    }}
    QPushButton#NotesCreateBtn:hover {{
        background: {btn_hover};
    }}
    QLabel#NotesStatusLabel {{
        font-family: 'Menlo';
        font-size: 9px;
        margin-left: 4px;
    }}
    """


def text_to_notes_html(text):
    lines = [l.strip() for l in text.strip().split("\n")]
    if not lines or not lines[0]:
        return ""
    title = html.escape(lines[0])
    body_parts = [f"<h1>{title}</h1>"]
    in_list = False
    for line in lines[1:]:
        if not line:
            if in_list:
                body_parts.append("</ul>")
                in_list = False
            body_parts.append("<br>")
            continue
        if line.startswith(("- ", "* ", "• ")):
            if not in_list:
                body_parts.append("<ul>")
                in_list = True
            body_parts.append(f"<li>{html.escape(line[2:].strip())}</li>")
        else:
            if in_list:
                body_parts.append("</ul>")
                in_list = False
            body_parts.append(f"<div>{html.escape(line)}</div>")
    if in_list:
        body_parts.append("</ul>")
    return "".join(body_parts)


class CreateNoteThread(QThread):
    finished_signal = pyqtSignal(bool, str)

    def __init__(self, raw_text):
        super().__init__()
        self.raw_text = raw_text

    def run(self):
        try:
            body_html = text_to_notes_html(self.raw_text)
            if not body_html:
                self.finished_signal.emit(False, "empty content")
                return
            script = """
on run argv
    set noteBody to item 1 of argv
    tell application "Notes"
        set targetFolder to default account
        try
            set targetFolder to folder "Quick Notes" of default account
        on error
            try
                set targetFolder to folder "Быстрые заметки" of default account
            on error
                try
                    set targetFolder to default folder of default account
                end try
            end try
        end try
        set newNote to make new note at targetFolder with properties {body:noteBody}
        return name of newNote
    end tell
end run
"""
            res = subprocess.run(["osascript", "-", body_html], input=script, text=True, capture_output=True)
            if res.returncode == 0:
                note_name = res.stdout.strip()
                self.finished_signal.emit(True, note_name)
            else:
                self.finished_signal.emit(False, res.stderr.strip())
        except Exception as e:
            self.finished_signal.emit(False, str(e))


class NotesTextEdit(QTextEdit):
    save_requested = pyqtSignal()

    def mousePressEvent(self, event):
        win = self.window()
        if win and hasattr(win, "request_keyboard_focus"):
            win.request_keyboard_focus()
        self.setFocus()
        super().mousePressEvent(event)

    def focusInEvent(self, event):
        win = self.window()
        if win and hasattr(win, "request_keyboard_focus"):
            win.request_keyboard_focus()
        super().focusInEvent(event)

    def focusOutEvent(self, event):
        win = self.window()
        if win and hasattr(win, "release_keyboard_focus"):
            win.release_keyboard_focus()
        super().focusOutEvent(event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if event.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.MetaModifier):
                self.save_requested.emit()
                self.clearFocus()
                win = self.window()
                if win and hasattr(win, "release_keyboard_focus"):
                    win.release_keyboard_focus(force=True)
                event.accept()
                return
        elif event.key() == Qt.Key.Key_S:
            if event.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.MetaModifier):
                self.save_requested.emit()
                self.clearFocus()
                win = self.window()
                if win and hasattr(win, "release_keyboard_focus"):
                    win.release_keyboard_focus(force=True)
                event.accept()
                return
        elif event.key() == Qt.Key.Key_Escape:
            self.clearFocus()
            win = self.window()
            if win and hasattr(win, "release_keyboard_focus"):
                win.release_keyboard_focus(force=True)
            event.accept()
            return
        super().keyPressEvent(event)


class NotesWidget4x4(QWidget):
    def __init__(self, ktools, config, save_cb=None):
        super().__init__()
        self.ktools = ktools
        self.config = config
        self.save_cb = save_cb
        self.worker = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(4)

        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(4)

        header = QLabel("quick notes")
        header.setObjectName("NotesHeaderLabel")
        header.setFixedHeight(14)
        header_layout.addWidget(header)

        self.status_label = QLabel("")
        self.status_label.setObjectName("NotesStatusLabel")
        header_layout.addWidget(self.status_label)

        header_layout.addStretch()

        self.btn_save = QPushButton("+ note")
        self.btn_save.setObjectName("NotesCreateBtn")
        self.btn_save.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_save.setToolTip("save to Apple Notes (⌘↵)")
        self.btn_save.clicked.connect(self.save_to_apple_notes)
        header_layout.addWidget(self.btn_save)

        layout.addLayout(header_layout)

        self.text_edit = NotesTextEdit()
        self.text_edit.setObjectName("NotesTextEditor")
        self.text_edit.setPlaceholderText("quick note (⌘↵)...")
        self.text_edit.document().setDocumentMargin(0)
        self.text_edit.setText(self.config.get("scratchpad_text", ""))
        self.text_edit.textChanged.connect(self.on_text_changed)
        self.text_edit.save_requested.connect(self.save_to_apple_notes)
        layout.addWidget(self.text_edit)

        self.save_timer = QTimer(self)
        self.save_timer.setSingleShot(True)
        self.save_timer.timeout.connect(self.do_save)

        self.update_theme()

    def update_theme(self):
        try:
            import AppKit
            defaults = AppKit.NSUserDefaults.standardUserDefaults()
            is_dark = defaults.stringForKey_("AppleInterfaceStyle") == "Dark" if defaults else True
        except Exception:
            is_dark = True
        self.setStyleSheet(get_notes_theme(is_dark))

    def on_text_changed(self):
        self.save_timer.start(500)

    def do_save(self):
        if isdeleted(self) or isdeleted(self.text_edit):
            return
        self.config["scratchpad_text"] = self.text_edit.toPlainText()
        if self.save_cb:
            self.save_cb()

    def save_to_apple_notes(self):
        text = self.text_edit.toPlainText().strip()
        if not text:
            self.show_status("empty", is_error=True)
            return

        self.btn_save.setEnabled(False)
        self.show_status("saving...")

        worker = CreateNoteThread(text)
        self.worker = worker
        worker.finished_signal.connect(self.on_note_created)

        def _clear_note_worker(w=worker):
            if self.worker is w:
                self.worker = None
            if not isdeleted(w):
                w.deleteLater()

        worker.finished.connect(_clear_note_worker)
        worker.start()

    def on_note_created(self, success, title_or_error):
        if isdeleted(self):
            return
        self.btn_save.setEnabled(True)
        if success:
            self.text_edit.clear()
            self.config["scratchpad_text"] = ""
            if self.save_cb:
                self.save_cb()
            self.show_status("✓ saved")
            if hasattr(self.ktools, "notify"):
                title_disp = (title_or_error if title_or_error else "new note").lower()
                self.ktools.notify(f"saved to apple notes: {title_disp}")
        else:
            self.show_status("error", is_error=True)
            if hasattr(self.ktools, "notify"):
                self.ktools.notify(f"notes error: {title_or_error}")

    def show_status(self, text, is_error=False):
        if isdeleted(self) or not hasattr(self, "status_label"):
            return
        self.status_label.setText(text)
        color = "#ff453a" if is_error else "#30d158"
        self.status_label.setStyleSheet(f"color: {color}; font-size: 9px; font-weight: bold; font-family: 'Menlo';")
        QTimer.singleShot(2500, self._clear_status)

    def _clear_status(self):
        if not isdeleted(self) and hasattr(self, "status_label") and not isdeleted(self.status_label):
            self.status_label.setText("")

    def clear_draft(self):
        self.text_edit.clear()
        self.config["scratchpad_text"] = ""
        if self.save_cb:
            self.save_cb()

    def get_context_menu_actions(self, menu):
        act_save = menu.addAction("save to Apple Notes (⌘↵)")
        act_save.triggered.connect(self.save_to_apple_notes)
        act_open = menu.addAction("open Apple Notes")
        act_open.triggered.connect(lambda: subprocess.Popen(["open", "-a", "Notes"]))
        act_clear = menu.addAction("clear draft")
        act_clear.triggered.connect(self.clear_draft)
        return [act_save, act_open, act_clear]

    def cleanup(self):
        if hasattr(self, "save_timer") and self.save_timer.isActive():
            self.save_timer.stop()
        if self.worker and self.worker.isRunning():
            self.worker.wait(1000)
        self.do_save()


class Plugin:
    WIDGET_ID = "notes"

    def __init__(self, ktools):
        self.ktools = ktools
        self.name = "kdashaddon_knotes"
        self.plugin_dir = os.path.dirname(os.path.abspath(__file__))
        self.config_path = os.path.join(self.plugin_dir, "kdashaddon_knotes.json")
        self.config = {}
        self._unloaded = False
        self._load_config()
        QTimer.singleShot(300, self.register)

    def _load_config(self):
        default_config = {"scratchpad_text": ""}
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    self.config = json.load(f)
                if "scratchpad_text" not in self.config:
                    self.config["scratchpad_text"] = ""
            except Exception:
                self.config = dict(default_config)
        else:
            self.config = dict(default_config)
            self._save_config()

    def _save_config(self):
        try:
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(self.config, f, ensure_ascii=False, indent=4)
        except Exception as e:
            print(f"knotes: failed to save config {e}")

    def create_widget(self, ktools, kdash_config=None, kdash_save_cb=None):
        if (
            not self.config.get("scratchpad_text")
            and isinstance(kdash_config, dict)
            and kdash_config.get("scratchpad_text")
        ):
            self.config["scratchpad_text"] = kdash_config["scratchpad_text"]
            self._save_config()
            del kdash_config["scratchpad_text"]
            if callable(kdash_save_cb):
                kdash_save_cb()
        return NotesWidget4x4(ktools, self.config, self._save_config)

    def get_kdash_widgets(self):
        return {
            self.WIDGET_ID: {
                "title": "quick notes",
                "size": "4x4",
                "is_addon": True,
                "factory": self.create_widget,
            }
        }

    def register(self):
        if getattr(self, "_unloaded", False):
            return
        kdash_plugin = self.ktools.plugins.get("kshelladdon_kdash")
        if kdash_plugin and hasattr(kdash_plugin, "register_widget") and getattr(kdash_plugin, "widget", None):
            if self.WIDGET_ID not in kdash_plugin.widgets_registry:
                kdash_plugin.register_widget(self.WIDGET_ID, self.get_kdash_widgets()[self.WIDGET_ID])
        else:
            QTimer.singleShot(250, self.register)

    def get_actions(self):
        return []

    def update_theme(self):
        kdash_plugin = self.ktools.plugins.get("kshelladdon_kdash")
        tab = getattr(kdash_plugin, "widget", None) if kdash_plugin else None
        if tab and hasattr(tab, "card_map"):
            card = tab.card_map.get(self.WIDGET_ID)
            if card and hasattr(card, "inner_widget") and hasattr(card.inner_widget, "update_theme"):
                card.inner_widget.update_theme()

    def unload(self):
        self._unloaded = True
        kdash_plugin = self.ktools.plugins.get("kshelladdon_kdash")
        if kdash_plugin and hasattr(kdash_plugin, "unregister_widget"):
            try:
                kdash_plugin.unregister_widget(self.WIDGET_ID)
            except Exception:
                pass
