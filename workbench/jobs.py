"""Durable stage execution. The offline provider never reads company plans."""
import json
from typing import Protocol

from pydantic import ValidationError

from . import demo, repo
from .domain import Proposal, check

STAGES = (
    'Inventory and scope', 'Notes and assembly evidence', 'Floor coverage',
    'Control frame', 'Framing and openings', 'Exact measurements', 'Control-first sequence',
    'Source review', 'Independent arithmetic checks', 'Release gate',
)


class Provider(Protocol):
    name: str

    def stage(self, index: int, documents: list[dict]) -> dict: ...


class MockProvider:
    name = 'mock'

    def stage(self, index, documents):
        document = documents[0]
        if index == 0:
            return {'documents': [d['id'] for d in documents], 'pages': sum(d['pages'] for d in documents)}
        if index == 6:
            return {'proposal': demo.proposal(document).model_dump(mode='json')}
        return {'practice': True, 'simulated': True, 'fixture': 'cedar'}


def run(project, provider: Provider):
    for _ in STAGES:
        with repo.connection() as db:
            job = db.execute('SELECT * FROM jobs WHERE project=?',(project,)).fetchone()
            if job is None or job['state'] != 'running':
                return
            if repo.snapshot(db,project) != job['inputs']:
                db.execute("UPDATE jobs SET state='superseded' WHERE project=?",(project,))
                return
            if not db.execute('SELECT demo FROM projects WHERE id=?',(project,)).fetchone()['demo']:
                db.execute("UPDATE jobs SET state='failed',alerts=? WHERE project=?",
                           (json.dumps(['LIVE_PROVIDER_DISABLED']),project))
                return
            index = job['stage']
            documents = repo.docs(db,project)
            try:
                data = provider.stage(index, documents)
                if index == 6:
                    proposal = Proposal.model_validate(data['proposal'])
                    db.execute('UPDATE jobs SET proposal=? WHERE project=?',(proposal.model_dump_json(),project))
                if index == 8:
                    proposal = Proposal.model_validate_json(job['proposal'])
                    data = {'issues': check(proposal,{doc['id']:doc for doc in documents})}
                    db.execute('UPDATE jobs SET alerts=? WHERE project=?',(json.dumps(data['issues']),project))
                if index == 9:
                    data = {'field_release': False, 'status': 'Practice only'}
            except ValidationError as error:
                diagnostics = [{'code': item['type'], 'path': item['loc']}
                               for item in error.errors(include_input=False,include_context=False)]
                db.execute("UPDATE jobs SET state='failed',alerts=? WHERE project=?",
                           (json.dumps(diagnostics),project))
                return
            except (ValueError, KeyError, TypeError):
                db.execute("UPDATE jobs SET state='failed',alerts=? WHERE project=?",
                           (json.dumps(['PROVIDER_CONTRACT_INVALID']),project))
                return
            db.execute('INSERT OR REPLACE INTO checkpoints(project,stage,payload) VALUES(?,?,?)',
                       (project,index,json.dumps(data)))
            state = ('failed' if json.loads(job['alerts']) else 'practice-ready') if index == 9 else 'running'
            db.execute('UPDATE jobs SET state=?,stage=? WHERE project=?',(state,index+1,project))
            repo.audit(db,project,STAGES[index], 'Mock checkpoint')
