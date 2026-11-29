"""Independent release checklist. Field release requires a future trusted review service."""
import hashlib
from fractions import Fraction
from typing import Literal

from pydantic import Field

from .domain import Contract, Inches, Proposal, check


class SourceReview(Contract):
    proposal_digest: str
    reviewer: str = Field(min_length=1,max_length=100)
    approved_evidence: set[str]
    approved_steps: set[str]
    decision: Literal['approved','rejected']


class SurveyReading(Contract):
    control: str
    index: int = Field(ge=1,le=6)
    actual: Inches
    tolerance: Inches
    tolerance_source: str = Field(min_length=1,max_length=300)
    recorded_by: str = Field(min_length=1,max_length=100)


def proposal_digest(proposal: Proposal):
    return hashlib.sha256(proposal.model_dump_json().encode()).hexdigest()


def release_issues(proposal: Proposal, documents, source_review: SourceReview | None, field: list[SurveyReading]):
    """Return blockers for a proposal. Caller must authenticate reviewers and observations."""
    issues = check(proposal,documents)
    if proposal.provider != 'subscription' or any(item.method == 'synthetic' for item in proposal.evidence):
        issues.append('Practice geometry cannot be released')
    if not proposal.steps or not proposal.controls or not proposal.coverage:
        issues.append('Layout, control network or scope coverage missing')
    if proposal.unresolved or any(step.unresolved for step in proposal.steps):
        issues.append('Unresolved geometry')
    if (source_review is None or source_review.decision != 'approved'
            or source_review.proposal_digest != proposal_digest(proposal)
            or not {item.id for item in proposal.evidence} <= source_review.approved_evidence
            or not {step.id for step in proposal.steps} <= source_review.approved_steps):
        issues.append('Qualified source review incomplete or stale')
    observed = {(reading.control,reading.index):reading for reading in field}
    if len(observed) != len(field):
        issues.append('Duplicate field observations')
    for control in proposal.controls:
        for index, expected in enumerate((*control.sides,*control.diagonals),1):
            reading = observed.get((control.id,index))
            if reading is None:
                issues.append(f'{control.id} field check {index} missing')
                continue
            actual, tolerance = Fraction(reading.actual), Fraction(reading.tolerance)
            if actual <= 0 or tolerance < 0 or not reading.tolerance_source.strip() or not reading.recorded_by.strip():
                issues.append(f'{control.id} field check {index} invalid')
            elif abs(actual-Fraction(expected)) > tolerance:
                issues.append(f'{control.id} field check {index} exceeds documented tolerance')
    return issues
