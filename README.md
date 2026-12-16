# outliner.py  (A terminal-based outliner)

A lightweight, dependency-free terminal outliner written in standard Python 3. Designed for speed and portability across macOS and Linux, it provides modeless editing, multi-step undo/redo, persistent branch folding, conflict-gated autosave, automatic external-change syncing on window focus, and seamless conversion between tab-indented plain text (`.txt`) and OPML (`.opml`).

## Features

- **Zero external dependencies:** Uses only Python's built-in standard library (`curses`, `xml.etree.ElementTree`, `copy`, `os`, `sys`).
- **Modeless editing with Undo/Redo:** Type directly into any item, split lines with `Enter`, merge lines with `Backspace`, remove entire branches with `Ctrl+R`, and undo/redo changes with `Ctrl+Z` / `Ctrl+Y`.
- **Unified `Ctrl` + `Tab` tree controls:** Move, indent, outdent, and fold branches consistently without shifting between modifier keys.
- **Persistent fold state:** Collapsed and expanded branches are preserved in both `.txt` (`+ ` / `- ` markers) and `.opml` (OPML 2.0 `<expansionState>`).
- **Conflict-gated autosave:** Named files automatically save after 2 seconds of typing inactivity and when the terminal window loses focus—pausing automatically if the file changed externally on disk.
- **Safe multi-machine syncing:** Uses terminal focus reporting and `mtime` tracking to automatically reload external updates when your buffer is clean, or warn before overwriting if you have unsaved local edits (`Ctrl+L` to reload, `Ctrl+S` to force-save).
- **Built-in shortcut reference:** Press `Ctrl+G` (or `F1`) at any time to view all keyboard shortcuts inside the terminal.
- **OPML & tab-indented TXT support:** Open, save, and export between `.opml` (2.0) and tab-indented `.txt` files—both interactively and via CLI flags for Bash scripts.

## Requirements

- Python 3.9+
- macOS or Linux terminal

## Installation

Clone the repository or download `outliner.py` directly:

```bash
git clone [https://github.com/](https://github.com/)<your-username>/<your-repo-name>.git
cd <your-repo-name>
```

## Usage

### Interactive Mode

Start a new blank outline:
```bash
python3 outliner.py
```

Open an existing file (or create a new file with that name on save):
```bash
python3 outliner.py notes.txt
python3 outliner.py project.opml
```

### Headless CLI Conversion (for Bash scripts)

Convert between `.txt` and `.opml` without launching the terminal UI:
```bash
python3 outliner.py notes.txt --export project.opml
python3 outliner.py project.opml --export notes.txt
```

Display command-line options:
```bash
python3 outliner.py --help
```

*(Optional: run `chmod +x outliner.py` once if you prefer executing `./outliner.py` directly.)*

## Keyboard Shortcuts

Press **`Ctrl + G`** (or **`F1`**) at any time while running `outliner.py` to view this reference inside the terminal.

### Cursor & Editing
| Key | Action |
| :--- | :--- |
| `↑` / `↓` | Move between visible items |
| `←` / `→` | Move cursor through characters (wraps across lines) |
| `Enter` | Split current line at cursor into a new sibling item below |
| `Backspace` | Delete character; at start of an item, merge into the item above |
| `Ctrl + R` | Remove current branch (item + all children under it) |
| `Ctrl + Z` | Undo last edit or structural change (up to 100 steps) |
| `Ctrl + Y` | Redo |

### Branch & Tree Structure
| Key | Action |
| :--- | :--- |
| `Ctrl + P` or `Ctrl + ↑` | Move current branch (item + children) up among siblings |
| `Ctrl + N` or `Ctrl + ↓` | Move current branch (item + children) down among siblings |
| `Ctrl + ]` or `Tab` | Indent current branch under previous sibling |
| `Ctrl + [` or `Shift + Tab` | Un-indent current branch one level up |
| `Ctrl + F` | Toggle fold (collapse or reveal) on the current branch |

### File & Application Controls
| Key | Action |
| :--- | :--- |
| `Ctrl + O` | Open a `.txt` or `.opml` file |
| `Ctrl + L` | Reload current file from disk (undoable with `Ctrl + Z`) |
| `Ctrl + S` | Save to the current file (also auto-saves on idle / focus loss) |
| `Ctrl + E` | Export a copy to another filename or format (`.txt` / `.opml`) |
| `Ctrl + G` or `F1` | Show built-in keyboard shortcut list |
| `Ctrl + Q` | Quit (press twice if there are unsaved changes) |

## File Formats

- **`.txt`:** Hierarchy depth is represented by leading tab characters (`\t`), followed by `- ` for expanded branches/leaves or `+ ` for collapsed branches:
  ```text
  - Expanded parent branch
  	- Child item
  + Collapsed parent branch
  	- Hidden child item
  ```
  *(Plain tab-indented `.txt` files without `+ ` / `- ` prefixes are also accepted when opening.)*

- **`.opml`:** Standard OPML 2.0 XML using nested `<outline text="...">` elements, storing collapsed/expanded branch states via `<expansionState>` in `<head>`.

Format detection is automatic based on the file extension (`.opml` vs. any other extension).

## Terminal Notes

- **Visual Indicators:**
  - `▾` Expanded branch with visible children
  - `▸` Collapsed branch (children hidden)
  - `•` Leaf item (no children)
- **Autosave, Sync & External Edits:** `outliner.py` tracks the file's modification timestamp (`mtime`) on load and save and enables xterm focus reporting (`\033[?1004h`).
  - **Conflict-gated autosave:** Once a file has a filename (opened or saved with `Ctrl + S`), changes automatically save after 2 seconds of typing inactivity and immediately when the terminal window loses focus—provided the file on disk matches the last known `mtime`. If an external modification is detected, autosave pauses and shows a status-bar warning instead of overwriting the remote changes.
  - **Auto-reload on focus gain:** When you switch back to the terminal window after another process modifies the file on disk:
    - **No unsaved local edits:** `outliner.py` automatically reloads the updated file and saves your previous state to the undo stack (`Ctrl + Z` reverts it).
    - **Unsaved local edits present:** `outliner.py` preserves your edits and displays a status-bar warning so you can press `Ctrl + L` to reload or `Ctrl + S` to overwrite.
  - In terminals that do not emit focus events, idle autosave and `Ctrl + S` timestamp checks still protect against overwriting external changes.
- **macOS Mission Control:** `outliner.py` detects `terminfo` keycodes (`kUP5` / `kDN5`) automatically so `Ctrl + ↑` and `Ctrl + ↓` work in Terminal.app as well as iTerm2, Ghostty, Kitty, and Alacritty. On macOS, disable the system `Ctrl + ↑` / `Ctrl + ↓` bindings under **System Settings → Keyboard → Keyboard Shortcuts → Mission Control**, or use `Ctrl + P` and `Ctrl + N`.

## License

MIT
