from collections.abc import Iterator
from dataclasses import dataclass

from src.constants import BYTE_ORDER, FAT12, FAT16, FAT32, ClusterID
from src.fat_table import get_chain

VALID_BPS = (512, 1024, 2048, 4096)


def _is_pow2(n: int) -> bool:
    return n > 0 and n & (n - 1) == 0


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
    total_clusters: int  # Count of data clusters

    @classmethod
    def from_bytes(cls, sector_0: bytes) -> "VolumeInfo":
        if len(sector_0) < 512:
            raise ValueError("Boot sector is too short")
        if sector_0[510:512] != b"\x55\xaa":
            raise ValueError("Bad boot sector signature")

        bps = int.from_bytes(sector_0[11:13], BYTE_ORDER)
        spc = sector_0[13]
        rsvd = int.from_bytes(sector_0[14:16], BYTE_ORDER)
        fats = sector_0[16]
        root_ents = int.from_bytes(sector_0[17:19], BYTE_ORDER)
        ts16 = int.from_bytes(sector_0[19:21], BYTE_ORDER)
        fsz16 = int.from_bytes(sector_0[22:24], BYTE_ORDER)
        ts32 = int.from_bytes(sector_0[32:36], BYTE_ORDER)

        if bps not in VALID_BPS:
            raise ValueError(f"Invalid bytes per sector: {bps}")
        if not _is_pow2(spc) or spc > 128:
            raise ValueError(f"Invalid sectors per cluster: {spc}")
        if rsvd == 0 or fats == 0:
            raise ValueError("Invalid boot sector geometry")

        if fsz16 != 0:
            fat_sz = fsz16
        else:
            fat_sz = int.from_bytes(sector_0[36:40], BYTE_ORDER)
        tot_sec = ts16 or ts32

        if fat_sz == 0 or tot_sec == 0:
            raise ValueError("Invalid boot sector geometry")

        fat_start = rsvd
        root_dir_sectors = ((root_ents * 32) + (bps - 1)) // bps
        root_start = fat_start + (fats * fat_sz)
        first_data = root_start + root_dir_sectors
        data_sec = tot_sec - (rsvd + (fats * fat_sz) + root_dir_sectors)

        if data_sec <= 0:
            raise ValueError("No data area: FAT does not fit in volume")

        total_clusters = data_sec // spc
        root_clus = int.from_bytes(sector_0[44:48], BYTE_ORDER)

        if total_clusters < 4085:
            fat_type = FAT12
        elif total_clusters < 65525:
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
            total_clusters=total_clusters,
        )


class Volume:
    def __init__(self, image_path: str):
        self.image_path = image_path
        self.f = open(image_path, "rb")
        try:
            self.info = VolumeInfo.from_bytes(self.f.read(512))
            info = self.info
            if info.fat_type != FAT32:
                raise ValueError("Only FAT32 is supported")
            if not 2 <= info.root_clus < info.total_clusters + 2:
                raise ValueError(f"Invalid root cluster: {info.root_clus}")
            if (
                info.fat_size_sectors * info.bytes_per_sec // 4
                < info.total_clusters + 2
            ):
                raise ValueError("FAT is too small for the cluster count")

            fat_offset = info.bytes_per_sec * info.fat_start_sector
            self.f.seek(fat_offset)
            self.fat_data = self.f.read(info.fat_size_sectors * info.bytes_per_sec)
            self.f.seek(0)
        except Exception:
            self.f.close()
            raise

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

    def iter_file(self, cluster: ClusterID, size: int | None = None) -> Iterator[bytes]:
        remaining = size

        for cl in get_chain(self.fat_data, cluster):
            if remaining is not None and remaining <= 0:
                break

            chunk = self._read_cluster(cl)
            if remaining is not None:
                chunk = chunk[:remaining]
                remaining -= len(chunk)
            yield chunk
