"""Versioned proposals and independent, exact checks."""
from fractions import Fraction
from math import isqrt
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from typing_extensions import Annotated

Inches = Annotated[str, StringConstraints(pattern=r'^-?\d{1,12}(?:/[1-9]\d{0,8})?$')]
Point = tuple[Inches, Inches]


class Contract(BaseModel):
    model_config = ConfigDict(extra='forbid')


class Evidence(Contract):
    id: str
    document: str
    sha256: str
    revision: str
    page: int = Field(ge=1)
    region: tuple[float, float, float, float]
    quote: str
    method: Literal['visual', 'native-text', 'vector', 'ocr', 'synthetic']


class Step(Contract):
    id: str
    scope: str
    kind: Literal['control', 'exterior', 'interior', 'opening', 'feature', 'verify']
    prerequisites: list[str]
    evidence: list[str]
    frame: str
    hook: str
    destination: str
    direction: str
    face: str
    distance: Inches
    start: Point
    end: Point
    en: str
    es: str
    check_en: str
    check_es: str
    overlay: tuple[float, float, float, float]
    opposite: Inches | None = None
    unresolved: list[str] = Field(default_factory=list)


class ControlNetwork(Contract):
    id: str
    evidence: list[str]
    shape: Literal['rectangle', 'quadrilateral'] = 'rectangle'
    vertices: tuple[Point, Point, Point, Point]
    sides: tuple[Inches, Inches, Inches, Inches]
    diagonals: tuple[Inches, Inches]


class DimensionChain(Contract):
    id: str
    evidence: list[str]
    terms: list[Inches] = Field(min_length=1, max_length=100)
    expected: Inches


class Proposal(Contract):
    version: Literal[1] = 1
    provider: Literal['mock', 'subscription']
    frame: str
    origin: Point
    axes: tuple[str, str]
    evidence: list[Evidence]
    steps: list[Step]
    coverage: list[str]
    unresolved: list[str]
    controls: list[ControlNetwork] = Field(default_factory=list)
    chains: list[DimensionChain] = Field(default_factory=list)


def point(value):
    return tuple(map(Fraction, value))


def squared_distance(a, b):
    return sum((x-y)**2 for x, y in zip(point(a), point(b), strict=True))


def diagonal_display(squared, subdivisions=16):
    """Return (display rational, exact). Subdivisions apply only to irrational roots."""
    if squared < 0 or subdivisions < 1:
        raise ValueError('Expected a nonnegative square and positive display subdivision')
    squared = Fraction(squared)
    numerator, denominator = isqrt(squared.numerator), isqrt(squared.denominator)
    if numerator**2 == squared.numerator and denominator**2 == squared.denominator:
        return Fraction(numerator,denominator), True
    scaled = squared * subdivisions**2
    lower = isqrt(scaled.numerator // scaled.denominator)
    rounded = lower+1 if scaled >= Fraction(2*lower+1,2)**2 else lower
    return Fraction(rounded,subdivisions), False


def intersection(a, b, c, d):
    ax, ay = point(a)
    bx, by = point(b)
    cx, cy = point(c)
    dx, dy = point(d)
    rx, ry = bx-ax, by-ay
    sx, sy = dx-cx, dy-cy
    determinant = rx*sy - ry*sx
    if determinant == 0:
        return None
    t = ((cx-ax)*sy - (cy-ay)*sx) / determinant
    u = ((cx-ax)*ry - (cy-ay)*rx) / determinant
    if 0 <= t <= 1 and 0 <= u <= 1:
        return ax+t*rx, ay+t*ry
    return None


def measurement(value):
    n = Fraction(value)
    sign = '−' if n < 0 else ''
    feet, inches = divmod(abs(n), 12)
    whole, fraction = divmod(inches, 1)
    suffix = f' {fraction}' if fraction else ''
    return f'{sign}{feet}′ {whole}{suffix}″'


def check(proposal, documents):
    problems = []
    source_ids = set()
    for item in proposal.evidence:
        doc = documents.get(item.document)
        x0, y0, x1, y1 = item.region
        if item.id in source_ids:
            problems.append(f'{item.id} duplicate evidence')
        if not doc or (item.sha256, item.revision) != (doc['sha256'], doc['revision']) or item.page > doc['pages']:
            problems.append(f'{item.id} source revision or page mismatch')
        if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
            problems.append(f'{item.id} evidence outside page')
        source_ids.add(item.id)
    for chain in proposal.chains:
        if not chain.evidence or not set(chain.evidence) <= source_ids:
            problems.append(f'{chain.id} missing chain evidence')
        if sum(map(Fraction,chain.terms)) != Fraction(chain.expected):
            problems.append(f'{chain.id} dimension chain conflicts')
    for control in proposal.controls:
        if not control.evidence or not set(control.evidence) <= source_ids:
            problems.append(f'{control.id} missing control evidence')
        a,b,c,d = control.vertices
        if intersection(a,b,c,d) or intersection(b,c,d,a):
            problems.append(f'{control.id} crossing control boundary')
        if control.shape=='rectangle':
            vertices=list(map(point,control.vertices))
            for index,(px,py) in enumerate(vertices):
                qx,qy=vertices[index-1]
                rx,ry=vertices[(index+1)%4]
                if (qx-px)*(rx-px)+(qy-py)*(ry-py)!=0:
                    problems.append(f'{control.id} non-perpendicular rectangular control')
                    break
        pairs = [(a,b),(b,c),(c,d),(d,a),(a,c),(b,d)]
        distances = (*control.sides,*control.diagonals)
        for index, (pair,value) in enumerate(zip(pairs,distances,strict=True),1):
            if Fraction(value) <= 0 or squared_distance(*pair) != Fraction(value)**2:
                problems.append(f'{control.id} inconsistent control check {index}')
    controls = set()
    seen = set()
    for step in proposal.steps:
        deps = set(step.prerequisites)
        if step.id in seen or not deps <= seen:
            problems.append(f'{step.id} duplicate ID or invalid prerequisite order')
        if not step.evidence or not set(step.evidence) <= source_ids:
            problems.append(f'{step.id} missing evidence')
        if step.frame != proposal.frame:
            problems.append(f'{step.id} disconnected coordinate frame')
        if step.kind == 'control' or deps & controls:
            controls.add(step.id)
        if step.kind != 'control' and step.id not in controls:
            problems.append(f'{step.id} lacks control prerequisite')
        if Fraction(step.distance) <= 0 or squared_distance(step.start, step.end) != Fraction(step.distance)**2:
            problems.append(f'{step.id} distance conflicts with endpoints')
        if step.opposite is not None and Fraction(step.opposite) <= 0:
            problems.append(f'{step.id} invalid opposite face offset')
        if any(not 0 <= v <= 1 for v in step.overlay):
            problems.append(f'{step.id} overlay outside page')
        seen.add(step.id)
    return problems
