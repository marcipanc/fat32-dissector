import subprocess
from pathlib import Path

import pytest

ASSETS = Path(__file__).parent / "assets"


@pytest.fixture(scope="session")
def fat32_img(tmp_path_factory):
    dst = tmp_path_factory.mktemp("img") / "fat32.img"

    with open(dst, "wb") as f:
        f.write(b"\x00" * (64 * 1024 * 1024))

    subprocess.run(["mkfs.vfat", "-F", "32", "-n", "TESTFS", str(dst)], check=True)
    return dst


def test_volume_info(fat32_img):
    from src.volume import Volume

    with Volume(str(fat32_img)) as vol:
        assert vol.info.fat_type == 32
        assert vol.info.bytes_per_sec == 512
        assert vol.info.sec_per_clus == 1
        assert vol.info.num_fats == 2
