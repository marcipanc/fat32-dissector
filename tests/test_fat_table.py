import pytest

from src.fat_table import get_chain, get_dir_entries


def test_get_chain():
    fat = b"\x01\x00\x00\x00\x02\x00\x00\x00\xff\xff\xff\x0f"  # correct chain
    assert list(get_chain(fat, 0)) == [0, 1, 2]


def test_cycle():
    fat = b"\x01\x00\x00\x00\x00\x00\x00\x00"  # cycle chain
    with pytest.raises(ValueError):
        list(get_chain(fat, 0))


def test_bad():
    fat = b"\xf7\xff\xff\x0f"  # bad cluster
    with pytest.raises(ValueError):
        list(get_chain(fat, 0))


def test_eof():
    assert list(get_chain(b"\xf8\xff\xff\x0f", 0)) == [0]
    assert list(get_chain(b"\xff\xff\xff\x0f", 0)) == [0]


def make_entry(name: bytes, attr: int = 0x20) -> bytes:
    return name.ljust(11, b" ") + bytes([attr]) + b"\x00" * 20


def test_get_dir_entries_skips_and_stops():
    data = (
        make_entry(b"AAAA")
        + make_entry(b"\xe5BBB")
        + make_entry(b"LFN", attr=0x0F)
        + make_entry(b"LABEL", attr=0x08)
        + make_entry(b"CCCC", attr=0x10)
        + b"\x00" * 32
        + make_entry(b"DDDD")
    )
    entries = list(get_dir_entries(data))
    assert [e.name for e in entries] == [b"AAAA    ", b"CCCC    "]


def test_get_dir_entries_empty_and_no_terminator():
    assert list(get_dir_entries(b"")) == []
    assert list(get_dir_entries(b"\x00" * 32)) == []

    data = make_entry(b"AAAA") + make_entry(b"BBBB")
    assert len(list(get_dir_entries(data))) == 2
