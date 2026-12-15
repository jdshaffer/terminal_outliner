# outliner.py  (A terminal-based outliner)

A lightweight, dependency-free terminal outliner written in standard Python 3. Designed for speed and portability across macOS and Linux, it provides modeless editing, keyboard-driven tree manipulation, branch folding, and seamless conversion between tab-indented plain text (`.txt`) and OPML (`.opml`).

## Features

- **Zero external dependencies:** Uses only Python's built-in standard library (`curses`, `xml.etree.ElementTree`, `os`, `sys`).
- **Modeless editing:** Type directly into any item, split lines with `Enter`, and merge lines with `Backspace`.
- **Keyboard-first tree structure:** Reorder, indent, outdent, and fold entire branches without leaving the home row and arrow keys.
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

### Cursor & Editing
| Key | Action |
| :--- | :--- |
| `↑` / `↓` | Move between visible items |
| `←` / `→` | Move cursor through characters (wraps across lines) |
| `Enter` | Split current line at cursor into a new sibling item below |
| `Backspace` | Delete character; at start of an item, merge into the item above |

### Branch & Tree Structure
| Key | Action |
| :--- | :--- |
| `Shift + ↑` / `Shift + ↓` | Move current branch (item + children) up or down among siblings |
| `Shift + →` or `Tab` | Indent branch under the previous sibling |
| `Shift + ←` or `Shift + Tab` | Un-indent branch one level up |
| `Ctrl + Space` | Collapse or reveal child items under the current branch |

### File & Application Controls
| Key | Action |
| :--- | :--- |
| `Ctrl + O` | Open a `.txt` or `.opml` file |
| `Ctrl + S` | Save to the current file (prompts for filename if untitled) |
| `Ctrl + E` | Export a copy to another filename or format (`.txt` / `.opml`) |
| `Ctrl + Q` | Quit (press twice if there are unsaved changes) |

## File Formats

- **`.txt`:** Hierarchy depth is represented by leading tab characters (`\t`).
- **`.opml`:** Standard OPML 2.0 XML using nested `<outline text="...">` elements.

Format detection is automatic based on the file extension (`.opml` vs. any other extension).

## Terminal Notes

- **Visual Indicators:**
  - `▾` Expanded branch with visible children
  - `▸` Collapsed branch (children hidden)
  - `•` Leaf item (no children)
- **macOS Terminal.app:** By default, Terminal.app intercepts `Shift + ↑` and `Shift + ↓` to scroll the window buffer. To pass them to `outliner.py`, open **Terminal → Settings → Profiles → Keyboard** and map:
  - `Shift + Cursor Up` → `\033[1;2A`
  - `Shift + Cursor Down` → `\033[1;2B`

  *(iTerm2, Ghostty, Kitty, and Alacritty typically pass `Shift + Arrows` automatically.)*

## License

MIT
