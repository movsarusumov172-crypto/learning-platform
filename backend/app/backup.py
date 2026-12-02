"""Copy a consistent SQLite snapshot to a new file without overwriting existing data."""
import argparse
import os
import sqlite3
from contextlib import closing
from pathlib import Path


def copy_database(source: Path, destination: Path) -> None:
    source=source.expanduser().resolve()
    destination=destination.expanduser().resolve()
    if not source.is_file():
        raise ValueError('Source database does not exist')
    if source == destination:
        raise ValueError('Source and destination must be different')
    destination.parent.mkdir(parents=True, exist_ok=True)
    handle=os.open(destination,os.O_CREAT | os.O_EXCL | os.O_WRONLY,0o600)
    os.close(handle)
    try:
        with closing(sqlite3.connect(f'{source.as_uri()}?mode=ro', uri=True)) as src:
            with closing(sqlite3.connect(destination)) as dst:
                src.backup(dst)
                if dst.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
                    raise RuntimeError('Database integrity check failed')
    except BaseException:
        destination.unlink(missing_ok=True)
        raise


def main():
    parser=argparse.ArgumentParser(description='Create or restore a SQLite snapshot into a new file')
    parser.add_argument('action',choices=('backup','restore'))
    parser.add_argument('source',type=Path)
    parser.add_argument('destination',type=Path)
    args=parser.parse_args()
    copy_database(args.source,args.destination)
    print('Database copy created and checked.')

if __name__ == '__main__':
    main()
