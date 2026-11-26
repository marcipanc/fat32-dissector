from dataclasses import dataclass

from src.constants import BYTE_ORDER, FAT12, FAT16, FAT32, ClusterID
from src.fat_table import get_chain


@dataclass
class VolumeInfo:
    """The class implements struct for valuable info about file system"""

    bytes_per_sec: int  # Count of bytes per one sector
    sec_per_clus: int  # Count of sectors per one cluster
    fat_start_sector: int  # First sector of FAT table
    fat_size_sectors: int  # Size of FAT table
    num_fats: int  # Number of FAT tables
    first_data_sector: int  # First sector of data
    root_start_sector: int  # First sector of root dir for FAT12/16
    root_clus: int  # Root dir cluster for FAT32
    fat_type: int  # Type of file system

    @classmethod
    def from_bytes(cls, sector_0: bytes) -> "VolumeInfo":
        bps = int.from_bytes(sector_0[11:13], BYTE_ORDER)
        spc = sector_0[13]
        rsvd = int.from_bytes(sector_0[14:16], BYTE_ORDER)
        fats = sector_0[16]
        root_ents = int.from_bytes(sector_0[17:19], BYTE_ORDER)
        ts16 = int.from_bytes(sector_0[19:21], BYTE_ORDER)
        fsz16 = int.from_bytes(sector_0[22:24], BYTE_ORDER)
        ts32 = int.from_bytes(sector_0[32:36], BYTE_ORDER)

        if fsz16 != 0:
            fat_sz = fsz16
        else:
            fat_sz = int.from_bytes(sector_0[36:40], BYTE_ORDER)

        fat_start = rsvd
        root_dir_sectors = ((root_ents * 32) + (bps - 1)) // bps
        root_start = fat_start + (fats * fat_sz)
        first_data = root_start + root_dir_sectors
        tot_sec = ts16 or ts32
        data_sec = tot_sec - (rsvd + (fats * fat_sz) + root_dir_sectors)

        total_clusters = data_sec // spc
        root_clus = int.from_bytes(sector_0[44:48], BYTE_ORDER)

        if total_clusters < 4085:
            fat_type = FAT12
        elif total_clusters < 65625:
            fat_type = FAT16
        else:
            fat_type = FAT32

        if fat_type != FAT32:
            root_clus = -1

        return cls(
            bytes_per_sec=bps,
            sec_per_clus=spc,
            fat_start_sector=fat_start,
            fat_size_sectors=fat_sz,
            num_fats=fats,
            first_data_sector=first_data,
            root_start_sector=root_start,
            root_clus=root_clus,
            fat_type=fat_type,
        )


class Volume:
    def __init__(self, image_path: str):
        self.image_path = image_path
        self.f = open(image_path, "rb")
        self.info = VolumeInfo.from_bytes(self.f.read(512))
        fat_offset = self.info.bytes_per_sec * self.info.fat_start_sector
        self.f.seek(fat_offset)
        self.fat_data = self.f.read(
            self.info.fat_size_sectors * self.info.bytes_per_sec
        )
        self.f.seek(0)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.f.close()

    def _read_cluster(self, cluster: ClusterID) -> bytes:
        cluster_size = self.info.bytes_per_sec * self.info.sec_per_clus
        offset = (self.info.first_data_sector * self.info.bytes_per_sec) + (
            cluster - 2
        ) * cluster_size
        self.f.seek(offset)
        return self.f.read(cluster_size)

    def read_file(self, cluster: ClusterID, size: int) -> bytes:
        data = bytearray()
        remaining = size

        for cl in get_chain(self.fat_data, cluster):
            if remaining <= 0:
                break

            chunk = self._read_cluster(cl)
            take = min(len(chunk), remaining)
            data.extend(chunk[:take])
            remaining -= take

        return bytes(data)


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

    def get_start_cluster(self):
        return (self.first_cluster_high << 16) | self.first_cluster_low
