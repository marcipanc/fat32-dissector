import curses
import locale
from dataclasses import dataclass

from src.dir_entry import DirEntry
from src.fat_table import get_dir_entries
from src.volume import Volume


@dataclass
class Frame:
    entry: DirEntry | None
    entries: list[DirEntry]
    cursor: int = 0


@dataclass
class Preview:
    kind: str  # "dir" | "text" | "hex" | "error"
    lines: list[str]


class Browser:
    def __init__(self, vol: Volume):
        self.vol = vol
        self.stack = [Frame(None, self._list(vol.info.root_clus))]
        self._preview_key = None
        self._preview = None

    @property
    def current(self) -> Frame: ...
    @property
    def parent(self) -> Frame | None: ...
    @property
    def selected(self) -> DirEntry | None: ...
    @property
    def preview(self) -> Preview: ...

    def move(self, delta: int) -> None: ...
    def enter(self) -> None: ...
    def leave(self) -> None: ...

    def _list(self, cluster: int) -> list[DirEntry]:
        data = b"".join(self.vol.iter_file(cluster))
        return [e for e in get_dir_entries(data) if not e.is_dot_entry]


def run(scr):
    curses.curs_set(0)
    while True:
        scr.erase()
        scr.addstr(0, 0, "hello")
        key = scr.getch()
        if key == ord("q"):
            break


locale.setlocale(locale.LC_ALL, "")
curses.wrapper(run)
