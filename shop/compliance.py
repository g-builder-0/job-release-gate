"""Compliance rules engine (Slice 3). All data is synthetic.

Applies the rules recorded in shop/rules.json to each job's power circuit at its revision and
gives every result its reasons. This is a deliberate simplification of the real short-circuit
current rating analysis: it supports decisions and is not a UL compliance determination.

A rule that has not been reviewed can fail a job or send it for review, but never pass it
(D-037). Unknowns fail closed.
"""

import dataclasses
import datetime
import json
import os
from pathlib import Path

from django.db import transaction
from django.db.models import Prefetch

from shop import coverage, deviations
from shop.models import (
    ApprovedAlternate,
    AssemblyFamily,
    BomLine,
    Component,
    Job,
    RoutingStep,
    RuleApproval,
)

# The browser walk-through points JRG_RULE_FILE at a copy with R-09 unreviewed, so the rule
# approver's task has a rule to approve (D-078). Otherwise the committed rules are used.
RULE_FILE = Path(os.environ.get("JRG_RULE_FILE") or Path(__file__).with_name("rules.json"))
REVIEWED = "reviewed"

UnknownJob = coverage.UnknownJob


class Result:
    PASS = "pass"
    FAIL = "fail"
    NEEDS_REVIEW = "needs_review"
    NOT_APPLICABLE = "not_applicable"


@dataclasses.dataclass(frozen=True)
class Rule:
    id: str
    title: str
    statement: str
    source: str
    proposed_by: str
    reviewer: str | None
    reviewed_on: datetime.date | None
    status: str

    @property
    def reviewed(self):
        return self.status == REVIEWED


@dataclasses.dataclass
class RuleResult:
    rule_id: str
    title: str
    reviewed: bool
    status: str
    reasons: list[str]


class ProblemKind:
    """What is wrong with one part, for screens to label it (D-097)."""

    RATING_TOO_LOW = "rating_too_low"  # R-03
    RATING_MISSING = "rating_missing"  # R-02
    ENGINEER_CHECK = "engineer_check"  # R-08
    NOT_LISTED = "not_listed"  # R-04
    SUBSTITUTE_REFUSED = "substitute_refused"  # R-09
    RATING_DEFAULTED = "rating_defaulted"  # R-02: a note, not a problem


@dataclasses.dataclass
class PartProblem:
    line_number: int
    part: str
    kind: str
    rating_a: int | None


@dataclasses.dataclass
class JobCompliance:
    job_number: str
    status: str
    required_sccr_a: int
    computed_sccr_a: int | None
    results: list[RuleResult]
    part_problems: list[PartProblem]


def load_rules():
    """The rule records, in file order (D-040). A rule not marked reviewed in the file counts as
    reviewed when a rule approver approved its exact current statement in the app (D-052)."""
    data = json.loads(RULE_FILE.read_text(encoding="utf-8"))
    approvals = {
        (a.rule_id, a.statement): a
        for a in RuleApproval.objects.select_related("approved_by").order_by("approved_at", "pk")
    }
    rules = []
    for record in data["rules"]:
        reviewed_on = record["reviewed_on"]
        rule = Rule(**{
            **record,
            "reviewed_on": datetime.date.fromisoformat(reviewed_on) if reviewed_on else None,
        })
        approval = approvals.get((rule.id, rule.statement))
        if not rule.reviewed and approval is not None:
            rule = dataclasses.replace(
                rule,
                status=REVIEWED,
                reviewer=approval.approved_by.get_username(),
                reviewed_on=approval.approved_at.date(),
            )
        rules.append(rule)
    return rules


def rating(part):
    """A part's rating in amperes, or None if unknown (D-036).

    An overcurrent protective device counts at its interrupting rating, or the lower of that and
    its SCCR when both are set. A defaulted SCCR counts at its stored value.
    """
    sccr = None if part.sccr_basis == Component.RatingBasis.UNKNOWN else part.sccr_a
    values = [v for v in (part.interrupting_rating_a, sccr) if v is not None]
    return min(values) if values else None


@dataclasses.dataclass
class _Job:
    """What the rules read for one job."""

    job: Job
    power: list[BomLine]
    bom: list[BomLine]
    has_routing: bool
    has_design_revision: bool
    coverage: coverage.JobCoverage | None  # only R-06 reads it
    originals: dict = dataclasses.field(default_factory=dict)  # line id -> replaced part

    @property
    def parts(self):
        return [line.part for line in self.power]

    def unknown(self):
        return [p.part_number for p in self.parts if rating(p) is None]

    def lowest_known(self):
        known = [(rating(p), p.part_number) for p in self.parts if rating(p) is not None]
        if not known:
            return None, []
        lowest = min(value for value, _ in known)
        return lowest, [number for value, number in known if value == lowest]

    def computed_sccr_a(self):
        if not self.power or self.unknown():
            return None
        return self.lowest_known()[0]


def _names(numbers):
    return ", ".join(numbers)


def weakest_link(j):
    revision = j.job.revision
    if not j.power:
        return Result.NEEDS_REVIEW, [
            f"No power-circuit parts at revision {revision}, so there is no rating to compute."
        ]
    if unknown := j.unknown():
        return Result.NEEDS_REVIEW, [
            f"Cannot compute the assembly rating: {_names(unknown)} has no known rating."
        ]
    lowest, governing = j.lowest_known()
    return Result.PASS, [f"Assembly rating {lowest} A, set by {_names(governing)}."]


def unmarked_ratings(j):
    reasons = [
        f"{p.part_number} uses a defaulted rating of {p.sccr_a} A, not a marked one."
        for p in j.parts
        if p.sccr_basis == Component.RatingBasis.DEFAULTED
    ]
    unknown = j.unknown()
    reasons += [
        f"{number} has no known rating. Enter its marked rating; an unknown rating never passes."
        for number in unknown
    ]
    if unknown:
        return Result.NEEDS_REVIEW, reasons
    return Result.PASS, reasons or [
        "Every power-circuit part has a known rating, and none is defaulted."
    ]


def meets_required(j):
    required = j.job.required_sccr_a
    lowest, governing = j.lowest_known()
    if lowest is not None and lowest < required:
        return Result.FAIL, [
            f"{_names(governing)} is rated {lowest} A, below the required {required} A. "
            f"Use parts rated at least {required} A."
        ]
    if not j.power or j.unknown():
        return Result.NEEDS_REVIEW, [
            f"Cannot confirm the required {required} A until every power-circuit part has a "
            "known rating."
        ]
    return Result.PASS, [f"Assembly rating {lowest} A meets the required {required} A."]


ALLOWED_UL_STATUS = (Component.UlStatus.LISTED, Component.UlStatus.RECOGNIZED)


def listed_or_recognized(j):
    reasons = [
        f"{p.part_number} has UL status '{p.ul_status}'. Power-circuit parts must be UL Listed "
        "or UL Recognized."
        for p in j.parts
        if p.ul_status not in ALLOWED_UL_STATUS
    ]
    if reasons:
        return Result.FAIL, reasons
    return Result.PASS, ["Every power-circuit part is UL Listed or UL Recognized."]


def envelope(j):
    family = j.job.family
    limits = [
        ("voltage", j.job.required_voltage_v, family.envelope_max_voltage_v, "V"),
        ("SCCR", j.job.required_sccr_a, family.envelope_max_sccr_a, "A"),
    ]
    over = [
        f"The required {name} of {required} {unit} is above family {family.code}'s maximum of "
        f"{maximum} {unit}."
        for name, required, maximum, unit in limits
        if maximum is not None and required > maximum
    ]
    if over:
        return Result.FAIL, over
    missing = [name for name, _, maximum, _ in limits if maximum is None]
    if family.standard == AssemblyFamily.Standard.UL_891 and missing:
        return Result.NEEDS_REVIEW, [
            f"Family {family.code} is a UL 891 switchboard with no maximum "
            f"{' or '.join(missing)} entered. Enter the family's envelope values."
        ]
    if len(missing) == len(limits):
        return Result.NOT_APPLICABLE, [
            f"Family {family.code} ({family.standard}) has no rating envelope."
        ]
    return Result.PASS, [
        f"The job's requirements are within family {family.code}'s envelope."
    ]


def verified_receipts(j):
    lines = {line.line_number: line.sources for line in j.coverage.lines} if j.coverage else {}
    reasons = [
        f"Line {bom.line_number} ({bom.part.part_number}) relies on receipt {source.reference}, "
        "which is still waiting on verification."
        for bom in j.power
        for source in lines.get(bom.line_number, [])
        if source.kind == coverage.SourceKind.PENDING_RECEIPT
    ]
    if reasons:
        return Result.NEEDS_REVIEW, reasons
    return Result.PASS, ["No power-circuit line relies on an unverified receipt."]


def revision_agreement(j):
    job, revision = j.job, j.job.revision
    reasons = []
    if job.drawing_revision != revision:
        reasons.append(
            f"The drawing is at revision {job.drawing_revision} but the job is at revision "
            f"{revision}. Make them match."
        )
    if not j.has_design_revision:
        reasons.append(f"No design revision record (ECO) for revision {revision}.")
    if not j.bom:
        reasons.append(f"No bill of materials lines at revision {revision}.")
    if not j.has_routing:
        reasons.append(f"No routing at revision {revision}.")
    if reasons:
        return Result.FAIL, reasons
    return Result.PASS, [
        f"Drawing, design revision, bill of materials and routing are all at revision {revision}."
    ]


def tested_combinations(j):
    reasons = [
        f"{p.part_number} is current-limiting or one of a series-rated pair. An engineer must "
        "confirm the tested combination."
        for p in j.parts
        if p.combination_rated
    ]
    if reasons:
        return Result.NEEDS_REVIEW, reasons
    return Result.PASS, ["No power-circuit part depends on a tested combination."]


def _swapped_devices(j):
    """(line number, substitute, original) for each substituted protective device."""
    return [
        (line.line_number, line.part, j.originals[line.pk])
        for line in j.power
        if line.pk in j.originals and j.originals[line.pk].interrupting_rating_a is not None
    ]


def _is_alternate(substitute, original, family):
    return ApprovedAlternate.objects.filter(
        part=original, substitute=substitute, family=family
    ).exists()


def _swap_failure(substitute, original, family):
    """Why R-09 refuses this substitute, or None."""
    new, old = substitute.interrupting_rating_a, original.interrupting_rating_a
    if not _is_alternate(substitute, original, family):
        return (
            f"{substitute.part_number} is not an approved alternate for "
            f"{original.part_number} in family {family.code}. Choose an approved alternate "
            "or ask an engineer to add one."
        )
    if new is None or new < old:
        return (
            f"{substitute.part_number} interrupts {new if new is not None else 'an unknown'} "
            f"A, below the {old} A of {original.part_number}."
        )
    return None


def warnings_against(part, original, family):
    """How a part the ERP put on a line compares with the one it replaced, by R-09's two tests.
    For an engineer to read before confirming it; it blocks nothing (D-197)."""
    new, old = part.interrupting_rating_a, original.interrupting_rating_a
    if old is None:
        return []
    warnings = []
    if not _is_alternate(part, original, family):
        warnings.append(
            f"{part.part_number} is not an approved alternate for {original.part_number} "
            f"in family {family.code}."
        )
    if new is None:
        warnings.append(
            f"{part.part_number} has no interrupting rating; {original.part_number} "
            f"interrupts {old:,} A."
        )
    elif new < old:
        warnings.append(
            f"{part.part_number} interrupts {new:,} A, below the {old:,} A of "
            f"{original.part_number}."
        )
    return warnings


def substituted_devices(j):
    family = j.job.family
    swapped = _swapped_devices(j)
    if not swapped:
        return Result.NOT_APPLICABLE, [
            "No overcurrent protective device on the power circuit is substituted."
        ]
    failures, passes = [], []
    for _, substitute, original in swapped:
        if failure := _swap_failure(substitute, original, family):
            failures.append(failure)
        else:
            passes.append(
                f"{substitute.part_number} is an approved alternate for {original.part_number} "
                f"in family {family.code}, interrupting {substitute.interrupting_rating_a} A "
                f"against {original.interrupting_rating_a} A."
            )
    if failures:
        return Result.FAIL, failures
    return Result.PASS, passes


# The rules the engine applies, in the order of shop/rules.json. A test keeps them in step.
CHECKS = {
    "R-01": weakest_link,
    "R-02": unmarked_ratings,
    "R-03": meets_required,
    "R-04": listed_or_recognized,
    "R-05": envelope,
    "R-06": verified_receipts,
    "R-07": revision_agreement,
    "R-08": tested_combinations,
    "R-09": substituted_devices,
}


def part_problems(j):
    """The power-circuit parts behind the rule results, in line order (D-097). A test keeps these
    in step with the rules."""
    refused = {
        number
        for number, substitute, original in _swapped_devices(j)
        if _swap_failure(substitute, original, j.job.family)
    }
    found = []
    for line in j.power:
        part, value = line.part, rating(line.part)
        tests = [
            (ProblemKind.RATING_MISSING, value is None),
            (ProblemKind.RATING_TOO_LOW, value is not None and value < j.job.required_sccr_a),
            (ProblemKind.NOT_LISTED, part.ul_status not in ALLOWED_UL_STATUS),
            (ProblemKind.SUBSTITUTE_REFUSED, line.line_number in refused),
            (ProblemKind.ENGINEER_CHECK, part.combination_rated),
            (ProblemKind.RATING_DEFAULTED, part.sccr_basis == Component.RatingBasis.DEFAULTED),
        ]
        found += [
            PartProblem(line.line_number, part.part_number, kind, value)
            for kind, applies in tests
            if applies
        ]
    return found


def _apply(rule, j):
    status, reasons = CHECKS[rule.id](j)
    if status == Result.PASS and not rule.reviewed:
        status = Result.NEEDS_REVIEW
        reasons = [*reasons, f"Rule {rule.id} has not been reviewed, so it cannot pass a job."]
    return RuleResult(rule.id, rule.title, rule.reviewed, status, reasons)


def _overall(results):
    found = {r.status for r in results}
    for status in (Result.FAIL, Result.NEEDS_REVIEW):
        if status in found:
            return status
    return Result.PASS


def _jobs():
    return (
        Job.objects.filter(status=Job.Status.OPEN)  # only open jobs get a verdict (D-136)
        .select_related("family")
        .order_by("priority", "promised_ship_date", "job_number")
        .prefetch_related(
            Prefetch(
                "bomline_set",
                queryset=BomLine.objects.select_related("part").order_by("line_number"),
            ),
            Prefetch("routingstep_set", queryset=RoutingStep.objects.order_by("sequence")),
            "designrevision_set",
        )
    )


def _read(job, substitutions, job_coverage=None):
    revision = job.revision
    bom = [line for line in job.bomline_set.all() if line.revision == revision]
    originals = deviations.apply(bom, substitutions)
    return _Job(
        job=job,
        power=[line for line in bom if line.circuit_role == BomLine.CircuitRole.POWER],
        bom=bom,
        has_routing=any(s.revision == revision for s in job.routingstep_set.all()),
        has_design_revision=any(d.revision == revision for d in job.designrevision_set.all()),
        coverage=job_coverage,
        originals=originals,
    )


def unfixed(substitutions=None, rules=None, settled_line=None):
    """The open jobs with a compliance problem that nobody has fixed: a rule fails or needs a
    review, or an engineer must confirm the ERP's part (D-173). They cannot be released, so they
    get no place in the forecast (D-224). Where the parts come from is not known yet, but a job
    that relies on an unverified receipt (R-06) has no dates, so it takes no time anyway.
    settled_line is the id of a line to treat as if an engineer had settled its part."""
    rules = load_rules() if rules is None else rules
    substitutions = deviations.approved() if substitutions is None else substitutions
    found = {
        request.bom_line.job.job_number for request in deviations.to_confirm()
        if request.bom_line_id != settled_line
    }
    for job in _jobs():
        j = _read(job, substitutions)
        if _overall([_apply(rule, j) for rule in rules]) != Result.PASS:
            found.add(job.job_number)
    return found


def _check(job, job_coverage, rules, substitutions):
    j = _read(job, substitutions, job_coverage)
    results = [_apply(rule, j) for rule in rules]
    return JobCompliance(
        job_number=job.job_number,
        status=_overall(results),
        required_sccr_a=job.required_sccr_a,
        computed_sccr_a=j.computed_sccr_a(),
        results=results,
        part_problems=part_problems(j),
    )


@transaction.atomic  # one import's records throughout (D-181)
def evaluate(as_of, rules=None, substitutions=None):
    """Every job's compliance, in allocation order, for the evaluation date (D-045). Approved
    substitutes take the place of the original parts, or those of the given overlay (D-053)."""
    rules = load_rules() if rules is None else rules
    substitutions = deviations.approved() if substitutions is None else substitutions
    covered = {  # the rules read where the parts come from, not the dates
        c.job_number: c for c in coverage.evaluate(as_of, substitutions, unfixed=frozenset())
    }
    return [_check(job, covered[job.job_number], rules, substitutions) for job in _jobs()]


def job_compliance(job_number, as_of, rules=None, substitutions=None):
    """One job's compliance. Coverage for every job is worked out, because jobs share supply."""
    for result in evaluate(as_of, rules, substitutions):
        if result.job_number == job_number:
            return result
    raise coverage.missing(job_number)
