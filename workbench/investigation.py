"""Read-only drawing evidence and a bounded ChatGPT investigation."""
import json
from fractions import Fraction
import re
import time
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from . import pdf, siwc
from .domain import Inches, Point, diagonal_display, squared_distance

MAX_TURNS = 12
MAX_CALLS = 32
MAX_CONTEXT = 16_000_000


class StrictArgs(BaseModel):
    model_config = ConfigDict(extra='forbid')


class Inventory(StrictArgs):
    document: str
    offset: int = Field(default=0, ge=0)


class Inspect(StrictArgs):
    document: str
    page: int = Field(ge=1)
    action: Literal['render','text','vectors','annotations','ocr']
    crop: tuple[float,float,float,float] = (0,0,1,1)
    size: int = Field(default=1500,ge=240,le=2600)
    offset: int = Field(default=0,ge=0)


class Calculate(StrictArgs):
    terms: list[Inches] | None = Field(default=None,min_length=1,max_length=24)
    endpoints: tuple[Point,Point] | None = None


SCHEMAS={
    'inventory':(Inventory,'List page labels and drawing transforms of a source document.'),
    'inspect':(Inspect,'Inspect visual page, normalized rotated crop, native positions, vector paths, annotations or raw OCR.'),
    'calculate':(Calculate,'Compute an exact signed sum or squared distance and display diagonal without interpreting drawings.'),
}
TOOLS=[{'type':'namespace','name':'drawings','description':'Read-only project evidence and rational arithmetic',
        'tools':[{'type':'function','name':name,'description':description,
                  'parameters':schema.model_json_schema(),'strict':False}
                 for name,(schema,description) in SCHEMAS.items()]}]


def exact(args):
    if args.terms is not None and args.endpoints is None:
        return {'exact_inches':str(sum(map(Fraction,args.terms)))}
    if args.terms is None and args.endpoints is not None:
        square=squared_distance(*args.endpoints)
        value,exact_value=diagonal_display(square)
        return {'exact_squared_inches':str(square),'display_inches':str(value),'display_is_exact':exact_value}
    raise ValueError('Choose either signed terms or two endpoints')


class EvidenceTools:
    def __init__(self, documents, directory, image, allowed_pages=None):
        self.documents=documents
        self.directory=directory
        self.image=image
        self.allowed_pages=allowed_pages
        self.inspections=set()
        self.calls=0
        self.turns=0
        self.deadline=time.monotonic()+720

    def invoke(self,name,raw):
        if name.startswith('drawings.'):
            name=name.removeprefix('drawings.')
        if name not in SCHEMAS or len(raw)>8192:
            raise ValueError('Unavailable tool or oversized arguments')
        args=SCHEMAS[name][0].model_validate_json(raw)
        if name=='calculate':
            return exact(args),None
        doc=self.documents.get(args.document)
        if not doc:
            raise ValueError('Document is outside the authorized selection')
        inventory=json.loads(doc['inventory'])
        if name=='inventory':
            pages=inventory[args.offset:args.offset+50]
            if self.allowed_pages is not None:
                pages=[page for page in pages if (args.document,page['page']) in self.allowed_pages]
            return {'pages':pages, 'next_offset':args.offset+50 if args.offset+50<len(inventory) else None},None
        candidate=(args.document,args.page)
        if args.page>doc['pages'] or self.allowed_pages is not None and candidate not in self.allowed_pages:
            raise ValueError('Page is outside the authorized selection')
        if not re.fullmatch(r'[0-9a-f]{64}',doc['sha256']):
            raise ValueError('Invalid stored source reference')
        path=self.directory/(doc['sha256']+'.pdf')
        value=pdf.perform(path,args.action,args.page,region=args.crop,size=args.size,offset=args.offset)
        meta={'document':args.document,'revision':doc['revision'],'sha256':doc['sha256'],
              'page':args.page,'crop':args.crop,'method':args.action,'transform':inventory[args.page-1]}
        if args.action=='render':
            self.inspections.add(candidate)
            return meta,self.image(value)
        if args.action in ('text','vectors') or (args.action=='ocr' and value.get('status')=='unverified'):
            self.inspections.add(candidate)
        meta['data']=value
        if len(json.dumps(meta))>160_000:
            raise ValueError('Result exceeds the output limit; request smaller evidence')
        return meta,None

    def loop(self,http,headers,name,effort,prompt,instructions,turn_limit=MAX_TURNS):
        messages=[{'role':'user','content':json.dumps(prompt)}]
        phase_end=min(MAX_TURNS,self.turns+turn_limit)
        while self.turns<phase_end and time.monotonic()<self.deadline:
            if len(json.dumps(messages))>MAX_CONTEXT:
                raise siwc.ConnectionError('The evidence request exceeded its local context budget')
            self.turns+=1
            result=siwc.response(http,headers(),name,effort,messages,instructions,{'type':'json_object'},TOOLS)
            output=result.get('output',[])
            calls=[item for item in output if item.get('type')=='function_call']
            if not calls:
                return json.loads(siwc.text_result(result))
            ids=[item['call_id'] for item in calls]
            if len(set(ids))!=len(ids) or self.calls+len(calls)>MAX_CALLS:
                raise siwc.ConnectionError('The drawing tool budget or call integrity check failed')
            # Send the function calls and outputs in the next stateless request.
            messages.extend({key:item[key] for key in ('type','call_id','name','arguments','namespace') if key in item}
                            for item in calls)
            for call in calls:
                self.calls+=1
                if time.monotonic()>=self.deadline:
                    raise siwc.ConnectionError('The investigation reached its local time budget')
                try:
                    if call.get('namespace','drawings')!='drawings':
                        raise ValueError('Unexpected namespace')
                    data,visual=self.invoke(call['name'],call['arguments'])
                except ValidationError:
                    data,visual={'error':'Tool arguments failed schema validation'},None
                except ValueError as error:
                    data,visual={'error':str(error)},None
                content=[{'type':'input_text','text':json.dumps(data)}]
                if visual:
                    content.append(visual)
                messages.append({'type':'function_call_output','call_id':call['call_id'],'output':content})
        raise siwc.ConnectionError('The investigation reached its local request or time budget')
