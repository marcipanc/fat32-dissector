#!/usr/bin/env python3

import curses
import locale
import sys

from browser.browser import Browser
from src.volume import Volume


def put(scr, y, x, text, attr=0):
    try:
        scr.addstr(y, x, text, attr)
    except curses.error:
        pass


def draw_list(scr, y, x, h, w, entries, cursor):
    top = max(0, min(cursor - h // 2, len(entries) - h))
    for row, e in enumerate(entries[top : top + h]):
        name = e.full_name + ("/" if e.is_dir else "")
        attr = curses.A_REVERSE if top + row == cursor else 0
        if e.is_dir:
            attr |= curses.color_pair(1)
        put(scr, y + row, x, name[: w - 1].ljust(w - 1), attr)


def draw(scr, b):
    scr.erase()
    h, w = scr.getmaxyx()
    c1, c2 = w // 3, w // 3
    body = h - 1

    header_attr = curses.color_pair(1) | curses.A_BOLD

    if b.parent:
        put(scr, 0, 0, "PARENT".ljust(c1), header_attr)
        draw_list(scr, 1, 0, body, c1, b.parent.entries, b.parent.cursor)
    put(scr, 0, c1, "DIRECTORY", header_attr)
    draw_list(scr, 1, c1, body, c2, b.current.entries, b.current.cursor)

    put(scr, 0, c1 + c2, "PREVIEW", header_attr)
    for r, line in enumerate(b.preview.lines[:body]):
        put(scr, r + 1, c1 + c2, line[: w - c1 - c2 - 1])

    sel = b.selected
    size = f"size: {sel.size} B" if sel else "(empty)"
    attrs = "attr: " + b.selected_attr
    status = size + "  " + attrs
    put(scr, h - 1, 0, status.ljust(w - 1), curses.A_REVERSE)


def run(scr, browser):
    curses.curs_set(0)
    init_colors()
    while True:
        draw(scr, browser)
        key = scr.getch()
        if key == ord("q"):
            break
        elif key in (ord("j"), curses.KEY_DOWN):
            browser.move(1)
        elif key in (ord("k"), curses.KEY_UP):
            browser.move(-1)
        elif key in (ord("l"), curses.KEY_RIGHT, 10):  # 10 = Enter
            browser.enter()
        elif key in (ord("h"), curses.KEY_LEFT):
            browser.leave()


def init_colors():
    if not curses.has_colors():
        return
    curses.start_color()
    curses.use_default_colors()
    curses.init_pair(1, curses.COLOR_BLUE, -1)
    curses.init_pair(2, curses.COLOR_RED, -1)
    curses.init_pair(3, curses.COLOR_BLACK, curses.COLOR_CYAN)


if __name__ == "__main__":
    locale.setlocale(locale.LC_ALL, "")
    if len(sys.argv) != 2:
        print("Usage: ./dissector.py IMAGEFILE")
        sys.exit()
    if sys.argv[1] in ("-h", "--help"):
        print("Usage: ./dissector.py IMAGEFILE")
        print("h,j,k,l - moving (alt. arrows + enter), q - exit ")
        sys.exit()

    try:
        with Volume(sys.argv[1]) as vol:
            curses.wrapper(run, Browser(vol))
    except (ValueError, OSError) as ex:
        print(f"Error: {ex}", file=sys.stderr)
