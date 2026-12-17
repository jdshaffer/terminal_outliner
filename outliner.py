# ===================================================================================
# outliner.py -— A Portable Terminal Outliner
# Jeffrey D. Shaffer & Gemini
# 2026-12-18
# ===================================================================================
# A lightweight, dependency-free terminal outliner written in standard Python 3.
# Supports modeless editing, branch folding, and seamless conversion between
# tab-indented plain text (.txt) and OPML (.opml) files.
# 
# ===================================================================================
#
# REQUIREMENTS
#    - Python 3.9+ (uses only built-in standard library modules
#    - Linux or MacOS terminal
#
# IN-PROGRAM HELP
#    - Press ctrl-g for onscreen help
# 
# ===================================================================================


# ===================================================================================
# outliner.py -— A Portable Terminal Outliner
# Jeffrey D. Shaffer & Gemini
# 2026-12-18
# ===================================================================================
# A lightweight, dependency-free terminal outliner written in standard Python 3.
# Supports modeless editing, branch folding, word wrapping, and seamless conversion
# between tab-indented plain text (.txt) and OPML (.opml) files.
#
# ===================================================================================
#
# REQUIREMENTS
#    - Python 3.9+ (uses only built-in standard library modules)
#    - Linux or MacOS terminal
#
# IN-PROGRAM HELP
#    - Press ctrl-g for onscreen help
#
# ===================================================================================


#!/usr/bin/env python3
import copy
import curses
import os
import sys
import xml.etree.ElementTree as ET


class Node:

    def __init__(self, text="", children=None, collapsed=False):
        self.text = text
        self.children = children if children is not None else []
        self.collapsed = collapsed


def load_txt(path):
    root = Node("ROOT")
    stack = [(-1, root)]
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\r\n")
            if not line.strip():
                continue
            indent = len(line) - len(line.lstrip("\t"))
            rest = line.lstrip("\t")

            collapsed = False
            if rest.startswith("+ "):
                collapsed = True
                text = rest[2:]
            elif rest == "+":
                collapsed = True
                text = ""
            elif rest.startswith("- "):
                text = rest[2:]
            elif rest == "-":
                text = ""
            else:
                # Fallback for plain tab-indented lines without +/- markers
                text = rest

            node = Node(text, collapsed=collapsed)
            while stack and stack[-1][0] >= indent:
                stack.pop()
            stack[-1][1].children.append(node)
            stack.append((indent, node))

    # Ensure leaf nodes are never stuck in a collapsed state
    def clean_leaves(n):
        if not n.children:
            n.collapsed = False
        for c in n.children:
            clean_leaves(c)

    clean_leaves(root)
    return root


def save_txt(root, path):
    lines = []

    def walk(node, depth):
        for child in node.children:
            marker = "+" if (child.children and child.collapsed) else "-"
            lines.append(("\t" * depth) + f"{marker} {child.text}")
            walk(child, depth + 1)

    walk(root, 0)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + ("\n" if lines else ""))


def load_opml(path):
    tree = ET.parse(path)
    xml_root = tree.getroot()
    head = xml_root.find("head")
    body = xml_root.find("body")

    expanded_lines = None
    if head is not None:
        exp_elem = head.find("expansionState")
        if exp_elem is not None:
            expanded_lines = set()
            if exp_elem.text and exp_elem.text.strip():
                for part in exp_elem.text.split(","):
                    part = part.strip()
                    if part.isdigit():
                        expanded_lines.add(int(part))

    root = Node("ROOT")
    line_counter = [0]
    node_lines = []

    def parse_elem(elem, parent):
        for outline in elem.findall("outline"):
            line_counter[0] += 1
            current_line = line_counter[0]
            text = outline.attrib.get("text", "")
            node = Node(text)
            parent.children.append(node)
            node_lines.append((node, current_line))
            parse_elem(outline, node)

    if body is not None:
        parse_elem(body, root)

    if expanded_lines is not None:
        for node, line_num in node_lines:
            if node.children and line_num not in expanded_lines:
                node.collapsed = True

    return root


def save_opml(root, path):
    opml = ET.Element("opml", version="2.0")
    head = ET.SubElement(opml, "head")
    ET.SubElement(head, "title").text = os.path.basename(path)
    exp_elem = ET.SubElement(head, "expansionState")
    body = ET.SubElement(opml, "body")

    line_counter = [0]
    expanded_lines = []

    def build_elem(node, parent_elem):
        for child in node.children:
            line_counter[0] += 1
            current_line = line_counter[0]
            if child.children and not child.collapsed:
                expanded_lines.append(str(current_line))
            elem = ET.SubElement(parent_elem, "outline", text=child.text)
            build_elem(child, elem)

    build_elem(root, body)
    exp_elem.text = ", ".join(expanded_lines)

    ET.indent(opml, space="  ")
    ET.ElementTree(opml).write(path, encoding="utf-8", xml_declaration=True)


def load_file(path):
    if path.lower().endswith(".opml"):
        return load_opml(path)
    return load_txt(path)


def save_file(root, path):
    if path.lower().endswith(".opml"):
        save_opml(root, path)
    else:
        save_txt(root, path)


def get_mtime(path):
    try:
        return os.path.getmtime(path) if path else None
    except OSError:
        return None


def flatten(root):
    visible = []

    def walk(node, depth):
        for idx, child in enumerate(node.children):
            visible.append((child, depth, node, idx))
            if not child.collapsed:
                walk(child, depth + 1)

    walk(root, 0)
    return visible


def wrap_node_text(text, max_width):
    """Split text into (start_col, end_col, slice_str) chunks wrapped at word boundaries."""
    if max_width <= 0:
        return [(0, len(text), text)]
    if not text:
        return [(0, 0, "")]

    lines = []
    start = 0
    length = len(text)

    while start < length:
        if length - start <= max_width:
            lines.append((start, length, text[start:]))
            break

        # Look backwards from max_width for a space to wrap cleanly
        end = start + max_width
        break_at = text.rfind(" ", start, end + 1)

        if break_at > start:
            lines.append((start, break_at, text[start:break_at]))
            # Skip the single space at the wrap point so the next line doesn't start indented
            start = break_at + 1
        else:
            # No space found (very long word/URL): hard-wrap at max_width
            lines.append((start, end, text[start:end]))
            start = end

    return lines


def find_parent(current, target):
    for child in current.children:
        if child is target:
            return current
        found = find_parent(child, target)
        if found is not None:
            return found
    return None


def indent_node(node, parent, idx):
    if idx > 0:
        prev_sibling = parent.children[idx - 1]
        parent.children.pop(idx)
        prev_sibling.children.append(node)
        prev_sibling.collapsed = False
        return True
    return False


def outdent_node(node, parent, idx, root):
    if parent is not root:
        grandparent = find_parent(root, parent)
        if grandparent is not None:
            p_idx = grandparent.children.index(parent)
            parent.children.pop(idx)
            grandparent.children.insert(p_idx + 1, node)
            return True
    return False


def prompt_input(stdscr, prompt_text, initial=""):
    """Bottom-bar text prompt for Open / Save / Export filenames."""
    stdscr.timeout(-1)  # Blocking input so the prompt doesn't time out mid-typing
    try:
        h, w = stdscr.getmaxyx()
        buf = list(initial)
        pos = len(buf)
        while True:
            stdscr.move(h - 1, 0)
            stdscr.clrtoeol()
            full = f"{prompt_text}{''.join(buf)}"
            stdscr.addstr(h - 1, 0, full[: w - 1], curses.A_BOLD)
            cursor_x = min(w - 1, len(prompt_text) + pos)
            stdscr.move(h - 1, cursor_x)
            stdscr.refresh()

            ch = stdscr.get_wch()
            if ch in ("\n", "\r", curses.KEY_ENTER):
                return "".join(buf).strip()
            elif ch == "\x1b":
                return None
            elif ch in (curses.KEY_BACKSPACE, "\b", "\x7f"):
                if pos > 0:
                    buf.pop(pos - 1)
                    pos -= 1
            elif ch == curses.KEY_LEFT:
                pos = max(0, pos - 1)
            elif ch == curses.KEY_RIGHT:
                pos = min(len(buf), pos + 1)
            elif isinstance(ch, str) and ch.isprintable():
                buf.insert(pos, ch)
                pos += 1
    finally:
        stdscr.timeout(2000)


def show_help_overlay(stdscr):
    """Display a full-screen keyboard shortcut cheat sheet until any key is pressed."""
    stdscr.timeout(-1)
    try:
        curses.curs_set(0)
        stdscr.erase()
        h, w = stdscr.getmaxyx()

        lines = [
            ("OUTLINER.PY — KEYBOARD SHORTCUTS", curses.A_BOLD),
            ("", curses.A_NORMAL),
            ("CURSOR & EDITING", curses.A_BOLD),
            ("  Up / Down Arrows          Move between visible / wrapped lines", curses.A_NORMAL),
            (
                "  Left / Right Arrows       Move cursor through characters (wraps across lines)",
                curses.A_NORMAL,
            ),
            (
                "  Enter                     Split current line at cursor into a new item below",
                curses.A_NORMAL,
            ),
            (
                "  Backspace                 Delete character; at start of item, merge into item above",
                curses.A_NORMAL,
            ),
            (
                "  Ctrl + R                  Remove current branch (item + all children under it)",
                curses.A_NORMAL,
            ),
            (
                "  Ctrl + Z                  Undo last edit or structural change (up to 100 steps)",
                curses.A_NORMAL,
            ),
            ("  Ctrl + Y                  Redo", curses.A_NORMAL),
            ("", curses.A_NORMAL),
            ("BRANCH & TREE STRUCTURE", curses.A_BOLD),
            (
                "  Ctrl + P  (or Ctrl+Up)    Move current branch (item + children) up among siblings",
                curses.A_NORMAL,
            ),
            (
                "  Ctrl + N  (or Ctrl+Dn)    Move current branch (item + children) down among siblings",
                curses.A_NORMAL,
            ),
            (
                "  Ctrl + ]  (or Tab)        Indent current branch under previous sibling",
                curses.A_NORMAL,
            ),
            (
                "  Ctrl + [  (or Shift+Tab)  Un-indent current branch one level up",
                curses.A_NORMAL,
            ),
            (
                "  Ctrl + F                  Toggle fold (collapse or reveal) on current branch",
                curses.A_NORMAL,
            ),
            ("", curses.A_NORMAL),
            ("FILE & PROGRAM CONTROLS", curses.A_BOLD),
            ("  Ctrl + O                  Open a .txt or .opml file", curses.A_NORMAL),
            (
                "  Ctrl + L                  Reload current file from disk",
                curses.A_NORMAL,
            ),
            (
                "  Ctrl + S                  Save to current file (auto-saves on idle / focus loss)",
                curses.A_NORMAL,
            ),
            (
                "  Ctrl + E                  Export a copy to another filename or format (.txt / .opml)",
                curses.A_NORMAL,
            ),
            (
                "  Ctrl + G  (or F1)         Show this keyboard shortcut list",
                curses.A_NORMAL,
            ),
            (
                "  Ctrl + Q                  Quit (press twice if there are unsaved changes)",
                curses.A_NORMAL,
            ),
        ]

        for row, (text, attr) in enumerate(lines[: max(1, h - 2)]):
            stdscr.addstr(row, 0, text[: w - 1], attr)

        stdscr.addstr(
            h - 1,
            0,
            "Press any key to return to your outline..."[: w - 1],
            curses.A_REVERSE,
        )
        stdscr.refresh()
        stdscr.get_wch()
        curses.curs_set(1)
    finally:
        stdscr.timeout(2000)


def parse_escape_sequence(stdscr):
    """Handle Ctrl+Arrow, Shift+Tab, F1, and focus-reporting escape sequences."""
    stdscr.timeout(25)  # Give the terminal up to 25ms to deliver the rest of the sequence
    seq = []
    try:
        while True:
            c = stdscr.getch()
            if c == -1:
                break
            seq.append(chr(c))
            # Stop early if we hit a common terminator character
            if seq and (seq[-1].isalpha() or seq[-1] == "~"):
                if "".join(seq) not in ("[", "O"):
                    break
    finally:
        stdscr.timeout(2000)

    joined = "".join(seq)
    mapping = {
        "[1;5A": "MOVE_UP",
        "[5A": "MOVE_UP",
        "[1;5B": "MOVE_DOWN",
        "[5B": "MOVE_DOWN",
        "[Z": "OUTDENT",
        "OP": "HELP",
        "[11~": "HELP",
        "[A": "UP",
        "OA": "UP",
        "[B": "DOWN",
        "OB": "DOWN",
        "[C": "RIGHT",
        "OC": "RIGHT",
        "[D": "LEFT",
        "OD": "LEFT",
        "[I": "FOCUS_IN",
        "[O": "FOCUS_OUT",
    }
    return mapping.get(joined)


def get_terminfo_keycode(cap_name):
    """Look up dynamic ncurses keycodes (such as kUP5 / kDN5 for Ctrl+Arrows) if defined."""
    if curses.tigetstr(cap_name):
        for k in range(curses.KEY_MIN, 1024):
            try:
                if curses.keyname(k).decode("utf-8", errors="ignore") == cap_name:
                    return k
            except Exception:
                pass
    return None


def main(stdscr, initial_path=None):
    curses.raw()
    curses.curs_set(1)
    stdscr.keypad(True)
    stdscr.timeout(2000)  # Wake up after 2s of inactivity for autosave
    if curses.has_colors():
        curses.start_color()
        curses.use_default_colors()

    KEY_CTRL_UP = get_terminfo_keycode("kUP5")
    KEY_CTRL_DOWN = get_terminfo_keycode("kDN5")

    filepath = initial_path
    if filepath and os.path.exists(filepath):
        root = load_file(filepath)
        last_mtime = get_mtime(filepath)
    else:
        root = Node("ROOT", [Node("")])
        last_mtime = None

    row_idx = 0
    col_idx = 0
    scroll_offset = 0
    dirty = False
    quit_warned = False
    overwrite_warned = False
    reload_warned = False

    undo_stack = []
    redo_stack = []
    typing_in_progress = False

    def push_undo():
        undo_stack.append((copy.deepcopy(root), row_idx, col_idx))
        if len(undo_stack) > 100:
            undo_stack.pop(0)
        redo_stack.clear()

    def try_autosave():
        nonlocal dirty, last_mtime, status
        if not dirty or not filepath:
            return
        disk_mtime = get_mtime(filepath)
        if disk_mtime is not None and (
            last_mtime is None or disk_mtime - last_mtime > 1e-6
        ):
            status = "File changed on disk! Auto-save paused (Ctrl+L reload / Ctrl+S overwrite)."
            return
        save_file(root, filepath)
        last_mtime = get_mtime(filepath)
        dirty = False
        status = f"Auto-saved {filepath}"

    help_bar = "tab/s-tab indent | ctrl-f fold | ctrl-r remove | ctrl-l reload | ctrl-g guide"
    status = help_bar

    # Enable terminal window focus reporting (\033[I on focus in, \033[O on focus out)
    sys.stdout.write("\033[?1004h")
    sys.stdout.flush()

    try:
        while True:
            visible = flatten(root)
            if not visible:
                root.children.append(Node(""))
                visible = flatten(root)

            row_idx = max(0, min(row_idx, len(visible) - 1))
            node, depth, parent, idx = visible[row_idx]
            col_idx = max(0, min(col_idx, len(node.text)))

            stdscr.erase()
            h, w = stdscr.getmaxyx()

            title = filepath if filepath else "[Untitled]"
            if dirty:
                title += " *"
            stdscr.addstr(0, 0, title[: w - 1], curses.A_BOLD)

            max_rows = max(1, h - 3)

            # Build visual lines across all visible nodes
            visual_lines = []
            cursor_visual_row = 0
            cursor_x = 0
            cursor_found = False

            for v_idx, (n, d, _, _) in enumerate(visible):
                indent_px = d * 2
                prefix = "  " * d
                bullet = ("▸ " if n.collapsed else "▾ ") if n.children else "• "
                cont_prefix = prefix + "  "  # Align wrapped lines with the text, not the bullet
                avail_w = max(1, (w - 1) - (indent_px + 2))

                chunks = wrap_node_text(n.text, avail_w)
                for c_idx, (start_c, end_c, chunk_str) in enumerate(chunks):
                    full_line = (prefix + bullet if c_idx == 0 else cont_prefix) + chunk_str
                    v_row_idx = len(visual_lines)
                    visual_lines.append((v_idx, start_c, end_c, chunk_str, full_line))

                    # Track where the cursor falls on the wrapped lines
                    if v_idx == row_idx and not cursor_found:
                        if start_c <= col_idx <= end_c:
                            cursor_visual_row = v_row_idx
                            cursor_x = min(w - 1, indent_px + 2 + (col_idx - start_c))
                            cursor_found = True
                        elif c_idx == len(chunks) - 1:
                            # Fallback if col_idx landed on a skipped wrap space
                            cursor_visual_row = v_row_idx
                            cursor_x = min(w - 1, indent_px + 2 + len(chunk_str))
                            cursor_found = True

            # Scroll based on visual rows rather than node count
            if cursor_visual_row < scroll_offset:
                scroll_offset = cursor_visual_row
            elif cursor_visual_row >= scroll_offset + max_rows:
                scroll_offset = cursor_visual_row - max_rows + 1

            for screen_r in range(max_rows):
                vl_idx = scroll_offset + screen_r
                if vl_idx >= len(visual_lines):
                    break
                v_idx, _, _, _, line_str = visual_lines[vl_idx]
                attr = curses.A_BOLD if v_idx == row_idx else curses.A_NORMAL
                stdscr.addstr(screen_r + 1, 0, line_str[: w - 1], attr)

            stdscr.addstr(h - 1, 0, status[: w - 1], curses.A_DIM)

            cursor_y = (cursor_visual_row - scroll_offset) + 1
            stdscr.move(cursor_y, cursor_x)
            stdscr.refresh()

            try:
                ch = stdscr.get_wch()
            except curses.error:
                # Timeout reached (2s inactivity) -> attempt conflict-gated autosave
                typing_in_progress = False
                try_autosave()
                continue

            if ch != "\x11":
                quit_warned = False
            if ch != "\x13":
                overwrite_warned = False
            if ch != "\x0c":
                reload_warned = False

            action = None
            if ch == "\x1b":
                action = parse_escape_sequence(stdscr)
            elif (
                ch in ("\x10", KEY_CTRL_UP)
                and KEY_CTRL_UP is not None
                or ch == "\x10"
            ):
                action = "MOVE_UP"
            elif (
                ch in ("\x0e", KEY_CTRL_DOWN)
                and KEY_CTRL_DOWN is not None
                or ch == "\x0e"
            ):
                action = "MOVE_DOWN"
            elif ch in ("\t", 9, "\x1d"):  # Tab or Ctrl + ]
                action = "INDENT"
            elif ch == curses.KEY_BTAB:
                action = "OUTDENT"
            elif ch == curses.KEY_F1:
                action = "HELP"

            # --- Window Focus Events ---
            if action == "FOCUS_OUT":
                typing_in_progress = False
                try_autosave()
                continue
            elif action == "FOCUS_IN":
                disk_mtime = get_mtime(filepath)
                if disk_mtime is not None and (
                    last_mtime is None or disk_mtime - last_mtime > 1e-6
                ):
                    if not dirty:
                        typing_in_progress = False
                        push_undo()
                        root = load_file(filepath)
                        last_mtime = disk_mtime
                        row_idx = min(row_idx, max(0, len(flatten(root)) - 1))
                        col_idx = 0
                        status = "Synced external changes from disk (Ctrl+Z to undo)."
                    else:
                        status = "File changed on disk! Press Ctrl+L to reload or Ctrl+S to overwrite."
                continue

            # --- Help Overlay ---
            if ch == "\x07" or action == "HELP":  # Ctrl + G or F1
                show_help_overlay(stdscr)
                status = help_bar

            # --- Quit ---
            elif ch == "\x11":  # Ctrl + Q
                if dirty and not quit_warned:
                    status = "Unsaved changes! Press Ctrl+Q again to quit without saving, or Ctrl+S to save."
                    quit_warned = True
                    continue
                break

            # --- Undo ---
            elif ch == "\x1a":  # Ctrl + Z
                if undo_stack:
                    redo_stack.append((copy.deepcopy(root), row_idx, col_idx))
                    root, row_idx, col_idx = undo_stack.pop()
                    typing_in_progress = False
                    dirty = True
                    status = "Undone."
                else:
                    status = "Nothing to undo."

            # --- Redo ---
            elif ch == "\x19":  # Ctrl + Y
                if redo_stack:
                    undo_stack.append((copy.deepcopy(root), row_idx, col_idx))
                    root, row_idx, col_idx = redo_stack.pop()
                    typing_in_progress = False
                    dirty = True
                    status = "Redone."
                else:
                    status = "Nothing to redo."

            # --- Save ---
            elif ch == "\x13":  # Ctrl + S
                typing_in_progress = False
                if not filepath:
                    entered = prompt_input(
                        stdscr, "Save as (.txt or .opml): ", "outline.txt"
                    )
                    if not entered:
                        status = "Save cancelled."
                        continue
                    filepath = entered
                    last_mtime = get_mtime(filepath)

                disk_mtime = get_mtime(filepath)
                if (
                    disk_mtime is not None
                    and (last_mtime is None or disk_mtime - last_mtime > 1e-6)
                    and not overwrite_warned
                ):
                    status = "File changed on disk! Press Ctrl+S again to overwrite, or Ctrl+L to reload."
                    overwrite_warned = True
                    continue

                save_file(root, filepath)
                last_mtime = get_mtime(filepath)
                dirty = False
                overwrite_warned = False
                status = f"Saved to {filepath}"

            # --- Reload from Disk ---
            elif ch == "\x0c":  # Ctrl + L
                typing_in_progress = False
                if not filepath or not os.path.exists(filepath):
                    status = "No saved file on disk to reload."
                    continue
                if dirty and not reload_warned:
                    status = "Discard unsaved changes and reload? Press Ctrl+L again to confirm."
                    reload_warned = True
                    continue
                push_undo()
                root = load_file(filepath)
                last_mtime = get_mtime(filepath)
                row_idx = min(row_idx, max(0, len(flatten(root)) - 1))
                col_idx = 0
                dirty = False
                reload_warned = False
                status = f"Reloaded {filepath} from disk (Ctrl+Z to undo)."

            # --- Export ---
            elif ch == "\x05":  # Ctrl + E
                typing_in_progress = False
                default_export = ""
                if filepath:
                    base, ext = os.path.splitext(filepath)
                    default_export = base + (
                        ".opml" if ext.lower() != ".opml" else ".txt"
                    )
                target = prompt_input(
                    stdscr, "Export to (.txt or .opml): ", default_export
                )
                if target:
                    save_file(root, target)
                    status = f"Exported to {target}"
                else:
                    status = "Export cancelled."

            # --- Open ---
            elif ch == "\x0f":  # Ctrl + O
                typing_in_progress = False
                target = prompt_input(stdscr, "Open file (.txt or .opml): ")
                if target:
                    if os.path.exists(target):
                        root = load_file(target)
                        filepath = target
                        last_mtime = get_mtime(filepath)
                        row_idx, col_idx, scroll_offset = 0, 0, 0
                        dirty = False
                        undo_stack.clear()
                        redo_stack.clear()
                        status = f"Opened {filepath}"
                    else:
                        status = f"File not found: {target}"
                else:
                    status = "Open cancelled."

            # --- Cursor Navigation ---
            elif ch == curses.KEY_UP or action == "UP":
                typing_in_progress = False
                if cursor_visual_row > 0:
                    _, cur_start, _, _, _ = visual_lines[cursor_visual_row]
                    col_offset = max(0, col_idx - cur_start)
                    target_v_idx, t_start, t_end, _, _ = visual_lines[cursor_visual_row - 1]
                    row_idx = target_v_idx
                    col_idx = min(t_end, t_start + col_offset)
                status = help_bar
            elif ch == curses.KEY_DOWN or action == "DOWN":
                typing_in_progress = False
                if cursor_visual_row < len(visual_lines) - 1:
                    _, cur_start, _, _, _ = visual_lines[cursor_visual_row]
                    col_offset = max(0, col_idx - cur_start)
                    target_v_idx, t_start, t_end, _, _ = visual_lines[cursor_visual_row + 1]
                    row_idx = target_v_idx
                    col_idx = min(t_end, t_start + col_offset)
                status = help_bar
            elif ch == curses.KEY_LEFT or action == "LEFT":
                typing_in_progress = False
                if col_idx > 0:
                    col_idx -= 1
                elif row_idx > 0:
                    row_idx -= 1
                    col_idx = len(visible[row_idx][0].text)
                status = help_bar
            elif ch == curses.KEY_RIGHT or action == "RIGHT":
                typing_in_progress = False
                if col_idx < len(node.text):
                    col_idx += 1
                elif row_idx < len(visible) - 1:
                    row_idx += 1
                    col_idx = 0
                status = help_bar

            # --- Move Branch Up / Down ---
            elif action == "MOVE_UP":
                typing_in_progress = False
                if idx > 0:
                    push_undo()
                    parent.children[idx - 1], parent.children[idx] = (
                        parent.children[idx],
                        parent.children[idx - 1],
                    )
                    dirty = True
                    for i, (n, _, _, _) in enumerate(flatten(root)):
                        if n is node:
                            row_idx = i
                            break
            elif action == "MOVE_DOWN":
                typing_in_progress = False
                if idx < len(parent.children) - 1:
                    push_undo()
                    parent.children[idx + 1], parent.children[idx] = (
                        parent.children[idx],
                        parent.children[idx + 1],
                    )
                    dirty = True
                    for i, (n, _, _, _) in enumerate(flatten(root)):
                        if n is node:
                            row_idx = i
                            break

            # --- Indent / Un-indent ---
            elif action == "INDENT":
                typing_in_progress = False
                if idx > 0:
                    push_undo()
                    indent_node(node, parent, idx)
                    dirty = True
                else:
                    status = (
                        "Cannot indent: item is already the first in its group."
                    )
            elif action == "OUTDENT":
                typing_in_progress = False
                if parent is not root:
                    push_undo()
                    outdent_node(node, parent, idx, root)
                    dirty = True
                else:
                    status = "Cannot un-indent: item is already at the top level."

            # --- Direct Toggle Fold ---
            elif ch == "\x06":  # Ctrl + F
                typing_in_progress = False
                if node.children:
                    node.collapsed = not node.collapsed
                    dirty = True

            # --- Remove Current Branch (Item + Children) ---
            elif ch == "\x12":  # Ctrl + R
                typing_in_progress = False
                push_undo()
                parent.children.pop(idx)
                if not root.children:
                    root.children.append(Node(""))
                new_visible = flatten(root)
                row_idx = min(row_idx, len(new_visible) - 1)
                col_idx = 0
                dirty = True
                status = "Removed branch (Ctrl+Z to undo)."

            # --- Split / New Sibling ---
            elif ch in ("\n", "\r", curses.KEY_ENTER):
                typing_in_progress = False
                push_undo()
                left_text = node.text[:col_idx]
                right_text = node.text[col_idx:]
                node.text = left_text
                new_node = Node(right_text)
                parent.children.insert(idx + 1, new_node)
                row_idx += 1
                col_idx = 0
                dirty = True

            # --- Delete / Merge ---
            elif ch in (curses.KEY_BACKSPACE, "\b", "\x7f"):
                if col_idx > 0:
                    if not typing_in_progress:
                        push_undo()
                        typing_in_progress = True
                    node.text = node.text[: col_idx - 1] + node.text[col_idx:]
                    col_idx -= 1
                    dirty = True
                elif row_idx > 0 and not node.children:
                    typing_in_progress = False
                    push_undo()
                    prev_node = visible[row_idx - 1][0]
                    col_idx = len(prev_node.text)
                    prev_node.text += node.text
                    parent.children.pop(idx)
                    row_idx -= 1
                    dirty = True

            # --- Regular Text Entry ---
            elif isinstance(ch, str) and ch.isprintable():
                if not typing_in_progress:
                    push_undo()
                    typing_in_progress = True
                node.text = node.text[:col_idx] + ch + node.text[col_idx:]
                col_idx += 1
                dirty = True
    finally:
        # Always disable focus reporting when exiting so the shell doesn't receive \033[I/\033[O
        sys.stdout.write("\033[?1004l")
        sys.stdout.flush()


def print_help():
    print(
        "Usage:\n"
        "  python3 outliner.py                         Start a new blank outline\n"
        "  python3 outliner.py <file.txt|file.opml>    Open or create an outline file\n"
        "  python3 outliner.py <in> --export <out>     Convert between .txt and .opml\n"
        "  python3 outliner.py -h | --help             Show this help message"
    )


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] in ("-h", "--help"):
        print_help()
        sys.exit(0)

    if len(sys.argv) == 4 and sys.argv[2] == "--export":
        in_path, out_path = sys.argv[1], sys.argv[3]
        tree_root = load_file(in_path)
        save_file(tree_root, out_path)
        sys.exit(0)

    start_file = sys.argv[1] if len(sys.argv) >= 2 else None
    curses.wrapper(main, start_file)
