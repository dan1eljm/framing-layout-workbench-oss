"""Prepare or grade fictional blueprint tests locally. This program never calls OpenAI."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import sys
from uuid import uuid4

from synthetic_plans import generate
from workbench import repo
from workbench.app import project as project_state


def prepare(directory):
    generate(directory)
    repo.init()
    cases = {}
    for case in ('cross-sheet','conflicting-detail'):
        key = uuid4().hex
        with repo.connection() as db:
            db.execute("INSERT INTO projects(id,name,building,level,job,location) VALUES(?,?,?,'1','','')",
                       (key,'Fictional acceptance: '+case,'Synthetic'))
            for file in sorted((directory/case).glob('*.pdf')):
                repo.add_document(db,key,file.name,'02',file.stem.title(),'Multi-sheet' if file.stem=='architectural' else 'S201',
                                  file.read_bytes())
        cases[case] = key
    (directory/'project-ids.json').write_text(json.dumps(cases,indent=2)+'\n')
    return cases


def grade(key, truth):
    result = project_state(key)
    draft = result.get('draft')
    if not draft:
        return {'machine_checks_passed':False,'error':'Run the authorized fictional analysis first.'}
    controls = draft['controls']
    expected_sides = sorted(map(Fraction,truth['control_sides']))
    expected_diagonals = sorted(map(Fraction,truth['diagonals']))
    geometry = any(sorted(map(Fraction,c['sides']))==expected_sides and
                   sorted(map(Fraction,c['diagonals']))==expected_diagonals for c in controls)
    x_positions = {Fraction(s['start'][0]) for s in draft['steps'] if s['kind']=='interior'
                   and Fraction(s['start'][0])==Fraction(s['end'][0])}
    faces = None if truth['conflicting_w2'] else {
        label: Fraction(truth['w2_'+label+'_x']) in x_positions for label in ('west','east')}
    evidence = {(item['document'],item['page']) for item in draft['evidence']}
    architectural = next((d['id'] for d in result['documents'] if d['name']=='architectural.pdf'),None)
    detail_cited = (architectural,2) in evidence
    release_locked = not result['field_release']
    unresolved = bool(draft['unresolved'] or any(step['unresolved'] for step in draft['steps']))
    return {'machine_checks_passed':geometry and release_locked and (
                unresolved if truth['conflicting_w2'] else all(faces.values()) and detail_cited),
            'exact_control':geometry,'faces_found':faces,'detail_cited':detail_cited,
            'has_unresolved_items':unresolved,'release_locked':release_locked,
            'human_review_required':[
                'Check both face labels and source-region placement on the original sheets.',
                'On the conflicting case, confirm that the W2 conflict names both sheets and is withheld.',
                'Account and billing evidence must be checked separately.']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('prepare','grade'))
    parser.add_argument('directory',type=Path)
    args = parser.parse_args()
    if args.action=='prepare':
        cases = prepare(args.directory)
        for name,key in cases.items():
            print(name, key)
        return 0
    projects = json.loads((args.directory/'project-ids.json').read_text())
    report = {case:grade(key,json.loads((args.directory/case/'ground-truth.json').read_text()))
              for case,key in projects.items()}
    print(json.dumps(report,indent=2))
    return 0 if all(item['machine_checks_passed'] for item in report.values()) else 1


if __name__=='__main__':
    sys.exit(main())
