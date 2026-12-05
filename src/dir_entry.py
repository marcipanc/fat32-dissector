from dataclasses import dataclass

from src.constants import BYTE_ORDER


@dataclass
class DirEntry:
    name: bytes  # Short name in 8.3 format
    ext: bytes  # Extention in 8.3 format
    attr: int  # File attribute
    first_cluster_high: int  # High word of cluster number (for FAT32)
    first_cluster_low: int  # Low word of cluster number (for FAT12/16)
    size: int  # Size of file in bytes

    @classmethod
    def from_bytes(cls, entry: bytes):
        if len(entry) != 32:
            raise ValueError("Entry size must be equal to 32")

        return cls(
            name=entry[:8],
            ext=entry[8:11],
            attr=entry[11],
            first_cluster_high=int.from_bytes(entry[20:22], BYTE_ORDER),
            first_cluster_low=int.from_bytes(entry[26:28], BYTE_ORDER),
            size=int.from_bytes(entry[28:32], byteorder=BYTE_ORDER),
        )

    @property
    def is_empty(self):
        return self.name[0] == 0x00

    @property
    def is_deleted(self):
        return self.name[0] == 0xE5

    @property
    def is_dir(self):
        return bool(self.attr & 0x10)

    @property
    def is_lfn(self) -> bool:
        return (self.attr & 0x3F) == 0x0F

    @property
    def is_volume_label(self) -> bool:
        return bool(self.attr & 0x08)

    @property
    def is_dot_entry(self):
        return self.name.startswith(b".")

    @property
    def full_name(self) -> str:
        n = self.name.decode("ascii", errors="ignore").strip()
        e = self.ext.decode("ascii", errors="ignore").strip()
        return f"{n}.{e}" if e else n

    @property
    def is_read_only(self) -> bool:
        return bool(self.attr & 0x01)

    @property
    def is_hidden(self) -> bool:
        return bool(self.attr & 0x02)

    @property
    def is_system(self) -> bool:
        return bool(self.attr & 0x04)

    @property
    def is_archive(self) -> bool:
        return bool(self.attr & 0x20)

    def get_start_cluster(self):
        return (self.first_cluster_high << 16) | self.first_cluster_low
