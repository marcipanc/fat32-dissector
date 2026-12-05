# FAT32 dissector 

An application that allows you to view the contents of an FAT32 image file

## Requirements and Privileges

* Python 3.13 or higher.

## Project Structure

* `cdissector.py` — Console version of application
* `dissector.py` — TUI version of application
* `src/` — Core logic 
* `tests/` — Test suites. Run all tests simultaneously using ./runtests.sh

## Usage Examples

View all available options and flags:
```bash
./cdissector.py fat.img --help
```

Show image info
```bash
./cdissector.py fat.img info
```

Show root directory entries
```bash
./cdissector.py fat.img ls 
```

Copy 1.TXT file from root to host root
```bash
./cdissector.py fat.img cp /1.TXT 1.txt 
```

Run TUI version of application
```bash
./dissector.py fat.img 
```




