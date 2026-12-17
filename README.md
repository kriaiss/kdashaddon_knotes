<div align="center">
    <pre>
    __                     __                
    |  | __ ____   ____   _/  |_ ____   ______
    |  |/ //    \ /  _ \  \   __/ __ \ /  ___/
    |    <|   |  (  <_> )  |  |\  ___/ \___ \ 
    |__|_ \___|  /\____/   |__| \___  >____  >
        \/     \/                   \/     \/ 
    </pre>
</div>
<p align="center">
    Quick scratchpad and Apple Notes widget addon for kdash.
</p>
<p align="center">
    <img src="https://img.shields.io/badge/python-3.9+-blue?style=flat-square" alt="Python">
    <img src="https://img.shields.io/badge/platform-macOS-lightgrey?style=flat-square" alt="Platform">
    <img src="https://img.shields.io/badge/ktools-2.0.0+-brightgreen?style=flat-square" alt="ktools">
</p>

⠀

## What is knotes?
knotes is a `kdash` widget addon that puts a persistent scratchpad directly on your dashboard and exports notes to Apple Notes with one shortcut.

## Screenshots section

<div align="center">
<table>
  <tr>
    <td align="center"><b>Light Mode</b><br><img src="knotes_light.png" alt="Light Mode" width="420"></td>
    <td align="center"><b>Dark Mode</b><br><img src="knotes_dark.png" alt="Dark Mode" width="420"></td>
  </tr>
</table>
</div>

## Features
- **Always-Ready Scratchpad:** Sits directly on your `kdash` widget grid and follows macOS light and dark appearance automatically.
- **Auto-Saved Drafts:** Saves typed text automatically and preserves drafts across restarts and plugin updates.
- **One-Click Apple Notes Export:** Click `+ note` or press `Cmd + Return` / `Cmd + S` to send the note to Apple Notes, formatting the first line as the note heading and `- `, `* `, or `• ` lines as bullet lists.
- **Context Menu Shortcuts:** Right-click the card to save to Apple Notes, open the Apple Notes app, clear the current draft, or remove the widget.

## How to Use (For Users)
1. Install `kshell`, `kshelladdon_kdash`, and `kdashaddon_knotes` in your ktools `plugins` directory and restart ktools.
2. Open `kshell`, switch to the `dashboard` tab, right-click the canvas to open the widget catalog, and add `quick notes`.
3. Click inside the card to type, press `Esc` to exit text focus, and use `+ note`, `Cmd + Return`, or `Cmd + S` to export the note to Apple Notes (macOS prompts for Notes Automation permission on first export).

---

## For Developers

### 1. Architecture & Implementation
`kdashaddon_knotes` registers a `4x4` (`215 x 215` px) `NotesWidget4x4` card into `kshelladdon_kdash` and performs asynchronous Apple Notes export via `osascript`:

- **Delayed Host Registration:** `Plugin.__init__` schedules `QTimer.singleShot(300, self.register)`, retrying every `250 ms` until `ktools.plugins["kshelladdon_kdash"]` exposes `register_widget` and an initialized `.widget`, while also implementing `get_kdash_widgets()` for `kshelladdon_kdash.discover_external_addons()`.
- **Debounced Persistence & Legacy Migration:** `NotesWidget4x4` debounces `QTextEdit.textChanged` via a `500 ms` single-shot `save_timer` (`do_save()`) with `PyQt6.sip.isdeleted` guards. On first `create_widget()`, if `kdashaddon_knotes.json` has an empty `"scratchpad_text"` while `kdash.json` holds `"scratchpad_text"`, it migrates the draft into `kdashaddon_knotes.json` and deletes the key from `kdash_config`.
- **Desktop-Mode Focus Routing:** `NotesTextEdit` calls `win.request_keyboard_focus()` on `mousePressEvent` and `focusInEvent`, calls `win.release_keyboard_focus()` on `focusOutEvent`, and triggers `save_requested` / `clearFocus()` + `win.release_keyboard_focus(force=True)` on `Cmd/Ctrl + Return`, `Cmd/Ctrl + Enter`, `Cmd/Ctrl + S`, or `Esc`.
- **Async AppleScript Export (`CreateNoteThread`):** `text_to_notes_html()` converts line 1 to `<h1>` and remaining lines to `<ul><li>...</li></ul>` (`- `, `* `, `• `), `<div>...</div>`, or `<br>`. `CreateNoteThread(QThread)` runs `subprocess.run(["osascript", "-", body_html], input=script, text=True, capture_output=True)` against `application "Notes"` targeting folder `"Quick Notes"`, `"Быстрые заметки"`, `default folder of default account`, or `default account`. On completion (`on_note_created`), it clears `"scratchpad_text"`, resets status after `2500 ms`, and notifies via `ktools.notify()`.
- **Theme Updates:** `NotesWidget4x4.update_theme()` checks `AppKit.NSUserDefaults.standardUserDefaults().stringForKey_("AppleInterfaceStyle") == "Dark"` (defaulting to `True` on error) and applies `get_notes_theme(is_dark)`. `Plugin.update_theme()` locates `tab.card_map.get("notes")` and calls `card.inner_widget.update_theme()`.

### 2. Configuration, Dependencies & Hooks
- **Manifest (`inf.json`):**
  - `name`: `"kdashaddon knotes"`
  - `ktools_version`: `"2.0.0"`
  - `preserve`: `["kdashaddon_knotes.json"]`
  - `dependencies`: `[]` (requires `kshell` and `kshelladdon_kdash` at runtime; uses macOS `osascript` and `open -a Notes`)
- **Config File (`kdashaddon_knotes.json`):** Stored in the plugin directory with default `{"scratchpad_text": ""}`.
- **Context Menu & Actions:** `get_actions()` returns `[]`. `NotesWidget4x4.get_context_menu_actions(menu)` appends `"save to Apple Notes (⌘↵)"`, `"open Apple Notes"`, and `"clear draft"`.
- **Lifecycle & Cleanup:** `NotesWidget4x4.cleanup()` stops `save_timer`, waits up to `1000 ms` if `CreateNoteThread` is running, and calls `do_save()`. `Plugin.unload()` sets `self._unloaded = True` and calls `kdash_plugin.unregister_widget("notes")`.

### 3. API & Extending (`kdashaddon_*` Pattern)
Other addons targeting `kshelladdon_kdash` follow the same plugin layout and widget contract:

- **Naming:** `plugins/kdashaddon_<name>/kdashaddon_<name>.py` with `inf.json` listing user state in `"preserve"`.
- **Discovery + Late Retry:** Expose `get_kdash_widgets(self)` returning `{widget_id: {"title": str, "size": "2x2"|"2x4"|"4x2"|"4x4", "is_addon": True, "factory": callable}}`, and optionally retry `register_widget` with `QTimer` in case `kdash` initializes after the addon.
- **Interactive Input in Desktop Mode:** Any `QLineEdit` or `QTextEdit` inside a `kdash` card should acquire `win.request_keyboard_focus()` on press/focus-in and call `win.release_keyboard_focus()` on focus-out/`Esc` so `kshell` stays interactive when pinned to the desktop layer.

### 4. Reference Template

```python
import os
import json
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QVBoxLayout, QLabel, QLineEdit, QWidget


class FocusLineEdit(QLineEdit):
    def mousePressEvent(self, event):
        win = self.window()
        if win and hasattr(win, "request_keyboard_focus"):
            win.request_keyboard_focus()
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
        if event.key() == Qt.Key.Key_Escape:
            self.clearFocus()
            win = self.window()
            if win and hasattr(win, "release_keyboard_focus"):
                win.release_keyboard_focus(force=True)
            event.accept()
            return
        super().keyPressEvent(event)


class MemoCard(QWidget):
    def __init__(self, ktools, config, save_cb):
        super().__init__()
        self.ktools = ktools
        self.config = config
        self.save_cb = save_cb
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        self.title = QLabel("quick memo")
        layout.addWidget(self.title)
        self.input = FocusLineEdit(self.config.get("memo", ""))
        self.input.textChanged.connect(lambda: self.save_timer.start(400))
        layout.addWidget(self.input)
        self.save_timer = QTimer(self)
        self.save_timer.setSingleShot(True)
        self.save_timer.timeout.connect(self.persist)
        self.update_theme()

    def persist(self):
        self.config["memo"] = self.input.text()
        self.save_cb()

    def update_theme(self):
        dark = self.ktools.is_dark_mode()
        fg = "#ffffff" if dark else "#000000"
        self.title.setStyleSheet(f"color: {fg}; font-family: 'Menlo'; font-size: 11px;")

    def cleanup(self):
        if self.save_timer.isActive():
            self.save_timer.stop()
        self.persist()


class Plugin:
    WIDGET_ID = "memo"

    def __init__(self, ktools):
        self.ktools = ktools
        self._unloaded = False
        self.config_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kdashaddon_memo.json")
        self.config = {"memo": ""}
        if os.path.exists(self.config_path):
            with open(self.config_path, "r", encoding="utf-8") as f:
                self.config = json.load(f)
        QTimer.singleShot(300, self.register)

    def _save_config(self):
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump(self.config, f, indent=4)

    def get_kdash_widgets(self):
        return {
            self.WIDGET_ID: {
                "title": "quick memo",
                "size": "4x2",
                "is_addon": True,
                "factory": lambda kt, cfg, cb: MemoCard(kt, self.config, self._save_config),
            }
        }

    def register(self):
        if self._unloaded:
            return
        kdash = self.ktools.plugins.get("kshelladdon_kdash")
        if kdash and hasattr(kdash, "register_widget") and getattr(kdash, "widget", None):
            if self.WIDGET_ID not in kdash.widgets_registry:
                kdash.register_widget(self.WIDGET_ID, self.get_kdash_widgets()[self.WIDGET_ID])
        else:
            QTimer.singleShot(250, self.register)

    def unload(self):
        self._unloaded = True
        kdash = self.ktools.plugins.get("kshelladdon_kdash")
        if kdash and hasattr(kdash, "unregister_widget"):
            kdash.unregister_widget(self.WIDGET_ID)
```
