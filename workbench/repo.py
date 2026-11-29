import json
import os
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from . import demo, pdf

ROOT = Path(os.environ.get('WORKBENCH_DATA', '.workbench')).resolve()
LOCK = threading.RLock()


@contextmanager
def connection():
    with LOCK:
        db = sqlite3.connect(ROOT / 'workspace.sqlite3')
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        try:
            with db:
                yield db
        finally:
            db.close()


def audit(db, project, event, detail=''):
    db.execute('INSERT INTO audit(project,event,detail) VALUES(?,?,?)', (project,event,detail))


def init():
    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    with connection() as db:
        if db.execute('PRAGMA user_version').fetchone()[0] == 0:
            script = Path(__file__).with_name('migrations').joinpath('001.sql').read_text()
            db.executescript('BEGIN IMMEDIATE;\n'+script+'\nCOMMIT;')
        db.execute("UPDATE jobs SET state='paused' WHERE state='running'")
        if not db.execute("SELECT 1 FROM projects WHERE id='cedar'").fetchone():
            db.execute("INSERT INTO projects(id,name,building,level,job,location,demo) VALUES(?,?,?,?,?,?,1)",
                       ('cedar','Cedar Studio','Studio','Level 01','PR-001','Training workspace'))
            add_document(db, 'cedar', 'Cedar Studio.pdf', '01', 'Architectural', 'A-101', demo.drawing())
            audit(db, 'cedar', 'Practice project created')


def folder(project):
    return ROOT / project


def add_document(db, project, name, revision, discipline, sheet, data):
    directory = folder(project)
    directory.mkdir(mode=0o700, exist_ok=True)
    digest, inventory = pdf.store(directory, data)
    duplicate = db.execute('SELECT id FROM documents WHERE project=? AND sha256=? AND revision=?',
                           (project,digest,revision)).fetchone()
    if duplicate:
        return duplicate['id']
    key = uuid4().hex
    db.execute('INSERT INTO documents VALUES(?,?,?,?,?,?,?,?,?)',
               (key,project,name,revision,digest,len(inventory),json.dumps(inventory),discipline,sheet))
    db.execute('DELETE FROM progress WHERE project=?',(project,))
    db.execute("UPDATE jobs SET state='superseded' WHERE project=?",(project,))
    audit(db,project,'Document added',f'{name} · {revision}')
    return key


def docs(db, project):
    return [dict(row) for row in db.execute('SELECT * FROM documents WHERE project=? ORDER BY rowid',(project,))]


def snapshot(db, project):
    return json.dumps([(doc['id'],doc['sha256'],doc['revision']) for doc in docs(db,project)])
