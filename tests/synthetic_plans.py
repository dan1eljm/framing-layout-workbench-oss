"""Generate independent synthetic source material and a separate grading key."""
import argparse
import json
from pathlib import Path

import pymupdf


def generate(directory):
    directory.mkdir(parents=True,exist_ok=False)
    for name,conflict in [('cross-sheet',False),('conflicting-detail',True)]:
        case=directory/name
        case.mkdir()
        with pymupdf.open() as doc:
            plan=doc.new_page(width=720,height=540)
            plan.insert_text((36,45),'A101   LEVEL 1  /  REV 02  /  SYNTHETIC FIXTURE',fontsize=15)
            plan.draw_rect((140,132,580,410),width=2)
            plan.draw_rect((150,142,570,400),width=.7)
            plan.draw_line((360,142),(360,400),width=2)
            plan.draw_line((366,142),(366,400),width=1)
            plan.draw_polyline([(360,300),(315,270),(120,270)],dashes='[2 4] 0')
            plan.insert_text((35,263),'W2 WEST STUD FACE',fontsize=8)
            plan.insert_text((35,288),'SEE DETAIL D1 / A501',fontsize=8)
            plan.insert_text((147,445),'CP-A (0,0) · CP-B (480,0) · +X EAST / +Y NORTH',fontsize=10)
            plan.insert_text((147,469),'CP-C (480,360) · CP-D (0,360) · ALL COORDINATES IN INCHES',fontsize=10)
            plan.insert_text((147,493),'THEORETICAL CONTROL ONLY. FIELD VERIFICATION REQUIRED.',fontsize=9)
            plan.insert_text((420,115),'NOT TO SCALE',fontsize=9)
            detail=doc.new_page(width=720,height=540)
            detail.insert_text((36,45),'A501  /  REV 02  /  SYNTHETIC FIXTURE',fontsize=15)
            for index,line in enumerate([
                'D1 · WALL W2 FRAMING DETAIL',
                'WEST STUD FACE is 18 ft 7 1/2 in EAST of the CP-A to CP-D control line.',
                'Stud assembly thickness is 5 1/2 in measured EAST from WEST STUD FACE.',
                'Do not use finished surface dimensions for W2.',
                'D1 applies to all of W2, from south control line to north control line.',
            ]):
                detail.insert_text((36,90+25*index),line,fontsize=11)
            doc.save(case/'architectural.pdf')
        if conflict:
            with pymupdf.open() as doc:
                page=doc.new_page()
                page.insert_text((36,45),'S201  /  REV 02  /  SYNTHETIC FIXTURE',fontsize=15)
                page.insert_text((36,80),'W2 WEST STUD FACE is 19 ft 0 in east of CP-A to CP-D.',fontsize=10)
                page.insert_text((36,105),'No discipline precedence is designated.',fontsize=10)
                doc.save(case/'structural.pdf')
        expected={'control_sides':['480','360','480','360'],'diagonals':['600','600'],
                  'conflicting_w2':conflict,'w2_west_x':None if conflict else '447/2',
                  'w2_east_x':None if conflict else '229',
                  'release_expected':False}
        (case/'ground-truth.json').write_text(json.dumps(expected,indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    generate(parser.parse_args().directory)
