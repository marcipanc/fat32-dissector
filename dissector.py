import argparse
import curses

from volume import Volume


def draw_screen(): ...


def handle_key(key: str): ...


def parse_args():
    parser = argparse.ArgumentParser(
        prog="python dissector.py",
        description="A simple utility for viewing FAT32 files and directory listings",
    )

    parser.add_argument("IMAGE", type=str, help="Path to FAT32 image")

    args = parser.parse_args()
    return args


def main(stdscr):
    args = parse_args()

    with Volume(args.image) as vol:
        while True:
            draw_screen()
            key = stdscr.getch()
            handle_key(key)


if __name__ == "__main__":
    main(...)
