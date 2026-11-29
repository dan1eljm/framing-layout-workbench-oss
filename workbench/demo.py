"""Hand-authored fictional training material. No semantic inference."""
import pymupdf as pdf

from .domain import Proposal


def drawing():
    doc = pdf.open()
    page = doc.new_page(width=1000, height=640)
    ink = (.24, .31, .36)
    soft = (.67, .71, .73)
    pale = (.91, .93, .93)

    def line(a, b, color=ink, width=1, dashes=None):
        page.draw_line(a, b, color=color, width=width, dashes=dashes)

    def label(x, y, text, size=11, color=ink):
        page.insert_text((x, y), text, fontsize=size, color=color)

    for x in range(90, 930, 20):
        line((x, 65), (x, 550), pale, .4)
    for y in range(65, 551, 20):
        line((90, y), (920, y), pale, .4)
    page.draw_rect((222, 142, 770, 463), color=ink, width=2)
    page.draw_rect((230, 150, 762, 455), color=ink, width=1)
    for x, top, bottom in [(409, 150, 310), (417, 150, 310), (586, 150, 455), (594, 150, 455), (471, 370, 455), (479, 370, 455)]:
        line((x,top),(x,bottom))
    for a, b, c in [(230, 510, 310), (230, 510, 318), (594, 762, 302), (594, 762, 310), (417, 586, 370), (417, 586, 378)]:
        line((a,c),(b,c))
    for x, y, w, h in [(245,165,60,97),(604,165,140,32),(695,197,49,72),(635,224,70,40),(255,360,95,60),(606,349,68,84),(493,391,72,48)]:
        page.draw_rect((x,y,x+w,y+h),color=soft,width=.75)
    for x, y, direction in [(409,266,-1),(522,314,-1),(586,348,-1),(471,422,-1),(685,306,1)]:
        line((x,y),(x+direction*38,y),soft)
        page.draw_bezier((x,y+38),(x+direction*21,y+38),(x+direction*38,y+21),(x+direction*38,y),color=soft,width=.85)
    for x, l in [(222,'1'),(409,'2'),(586,'3'),(770,'4')]:
        line((x,104),(x,494),soft,.5,'[7 4 1 4] 0')
        page.draw_circle((x,90),11,color=soft,width=.65,fill=(1,1,1))
        label(x-3,94,l,9)
    for y,l in [(142,'X'),(310,'Y'),(463,'Z')]:
        line((167,y),(817,y),soft,.5,'[7 4 1 4] 0')
        page.draw_circle((151,y),11,color=soft,width=.65,fill=(1,1,1))
        label(148,y+3,l,9)
    for x,y,text in [(310,231,'UTILITY'),(455,228,'ENTRY'),(643,279,'KITCHEN'),(293,442,'STUDIO'),(504,429,'STORAGE'),(671,409,'WORKSHOP'),(457,345,'HALL')]:
        label(x,y,text,10)
    for x in (222,770):
        line((x,463),(x,518),soft,.6)
        line((x-4,510),(x+4,502),ink)
    line((222,506),(770,506),soft,.65)
    label(475,523,"40'-0\"",12)
    line((183,142),(183,463),soft,.65)
    label(105,336,"30'-0\"",11)
    line((871,138),(871,94),ink,1)
    line((871,94),(864,105),ink)
    line((871,94),(878,105),ink)
    label(867,85,'N',13)
    line((83,571),(917,571),soft)
    label(85,595,'01   PRACTICE FLOOR PLAN',17)
    label(85,614,'CEDAR STUDIO / FICTIONAL TRAINING SHEET',9)
    label(760,596,'A-101  /  REV 01',15)
    label(760,615,'ISSUED FOR PRACTICE ONLY',8)
    return doc.tobytes()


def proposal(doc):
    ref = dict(id='E1', document=doc['id'], sha256=doc['sha256'], revision=doc['revision'],
               page=1, region=[.14,.19,.80,.84], quote='40′ × 30′ practice control rectangle', method='synthetic')
    steps = []
    rows = [
        ('control','Set the control baseline','Traza la línea base de control','A','B','+X','480',('0','0'),('480','0'),(.222,.724,.770,.724)),
        ('control','Establish perpendicular control','Traza el control perpendicular','A','C','+Y','360',('0','0'),('0','360'),(.222,.724,.222,.222)),
        ('control','Check both control diagonals','Revisa ambas diagonales de control','A','D','+X / +Y','600',('0','0'),('480','360'),(.222,.724,.770,.222)),
        ('exterior','Trace the south framing face','Traza la cara sur del entramado','P1','P2','+X','480',('0','6'),('480','6'),(.222,.714,.770,.714)),
        ('interior','Trace the corridor face','Traza la cara del pasillo','P3','P4','+X','240',('0','170'),('240','170'),(.230,.496,.510,.496)),
        ('verify','Check the training layout','Revisa el trazado de práctica','C','D','+X','480',('0','360'),('480','360'),(.222,.222,.770,.222)),
    ]
    for i,(kind,en,es,hook,destination,direction,distance,start,end,overlay) in enumerate(rows,1):
        steps.append(dict(id=f'S{i:02}', scope='Studio · Level 01', kind=kind, prerequisites=[f'S{i-1:02}'] if i>1 else [],
                          evidence=['E1'], frame='practice-control', hook=hook, destination=destination, direction=direction,
                          distance=distance, start=start, end=end, overlay=overlay, en=en, es=es,
                          face='Inside framing face' if kind in ('interior','exterior') else 'Control reference',
                          opposite='11/2' if kind in ('exterior','interior') else None,
                          check_en='Practice control: check all four sides and both diagonals using the fictional reference.',
                          check_es='Control de práctica: revisa los cuatro lados y ambas diagonales con la referencia ficticia.'))
    return Proposal(provider='mock', frame='practice-control', origin=('0','0'), axes=('+X right','+Y up'),
                    evidence=[ref], steps=steps, coverage=['Fictional training sequence only'], unresolved=[],
                    controls=[dict(id='C1',evidence=['E1'],vertices=[('0','0'),('480','0'),('480','360'),('0','360')],
                                   sides=['480','360','480','360'],diagonals=['600','600'])])
