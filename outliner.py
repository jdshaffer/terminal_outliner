# ==============================================
# outliner.py -— A Portable Terminal Outliner
# by Jeffrey D. Shaffer & Gemini
# 2026-12-16
# ==============================================
# 
# A lightweight, dependency-free terminal outliner written in standard Python 3.
# Supports modeless editing, branch folding, and seamless conversion between
# tab-indented plain text (.txt) and OPML (.opml) files.
# 
# =============
# REQUIREMENTS
# =============
#    - Python 3.9+ (uses only built-in standard library modules: curses, xml, os, sys)
#    - macOS or Linux terminal
# 
# ==============================================


#!/usr/bin/env python3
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
            text = line.lstrip("\t")
            node = Node(text)
            while stack and stack[-1][0] >= indent:
                stack.pop()
            stack[-1][1].children.append(node)
            stack.append((indent, node))
    return root


def save_txt(root, path):
    lines = []

    def walk(node, depth):
        for child in node.children:
            lines.append("\t" * depth + child.text)
            walk(child, depth + 1)

    walk(root, 0)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + ("\n" if lines else ""))


def load_opml(path):
    tree = ET.parse(path)
    body = tree.getroot().find("body")
    root = Node("ROOT")

    def parse_elem(elem, parent):
        for outline in elem.findall("outline"):
            text = outline.attrib.get("text", "")
            node = Node(text)
            parent.children.append(node)
            parse_elem(outline, node)

    if body is not None:
        parse_elem(body, root)
    return root


def save_opml(root, path):
    opml = ET.Element("opml", version="2.0")
    head = ET.SubElement(opml, "head")
    ET.SubElement(head, "title").text = os.path.basename(path)
    body = ET.SubElement(opml, "body")

    def build_elem(node, parent_elem):
        for child in node.children:
            elem = ET.SubElement(parent_elem, "outline", text=child.text)
            build_elem(child, elem)

    build_elem(root, body)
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


def flatten(root):
    visible = []

    def walk(node, depth):
        for idx, child in enumerate(node.children):
            visible.append((child, depth, node, idx))
            if not child.collapsed:
                walk(child, depth + 1)

    walk(root, 0)
    return visible


def find_parent(current, target):
    for child in current.children:
        if child is target:
            return current
        found = find_parent(child, target)
        if found is not None:
            return found
    return None


def prompt_input(stdscr, prompt_text, initial=""):
    """Bottom-bar text prompt for Open / Save / Export filenames."""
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


def parse_escape_sequence(stdscr):
    """Handle Shift+Arrow escape sequences across xterm/macOS/Linux terminals."""
    stdscr.nodelay(True)
    seq = []
    while True:
        c = stdscr.getch()
        if c == -1:
            break
        seq.append(chr(c))
    stdscr.nodelay(False)

    joined = "".join(seq)
    mapping = {
        "[1;2A": "SHIFT_UP",
        "[1;2B": "SHIFT_DOWN",
        "[1;2C": "SHIFT_RIGHT",
        "[1;2D": "SHIFT_LEFT",
        "[A": "UP",
        "[B": "DOWN",
        "[C": "RIGHT",
        "[D": "LEFT",
    }
    return mapping.get(joined)


def main(stdscr, initial_path=None):
    curses.raw()
    curses.curs_set(1)
    stdscr.keypad(True)

    filepath = initial_path
    if filepath and os.path.exists(filepath):
        root = load_file(filepath)
    else:
        root = Node("ROOT", [Node("")])

    row_idx = 0
    col_idx = 0
    scroll_offset = 0
    dirty = False
    quit_warned = False
    help_bar = "←/→/↑/↓ move | Shift+Arrows arrange | Ctrl+Space fold | Ctrl+O open | Ctrl+S save | Ctrl+E export | Ctrl+Q quit"
    status = help_bar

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
        if row_idx < scroll_offset:
            scroll_offset = row_idx
        elif row_idx >= scroll_offset + max_rows:
            scroll_offset = row_idx - max_rows + 1

        for screen_r in range(max_rows):
            v_idx = scroll_offset + screen_r
            if v_idx >= len(visible):
                break
            n, d, _, _ = visible[v_idx]
            prefix = "  " * d
            bullet = ("▸ " if n.collapsed else "▾ ") if n.children else "• "
            line = f"{prefix}{bullet}{n.text}"[: w - 1]
            stdscr.addstr(screen_r + 1, 0, line)

        stdscr.addstr(h - 1, 0, status[: w - 1], curses.A_DIM)

        cursor_y = (row_idx - scroll_offset) + 1
        cursor_x = min(w - 1, (depth * 2) + 2 + col_idx)
        stdscr.move(cursor_y, cursor_x)
        stdscr.refresh()

        ch = stdscr.get_wch()

        if ch != "\x11":
            quit_warned = False

        action = None
        if ch == "\x1b":
            action = parse_escape_sequence(stdscr)
        elif ch == curses.KEY_SR:
            action = "SHIFT_UP"
        elif ch == curses.KEY_SF:
            action = "SHIFT_DOWN"
        elif ch == curses.KEY_SRIGHT:
            action = "SHIFT_RIGHT"
        elif ch == curses.KEY_SLEFT:
            action = "SHIFT_LEFT"

        # --- Quit ---
        if ch == "\x11":  # Ctrl + Q
            if dirty and not quit_warned:
                status = "Unsaved changes! Press Ctrl+Q again to quit without saving, or Ctrl+S to save."
                quit_warned = True
                continue
            break

        # --- Save ---
        elif ch == "\x13":  # Ctrl + S
            if not filepath:
                entered = prompt_input(
                    stdscr, "Save as (.txt or .opml): ", "outline.txt"
                )
                if not entered:
                    status = "Save cancelled."
                    continue
                filepath = entered
            save_file(root, filepath)
            dirty = False
            status = f"Saved to {filepath}"

        # --- Export ---
        elif ch == "\x05":  # Ctrl + E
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
            target = prompt_input(stdscr, "Open file (.txt or .opml): ")
            if target:
                if os.path.exists(target):
                    root = load_file(target)
                    filepath = target
                    row_idx, col_idx, scroll_offset = 0, 0, 0
                    dirty = False
                    status = f"Opened {filepath}"
                else:
                    status = f"File not found: {target}"
            else:
                status = "Open cancelled."

        # --- Cursor Navigation ---
        elif ch == curses.KEY_UP or action == "UP":
            row_idx = max(0, row_idx - 1)
            status = help_bar
        elif ch == curses.KEY_DOWN or action == "DOWN":
            row_idx = min(len(visible) - 1, row_idx + 1)
            status = help_bar
        elif ch == curses.KEY_LEFT or action == "LEFT":
            if col_idx > 0:
                col_idx -= 1
            elif row_idx > 0:
                row_idx -= 1
                col_idx = len(visible[row_idx][0].text)
            status = help_bar
        elif ch == curses.KEY_RIGHT or action == "RIGHT":
            if col_idx < len(node.text):
                col_idx += 1
            elif row_idx < len(visible) - 1:
                row_idx += 1
                col_idx = 0
            status = help_bar

        # --- Move Branch Up / Down ---
        elif action == "SHIFT_UP":
            if idx > 0:
                parent.children[idx - 1], parent.children[idx] = (
                    parent.children[idx],
                    parent.children[idx - 1],
                )
                dirty = True
                for i, (n, _, _, _) in enumerate(flatten(root)):
                    if n is node:
                        row_idx = i
                        break
        elif action == "SHIFT_DOWN":
            if idx < len(parent.children) - 1:
                parent.children[idx + 1], parent.children[idx] = (
                    parent.children[idx],
                    parent.children[idx + 1],
                )
                dirty = True
                for i, (n, _, _, _) in enumerate(flatten(root)):
                    if n is node:
                        row_idx = i
                        break

        # --- Indent / Un-indent Branch ---
        elif ch == "\t" or action == "SHIFT_RIGHT":
            if idx > 0:
                prev_sibling = parent.children[idx - 1]
                parent.children.pop(idx)
                prev_sibling.children.append(node)
                prev_sibling.collapsed = False
                dirty = True
        elif ch == curses.KEY_BTAB or action == "SHIFT_LEFT":
            if parent is not root:
                grandparent = find_parent(root, parent)
                if grandparent is not None:
                    p_idx = grandparent.children.index(parent)
                    parent.children.pop(idx)
                    grandparent.children.insert(p_idx + 1, node)
                    dirty = True

        # --- Collapse / Reveal Branch ---
        elif ch == "\x00":  # Ctrl + Space
            if node.children:
                node.collapsed = not node.collapsed

        # --- Split / New Sibling ---
        elif ch in ("\n", "\r", curses.KEY_ENTER):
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
                node.text = node.text[: col_idx - 1] + node.text[col_idx:]
                col_idx -= 1
                dirty = True
            elif row_idx > 0 and not node.children:
                prev_node = visible[row_idx - 1][0]
                col_idx = len(prev_node.text)
                prev_node.text += node.text
                parent.children.pop(idx)
                row_idx -= 1
                dirty = True

        # --- Regular Text Entry ---
        elif isinstance(ch, str) and ch.isprintable():
            node.text = node.text[:col_idx] + ch + node.text[col_idx:]
            col_idx += 1
            dirty = True


def print_help():
    print(
        "Usage:\n"
        "  outline.py                         Start a new blank outline\n"
        "  outline.py <file.txt|file.opml>    Open or create an outline file\n"
        "  outline.py <in> --export <out>     Convert between .txt and .opml\n"
        "  outline.py -h | --help             Show this help message"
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
