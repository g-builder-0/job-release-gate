"""The release verdict (Slice 4, D-056): can this job be cleared to start production?

Combines supply coverage (Slice 2), compliance (Slice 3) and approved substitutions. Worked out
on request and not stored. All data is synthetic. This supports a decision; it is not a UL
compliance determination.
"""

import dataclasses
import datetime

from shop import compliance, coverage, deviations

UnknownJob = coverage.UnknownJob


class Verdict:
    BLOCKED = "blocked"
    NEEDS_REVIEW = "needs_review"
    AT_RISK = "at_risk"
    READY_WITH_DEVIATIONS = "ready_with_deviations"
    READY = "ready"


@dataclasses.dataclass
class Deviation:
    substitution_id: int
    line_number: int
    original_part: str
    substitute: str
    approved_by: str | None
    reason: str


@dataclasses.dataclass
class JobVerdict:
    job_number: str
    verdict: str
    supply_status: str
    compliance_status: str
    promised_ship_date: datetime.date
    ship_date: datetime.date | None
    required_sccr_a: int
    computed_sccr_a: int | None
    deviations: list[Deviation]
    reasons: list[str]


def _deviations(substitutions):
    """Deviations per job number, for lines at each job's own revision."""
    by_job = {}
    for request in substitutions.values():
        line, job = request.bom_line, request.bom_line.job
        if line.revision != job.revision:
            continue
        approved = request.decided_by if request.status == "approved" else None
        by_job.setdefault(job.job_number, []).append(Deviation(
            substitution_id=request.pk,
            line_number=line.line_number,
            original_part=line.part.part_number,
            substitute=request.substitute.part_number,
            approved_by=approved.get_username() if approved else None,
            reason=request.decision_reason if approved else request.reason,
        ))
    return {job: sorted(items, key=lambda d: d.line_number) for job, items in by_job.items()}


def _problems(supply, checked):
    reasons = [
        f"{result.rule_id}: {reason}"
        for result in checked.results
        if result.status in (compliance.Result.FAIL, compliance.Result.NEEDS_REVIEW)
        for reason in result.reasons
    ]
    reasons += supply.reasons
    reasons += [
        reason
        for line in supply.lines
        if line.status != coverage.LineStatus.COVERED
        for reason in line.reasons
    ]
    return reasons


def _verdict(supply, checked, deviations_in_force):
    problems = _problems(supply, checked)
    if checked.status == compliance.Result.FAIL or supply.status == coverage.Status.SHORT:
        return Verdict.BLOCKED, problems
    if (
        checked.status == compliance.Result.NEEDS_REVIEW
        or supply.status == coverage.Status.NEEDS_REVIEW
    ):
        return Verdict.NEEDS_REVIEW, problems
    ship, promised = supply.ship_date.isoformat(), supply.promised_ship_date.isoformat()
    if supply.status == coverage.Status.AT_RISK:
        return Verdict.AT_RISK, [f"Ships {ship}, after the promised {promised}."]
    reasons = [f"Ships {ship}, on or before the promised {promised}, and every rule passes."]
    if deviations_in_force:
        reasons += [
            f"Line {d.line_number}: {d.substitute} replaces {d.original_part} "
            f"(substitution {d.substitution_id})."
            for d in deviations_in_force
        ]
        return Verdict.READY_WITH_DEVIATIONS, reasons
    return Verdict.READY, reasons


def evaluate(as_of, substitutions=None, rules=None, deliveries=None):
    """Every job's verdict, in allocation order. Approved substitutions are in force, or those of
    the given overlay. deliveries gives some purchase-order lines another date (D-104)."""
    substitutions = deviations.approved() if substitutions is None else substitutions
    supply = {c.job_number: c for c in coverage.evaluate(as_of, substitutions, deliveries)}
    by_job = _deviations(substitutions)
    verdicts = []
    for checked in compliance.evaluate(as_of, rules, substitutions):
        job_supply = supply[checked.job_number]
        in_force = by_job.get(checked.job_number, [])
        status, reasons = _verdict(job_supply, checked, in_force)
        verdicts.append(JobVerdict(
            job_number=checked.job_number,
            verdict=status,
            supply_status=job_supply.status,
            compliance_status=checked.status,
            promised_ship_date=job_supply.promised_ship_date,
            ship_date=job_supply.ship_date,
            required_sccr_a=checked.required_sccr_a,
            computed_sccr_a=checked.computed_sccr_a,
            deviations=in_force,
            reasons=reasons,
        ))
    return verdicts


def job_verdict(job_number, as_of, substitutions=None, rules=None):
    for result in evaluate(as_of, substitutions, rules):
        if result.job_number == job_number:
            return result
    raise coverage.missing(job_number)
