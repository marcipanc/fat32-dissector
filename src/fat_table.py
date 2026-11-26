from collections.abc import Generator

from src.constants import BYTE_ORDER, ClusterID
from src.dir_entry import DirEntry


def _get_next(data: bytes, cl: ClusterID) -> ClusterID | None:
    offset = cl * 4
    if offset + 4 > len(data):
        raise ValueError("Cluster index out of FAT bounds")

    raw = int.from_bytes(data[offset : offset + 4], BYTE_ORDER)
    val = raw & 0x0FFFFFFF  # FAT32 reserves high 4 bits

    if val == 0x0FFFFFF7:
        raise ValueError(f"Bad cluster found: {val}")

    if 0x0FFFFFF8 <= val <= 0x0FFFFFFF:
        return None
    return val


def get_chain(data: bytes, start_cl: ClusterID) -> list[ClusterID]:
    visited = set()
    chain = []
    curr = start_cl

    while curr is not None:
        if curr in visited:
            raise ValueError(f"Corrupted chain at {curr}")

        chain.append(curr)
        visited.add(curr)
        curr = _get_next(data, curr)

    return chain


def get_dir_entries(data: bytes) -> Generator[DirEntry]:
    for i in range(0, len(data), 32):
        try:
            entry = DirEntry.from_bytes(data[i : i + 32])
        except ValueError:
            return

        if entry.is_empty:
            return

        if entry.is_deleted or entry.is_lfn or entry.is_volume_label:
            continue

        yield entry
