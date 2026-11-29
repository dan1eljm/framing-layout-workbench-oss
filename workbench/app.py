import json
from pathlib import Path
import shutil
from contextlib import asynccontextmanager
from fractions import Fraction
from uuid import uuid4

from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import Field

from . import demo, jobs, pdf, repo
from .domain import Contract, Inches, measurement

STATIC = Path(__file__).with_name('static')


@asynccontextmanager
async def lifespan(app):
    repo.init()
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.mount('/static',StaticFiles(directory=STATIC),name='static')


@app.middleware('http')
async def private(request: Request, call_next):
    host = request.url.hostname
    origin = request.headers.get('origin')
    if host not in ('localhost','127.0.0.1','::1') or (origin and origin != str(request.base_url).rstrip('/')):
        return JSONResponse({'detail':'Only the local application origin is permitted'},403)
    if request.method not in ('GET','HEAD') and request.headers.get('sec-fetch-site') == 'cross-site':
        return JSONResponse({'detail':'Cross-site changes are blocked'},403)
    if request.url.path.endswith('/documents') and request.method == 'POST':
        length = request.headers.get('content-length','')
        if not length.isdecimal() or int(length) > pdf.MAX_BYTES+65536:
            return JSONResponse({'detail':'Upload exceeds the request limit'},413)
    result = await call_next(request)
    result.headers['Content-Security-Policy'] = "default-src 'self'; img-src 'self' blob:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'self'"
    result.headers['X-Content-Type-Options'] = 'nosniff'
    result.headers['Referrer-Policy'] = 'no-referrer'
    result.headers['Cache-Control'] = 'no-store'
    return result


@app.get('/')
def index():
    return FileResponse(STATIC/'index.html')


@app.get('/sw.js')
def worker():
    return FileResponse(STATIC/'sw.js',media_type='text/javascript')


class ProjectInput(Contract):
    name: str = Field(min_length=1,max_length=100)
    building: str = Field(default='',max_length=80)
    level: str = Field(default='',max_length=80)
    job: str = Field(default='',max_length=80)
    location: str = Field(default='',max_length=120)


class PracticeRecord(Contract):
    complete: bool
    note: str = Field(default='',max_length=500)
    observed: Inches | None = None


def get_project(db, key):
    row = db.execute('SELECT * FROM projects WHERE id=?',(key,)).fetchone()
    if not row:
        raise HTTPException(404,'Project not found')
    return dict(row)


def get_doc(db, key, document):
    row = db.execute('SELECT * FROM documents WHERE project=? AND id=?',(key,document)).fetchone()
    if not row:
        raise HTTPException(404,'Document not found')
    return dict(row)


@app.get('/api/projects')
def projects():
    with repo.connection() as db:
        return [dict(r) for r in db.execute('SELECT p.*,j.state AS analysis FROM projects p LEFT JOIN jobs j ON j.project=p.id ORDER BY archived, p.rowid DESC')]


@app.post('/api/projects',status_code=201)
def create(body: ProjectInput):
    key = uuid4().hex
    if not body.name.strip():
        raise HTTPException(422,'Enter a project name')
    with repo.connection() as db:
        db.execute('INSERT INTO projects(id,name,building,level,job,location) VALUES(?,?,?,?,?,?)',
                   (key,body.name.strip(),body.building,body.level,body.job,body.location))
        repo.audit(db,key,'Project created')
    return {'id':key}


@app.get('/api/projects/{key}')
def project(key: str):
    with repo.connection() as db:
        result = get_project(db,key)
        documents = repo.docs(db,key)
        job = db.execute('SELECT state,stage,alerts,proposal FROM jobs WHERE project=?',(key,)).fetchone()
        result.update(documents=[dict(doc, inventory=json.loads(doc['inventory'])) for doc in documents],
                      job={name:job[name] for name in ('state','stage','alerts')} if job else None, stages=jobs.STAGES, field_release=False,
                      events=[dict(r) for r in db.execute('SELECT event,detail,created FROM audit WHERE project=? ORDER BY id DESC LIMIT 50',(key,))],
                      progress=[dict(r) for r in db.execute('SELECT step,note,observed FROM progress WHERE project=? ORDER BY step',(key,))])
        if result['demo']:
            proposal = demo.proposal(documents[0])
            result['proposal'] = proposal.model_dump(mode='json')
            for step in result['proposal']['steps']:
                step['formatted'] = measurement(step['distance'])
                step['opposite_formatted'] = measurement(step['opposite']) if step['opposite'] is not None else None
            for log in result['progress']:
                step = next(item for item in proposal.steps if item.id == log['step'])
                log['difference'] = measurement(Fraction(log['observed'])-Fraction(step.distance)) if log['observed'] else None
        else:
            result['proposal'] = None
            result['draft'] = json.loads(job['proposal']) if job and job['state']=='needs-review' and job['proposal'] else None
        return result


@app.post('/api/projects/{key}/documents',status_code=201)
def upload(key: str, file: UploadFile = File(...), revision: str = Form('Unspecified',max_length=80),
           discipline: str = Form('',max_length=80), sheet: str = Form('',max_length=80)):
    data = file.file.read(pdf.MAX_BYTES+1)
    with repo.connection() as db:
        if get_project(db,key)['demo']:
            raise HTTPException(403,'Practice materials are fixed')
        try:
            document = repo.add_document(db,key,Path(file.filename or 'Drawing.pdf').name[:180],revision,discipline,sheet,data)
        except pdf.PdfError as exc:
            raise HTTPException(422,str(exc)) from exc
    return {'id':document}


@app.post('/api/projects/{key}/archive')
def archive(key: str, archived: bool = True):
    with repo.connection() as db:
        get_project(db,key)
        db.execute('UPDATE projects SET archived=? WHERE id=?',(archived,key))
        repo.audit(db,key,'Archived' if archived else 'Restored to library')
    return {'archived':archived}


@app.delete('/api/projects/{key}')
def delete(key: str):
    with repo.connection() as db:
        if get_project(db,key)['demo']:
            raise HTTPException(403,'Practice project is built in')
        db.execute('DELETE FROM projects WHERE id=?',(key,))
    directory = repo.folder(key)
    if directory.exists():
        shutil.rmtree(directory)
    return {'deleted':True}


def source(key, document):
    with repo.connection() as db:
        doc = get_doc(db,key,document)
    return doc, repo.folder(key)/f"{doc['sha256']}.pdf"


@app.get('/api/projects/{key}/documents/{document}/original')
def original(key: str, document: str):
    doc,path = source(key,document)
    return FileResponse(path, filename=doc['name'], media_type='application/pdf')


@app.get('/api/projects/{key}/documents/{document}/{page}/{action}')
def evidence(key: str, document: str, page: int, action: str,
             size: int = Query(1400,ge=120,le=3000), offset: int = Query(0,ge=0),
             crop: str | None = Query(None,max_length=80), q: str = Query('',max_length=140)):
    if action not in ('render','text','vectors','annotations','search','ocr') or (action == 'search' and not q.strip()):
        raise HTTPException(422,'Invalid evidence operation')
    doc,path = source(key,document)
    if not 1 <= page <= doc['pages']:
        raise HTTPException(404,'Page not found')
    try:
        region = [float(v) for v in crop.split(',')] if crop else [0,0,1,1]
        result = pdf.perform(path,action,page,region=region,size=size,offset=offset,query=q)
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc
    if action == 'render':
        return Response(result,media_type='image/png')
    meta = json.loads(doc['inventory'])[page-1]
    return {'document':document,'sha256':doc['sha256'],'revision':doc['revision'],
            'method':action,'page':meta,'result':result}


@app.post('/api/projects/{key}/analysis')
def analyze(key: str, background: BackgroundTasks, action: str = 'start'):
    with repo.connection() as db:
        item = get_project(db,key)
        if not item['demo']:
            raise HTTPException(409,'Live ChatGPT plan inference is unavailable. Company drawings stay local.')
        job = db.execute('SELECT * FROM jobs WHERE project=?',(key,)).fetchone()
        if action in ('cancel','pause'):
            if job and job['state']=='running':
                db.execute("UPDATE jobs SET state='paused' WHERE project=?",(key,))
            return {'state':'paused' if job and job['state']=='running' else (job['state'] if job else 'idle')}
        if action not in ('start','resume'):
            raise HTTPException(422,'Invalid analysis action')
        if job and job['state'] in ('running','practice-ready'):
            return {'state':job['state']}
        if action=='resume' and (not job or job['state']!='paused'):
            raise HTTPException(409,'No paused run')
        if not job or job['state']!='paused':
            db.execute('DELETE FROM checkpoints WHERE project=?',(key,))
            db.execute("INSERT OR REPLACE INTO jobs(project,state,inputs) VALUES(?,'running',?)",(key,repo.snapshot(db,key)))
        else:
            db.execute("UPDATE jobs SET state='running' WHERE project=?",(key,))
    background.add_task(jobs.run,key,jobs.MockProvider())
    return {'state':'running'}


@app.post('/api/projects/{key}/steps/{step}')
def progress(key: str, step: str, body: PracticeRecord):
    with repo.connection() as db:
        if not get_project(db,key)['demo']:
            raise HTTPException(403,'Field steps are locked')
        steps = demo.proposal(repo.docs(db,key)[0]).steps
        selected = next((item for item in steps if item.id==step),None)
        if selected is None:
            raise HTTPException(404,'Step not found')
        if body.complete:
            completed = {r['step'] for r in db.execute('SELECT step FROM progress WHERE project=?',(key,))}
            if not set(selected.prerequisites) <= completed:
                raise HTTPException(409,'Complete the preceding practice step first')
            if body.observed is not None and Fraction(body.observed)<=0:
                raise HTTPException(422,'Enter a positive observed distance')
            db.execute('INSERT OR REPLACE INTO progress VALUES(?,?,?,?)',(key,step,body.note,body.observed or ''))
        else:
            db.execute('DELETE FROM progress WHERE project=? AND step>=?',(key,step))
        audit_detail = f'{step} · {body.observed or "no observed value"} · {body.note}' if body.complete else step
        repo.audit(db,key,'Practice completed' if body.complete else 'Practice undone',audit_detail)
    return {'ok':True}


@app.get('/api/projects/{key}/audit')
def audit_report(key: str):
    result = project(key)
    with repo.connection() as db:
        result['checkpoints']=[dict(row,payload=json.loads(row['payload'])) for row in db.execute(
            'SELECT stage,payload,created FROM checkpoints WHERE project=? ORDER BY stage',(key,))]
    result['audit_schema']=1
    return JSONResponse(result,headers={'Content-Disposition':'attachment; filename="workbench-audit.json"'})
