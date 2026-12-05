from dataclasses import dataclass

from src.dir_entry import DirEntry
from src.fat_table import get_dir_entries
from src.volume import Volume

MAX_LINES = 100
MAX_BYTES = 4096


def hexdump(data):
    lines = []
    for offset in range(0, len(data), 16):
        chunk = data[offset : offset + 16]
        hex_part = " ".join(f"{b:02x}" for b in chunk)
        ascii_part = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        lines.append(f"{offset:04x}  {hex_part:<47}  {ascii_part}")
    return lines


@dataclass
class Frame:
    entry: DirEntry | None
    entries: list[DirEntry]
    cursor: int = 0


@dataclass
class Preview:
    kind: str  # "dir" | "text" | "hex" | "error" | "none"
    lines: list[str]


class Browser:
    def __init__(self, vol: Volume):
        self.vol = vol
        self.stack = [Frame(None, self._list(vol.info.root_clus))]
        self._preview = None

    @property
    def current(self) -> Frame:
        return self.stack[-1]

    @property
    def parent(self) -> Frame | None:
        if len(self.stack) <= 1:
            return None
        return self.stack[-2]

    @property
    def selected(self) -> DirEntry | None:
        frame = self.current
        if not frame.entries:
            return None
        return frame.entries[frame.cursor]

    @property
    def preview(self) -> Preview:
        if self._preview is None:
            self._preview = self._build_preview()
        return self._preview

    def _build_preview(self) -> Preview:
        sel = self.selected
        if sel is None:
            return Preview("none", [])
        try:
            if sel.is_dir:
                return Preview(
                    "dir",
                    [e.full_name for e in self._list(sel.get_start_cluster())][
                        :MAX_LINES
                    ],
                )

            size = min(sel.size, MAX_BYTES)
            data = (
                b"".join(self.vol.iter_file(sel.get_start_cluster(), size))
                if size
                else b""
            )
            if b"\0" in data:
                return Preview("hex", hexdump(data)[:MAX_LINES])
            text = data.decode("utf-8", "replace")
            lines = [
                "".join(c if c.isprintable() else "·" for c in ln.expandtabs(4))
                for ln in text.splitlines()[:MAX_LINES]
            ]
            return Preview("text", lines)

        except ValueError as ex:
            return Preview("error", [str(ex)])

    @property
    def selected_attr(self) -> str:
        sel = self.selected
        if not sel:
            return ""
        attrs = ""
        attrs += "A" if sel.is_archive else "-"
        attrs += "R" if sel.is_read_only else "-"
        attrs += "H" if sel.is_hidden else "-"
        attrs += "S" if sel.is_system else "-"
        attrs += "D" if sel.is_dir else "-"
        return attrs

    def move(self, delta: int) -> None:
        self._preview = None
        if delta == 0:
            return

        if delta < 0:
            if self.current.cursor == 0:
                return
            self.current.cursor -= 1
        else:
            if self.current.cursor >= len(self.current.entries) - 1:
                return
            self.current.cursor += 1

    def enter(self) -> None:
        self._preview = None
        sel = self.selected

        if not sel:
            return

        if not sel.is_dir:
            return

        new_frame = Frame(sel, self._list(sel.get_start_cluster()), 0)

        self.stack.append(new_frame)

    def leave(self) -> None:
        if len(self.stack) == 1:
            return

        self._preview = None
        self.stack.pop()

    def _list(self, cluster: int) -> list[DirEntry]:
        data = b"".join(self.vol.iter_file(cluster))
        return sorted(
            [e for e in get_dir_entries(data) if not e.is_dot_entry],
            key=lambda e: (e.full_name, e.is_dir),
        )
