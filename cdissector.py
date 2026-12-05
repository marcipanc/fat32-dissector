#!/usr/bin/env python3
import argparse
import sys
from dataclasses import asdict
from pathlib import Path

from browser.browser import hexdump
from src.dir_entry import DirEntry
from src.fat_table import get_dir_entries
from src.volume import Volume

HEX_DEFAULT_BYTES = 256


def list_dir(vol: Volume, cluster: int) -> list[DirEntry]:
    if cluster < 2:
        raise ValueError(f"Invalid directory cluster: {cluster}")

    data = b"".join(vol.iter_file(cluster))
    return sorted(
        [e for e in get_dir_entries(data) if not e.is_dot_entry],
        key=lambda e: e.full_name,
    )


def find_entry(vol: Volume, path: str) -> DirEntry | None:
    entry = None
    cluster = vol.info.root_clus

    for part in path.split("/"):
        if not part:
            continue

        if entry is not None and not entry.is_dir:
            raise ValueError(f"Not a directory: {entry.full_name}")

        for e in list_dir(vol, cluster):
            if e.full_name.upper() == part.upper():
                entry = e
                break
        else:
            raise ValueError(f"No such file or directory: {path}")

        cluster = entry.get_start_cluster()

    return entry


def format_attr(entry: DirEntry) -> str:
    attrs = ""
    attrs += "A" if entry.is_archive else "-"
    attrs += "R" if entry.is_read_only else "-"
    attrs += "H" if entry.is_hidden else "-"
    attrs += "S" if entry.is_system else "-"
    attrs += "D" if entry.is_dir else "-"
    return attrs


def print_entry(entry: DirEntry, long: bool) -> None:
    name = entry.full_name + ("/" if entry.is_dir else "")
    if not long:
        print(name)
        return

    size = "<DIR>" if entry.is_dir else str(entry.size)
    print(f"{format_attr(entry)}  {size:>10}  {name}")


def print_dir(
    vol: Volume,
    cluster: int,
    path: str,
    long: bool,
    recursive: bool,
    visited: set[int],
) -> None:
    if cluster in visited:
        raise ValueError(f"Directory loop detected at {path}")
    visited.add(cluster)

    entries = list_dir(vol, cluster)
    if recursive:
        print(f"{path}:")

    for e in entries:
        print_entry(e, long)

    if recursive:
        for e in entries:
            if e.is_dir:
                print()
                sub_path = f"{path.rstrip('/')}/{e.full_name}"
                print_dir(
                    vol, e.get_start_cluster(), sub_path, long, recursive, visited
                )


def cmd_info(vol: Volume, args) -> None:
    for key, value in asdict(vol.info).items():
        print(f"{key}: {value}")


def cmd_ls(vol: Volume, args) -> None:
    entry = find_entry(vol, args.path)
    path = "/" + args.path.strip("/")

    if entry is None:
        print_dir(vol, vol.info.root_clus, path, args.long, args.recursive, set())
    elif entry.is_dir:
        print_dir(
            vol, entry.get_start_cluster(), path, args.long, args.recursive, set()
        )
    else:
        print_entry(entry, args.long)


def cmd_cat(vol: Volume, args) -> None:
    entry = find_entry(vol, args.path)
    if entry is None or entry.is_dir:
        raise ValueError(f"Is a directory: {args.path}")

    for chunk in vol.iter_file(entry.get_start_cluster(), entry.size):
        sys.stdout.buffer.write(chunk)


def cmd_hex(vol: Volume, args) -> None:
    entry = find_entry(vol, args.path)
    if entry is None or entry.is_dir:
        raise ValueError(f"Is a directory: {args.path}")

    size = min(entry.size, args.bytes)
    data = b"".join(vol.iter_file(entry.get_start_cluster(), size)) if size > 0 else b""
    for line in hexdump(data):
        print(line)


def safe_name(name: str) -> str:
    if not name or "/" in name or "\\" in name or "\0" in name:
        raise ValueError(f"Unsafe file name in image: {name!r}")
    return name


def copy_file(vol: Volume, entry: DirEntry, dest: Path) -> None:
    f = open(dest, "xb")
    try:
        with f:
            for chunk in vol.iter_file(entry.get_start_cluster(), entry.size):
                f.write(chunk)
    except Exception:
        dest.unlink(missing_ok=True)
        raise


def copy_dir(vol: Volume, cluster: int, dest: Path, visited: set[int]) -> None:
    if cluster in visited:
        raise ValueError(f"Directory loop detected at cluster {cluster}")
    visited.add(cluster)

    dest.mkdir(exist_ok=True)

    for e in list_dir(vol, cluster):
        p = dest / safe_name(e.full_name)
        if e.is_dir:
            copy_dir(vol, e.get_start_cluster(), p, visited)
        else:
            copy_file(vol, e, p)


def cmd_copy(vol: Volume, args) -> None:
    entry = find_entry(vol, args.path)
    dest = Path(args.dest)

    if entry is None or entry.is_dir:
        if not args.recursive:
            raise ValueError(f"Is a directory: {args.path} (use -r)")

        if entry is None:
            cluster = vol.info.root_clus  # whole image: copy its contents into dest
        else:
            cluster = entry.get_start_cluster()
            if dest.is_dir():  # like cp -r: existing dest -> dest/NAME
                dest = dest / safe_name(entry.full_name)
        copy_dir(vol, cluster, dest, set())
    else:
        if dest.is_dir():
            dest = dest / safe_name(entry.full_name)
        copy_file(vol, entry, dest)


def parse_args():
    parser = argparse.ArgumentParser(
        prog="./cdissector.py",
        description="A simple console utility for viewing FAT32 files and directory listings",
    )

    parser.add_argument("IMAGE", type=str, help="Path to FAT32 image")

    sub = parser.add_subparsers(dest="command", required=True)

    info = sub.add_parser("info", help="Show volume parameters")
    info.set_defaults(func=cmd_info)

    ls = sub.add_parser("ls", help="List directory")
    ls.add_argument("path", nargs="?", default="/", help="Directory path (default: /)")
    ls.add_argument(
        "-l", "--long", action="store_true", help="Show attributes and sizes"
    )
    ls.add_argument(
        "-R", "--recursive", action="store_true", help="List subdirectories recursively"
    )
    ls.set_defaults(func=cmd_ls)

    cat = sub.add_parser("cat", help="Write file contents to stdout")
    cat.add_argument("path", help="File path")
    cat.set_defaults(func=cmd_cat)

    hexp = sub.add_parser("hex", help="Show hexdump of the beginning of a file")
    hexp.add_argument("path", help="File path")
    hexp.add_argument(
        "-n",
        "--bytes",
        type=int,
        default=HEX_DEFAULT_BYTES,
        help=f"Number of bytes to show (default: {HEX_DEFAULT_BYTES})",
    )
    hexp.set_defaults(func=cmd_hex)

    copy = sub.add_parser("cp", help="Copy file or directory to the host")
    copy.add_argument("path", help="File path")
    copy.add_argument("dest", help="Destination path on host")
    copy.add_argument(
        "-r",
        "--recursive",
        action="store_true",
        help="Copy directory recursively",
    )
    copy.set_defaults(func=cmd_copy)

    args = parser.parse_args()
    return args


def main() -> int:
    args = parse_args()

    try:
        with Volume(args.IMAGE) as vol:
            args.func(vol, args)
    except (OSError, ValueError) as ex:
        print(f"Error: {ex}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
