"""Copy or restore the complete local workspace with the server stopped."""
import argparse
import hashlib
from pathlib import Path
import shutil
import sqlite3
from tempfile import TemporaryDirectory

from .repo import ROOT


def copy_snapshot(source: Path, destination: Path):
    if destination.exists():
        raise ValueError('Destination already exists. Choose a new directory.')
    database = source / 'workspace.sqlite3'
    if not database.is_file():
        raise ValueError('The source does not contain a workspace database.')
    destination.parent.mkdir(parents=True, exist_ok=True)
    if source == destination or source in destination.parents:
        raise ValueError('Choose a destination outside the source workspace.')
    with TemporaryDirectory(dir=destination.parent) as directory:
        staging = Path(directory) / 'workspace'
        staging.mkdir(mode=0o700)
        with sqlite3.connect(database.as_uri()+'?mode=ro',uri=True) as original, sqlite3.connect(staging/'workspace.sqlite3') as copy:
            original.backup(copy)
            if copy.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                raise ValueError('The database failed its integrity check.')
            documents = copy.execute('SELECT DISTINCT project,sha256 FROM documents').fetchall()
        for project, digest in documents:
            if (project != 'cedar' and (len(project)!=32 or any(c not in '0123456789abcdef' for c in project))
                    or len(digest)!=64 or any(c not in '0123456789abcdef' for c in digest)):
                raise ValueError('The database contains an invalid file reference.')
            relative = Path(project) / (digest+'.pdf')
            original = source / relative
            if original.is_symlink() or original.parent.is_symlink():
                raise ValueError('The workspace contains a file link.')
            target = staging / relative
            target.parent.mkdir(mode=0o700,exist_ok=True)
            shutil.copyfile(original,target)
            with target.open('rb') as file:
                if hashlib.file_digest(file,'sha256').hexdigest()!=digest:
                    raise ValueError('An original PDF failed its checksum.')
        if destination.exists():
            raise ValueError('The destination appeared during the copy.')
        staging.rename(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation',choices=['backup','restore'])
    parser.add_argument('directory',type=Path)
    args = parser.parse_args()
    external = args.directory.resolve()
    source,destination = (ROOT,external) if args.operation=='backup' else (external,ROOT)
    try:
        copy_snapshot(source,destination)
    except (OSError,ValueError,sqlite3.Error) as exc:
        parser.exit(1,f'{exc}\n')
    print(destination)


if __name__=='__main__':
    main()
