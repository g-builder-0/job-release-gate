"""Changes people make in the app (Slice 4): substitution requests, their decisions and rule
approvals. Each checks the user's role, and each success is recorded in the audit trail."""

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from accounts.roles import Role, has_role
from shop import audit, compliance, coverage, deviations, schedule
from shop.models import (
    AddedDays,
    BomLine,
    Component,
    Job,
    RoutingStep,
    RuleApproval,
    SubstitutionRequest,
)

ACTIVE = [SubstitutionRequest.Status.REQUESTED, SubstitutionRequest.Status.APPROVED]


class NotAllowed(Exception):
    def __init__(self, *roles):
        names = [str(role) for role in roles]
        listed = names[0] if len(names) == 1 else f"{', '.join(names[:-1])} or {names[-1]}"
        super().__init__(f"Only a user with the {listed} role can do this.")


class OwnRequest(NotAllowed):
    def __init__(self):
        Exception.__init__(self, "You made this request, so another engineer must approve it.")


class Invalid(Exception):
    """Field errors, each a list of plain messages."""

    def __init__(self, errors):
        super().__init__(errors)
        self.errors = errors


class Conflict(Exception):
    def __init__(self, message, reasons=()):
        super().__init__(message)
        self.reasons = list(reasons)


class Missing(Exception):
    pass


# Who may raise a substitution request (D-059).
REQUESTERS = (Role.BUYER, Role.PLANNER, Role.PRODUCTION_SUPERVISOR)


def _require(user, *roles):
    if not any(has_role(user, role) for role in roles):
        raise NotAllowed(*roles)


def request_substitution(user, job_number, line_number, substitute, reason):
    """A buyer, planner or production supervisor proposes a substitute part for one line at
    the job's revision (D-059)."""
    _require(user, *REQUESTERS)
    errors = {}
    job = Job.objects.filter(job_number=job_number).first()
    if job is None:
        errors["job_number"] = [f"No job {job_number}."]
    elif job.status != Job.Status.OPEN:  # D-139
        errors["job_number"] = [
            f"{job_number} is {job.status}. Substitutes can be proposed only for open jobs."
        ]
        job = None
    part = Component.objects.filter(part_number=substitute).first()
    if part is None:
        errors["substitute"] = [f"No part {substitute}."]
    if not reason.strip():
        errors["reason"] = ["Say why the substitute is needed."]
    line = None
    if job is not None:
        line = BomLine.objects.select_related("part").filter(
            job=job, revision=job.revision, line_number=line_number
        ).first()
        if line is None:
            errors["line_number"] = [
                f"{job_number} has no line {line_number} at revision {job.revision}."
            ]
    if line is not None:
        if part is not None and part.pk == line.part_id:
            errors["substitute"] = [f"{substitute} is already the part on line {line_number}."]
        # A request made for a part that is no longer on the line does not stand in the way (D-198).
        active = SubstitutionRequest.objects.filter(
            bom_line=line, original_part=line.part, status__in=ACTIVE
        ).first()
        if active is not None:
            errors["line_number"] = [
                f"Line {line_number} of {job_number} already has an active substitution "
                f"request ({active.pk})."
            ]
    if errors:
        raise Invalid(errors)
    with transaction.atomic():
        request = SubstitutionRequest.objects.create(
            bom_line=line, original_part=line.part, substitute=part, reason=reason.strip(),
            requested_by=user,
        )
        audit.record(user, "substitution_requested", f"substitution {request.pk}", {
            "job": job_number,
            "line": line_number,
            "original": line.part.part_number,
            "substitute": substitute,
            "reason": request.reason,
        })
    return request


def _requests():
    return SubstitutionRequest.objects.select_related(
        "bom_line__job__family", "bom_line__part", "original_part", "substitute", "requested_by",
        "decided_by", "retired_by", "confirmed_part",
    )


def requests():
    """Every request on a line that is still in the ERP's files (D-193), without those waiting on
    a job that is not open, which nobody can decide (D-199)."""
    undecidable = Q(status=SubstitutionRequest.Status.REQUESTED) & ~Q(
        bom_line__job__status=Job.Status.OPEN
    )
    return _requests().filter(bom_line__in_last_import=True).exclude(undecidable).order_by("pk")


def get_request(request_id):
    """One request on an open job. Raises coverage.NotOpen for a job that is not open (D-199)."""
    request = _requests().filter(pk=request_id).first()
    if request is None:
        raise Missing(f"No substitution request {request_id}.")
    if not request.bom_line.in_last_import:
        raise Missing(
            f"Substitution request {request_id} is for {request.bom_line.job.job_number} line "
            f"{request.bom_line.line_number}, which is no longer in the ERP's files."
        )
    job = request.bom_line.job
    if job.status != Job.Status.OPEN:
        raise coverage.NotOpen(job.job_number, job.status)
    return request


def _out_of_date(request):
    line = request.bom_line
    now = line.part.part_number
    return (
        f"The ERP now lists {now} on line {line.line_number}, not "
        f"{request.original_part.part_number}, so this request is out of date. Reject it. "
        f"If {now} needs a substitute, someone can propose one."
    )


def refusal_reasons(request, as_of):
    """Why approving this request would be refused: it is out of date (D-174), or each failed
    rule's reasons with the substitute in place (D-054). Empty if it would not be, and for a
    decided request."""
    if request.status != SubstitutionRequest.Status.REQUESTED:
        return []
    if deviations.out_of_date(request):
        return [_out_of_date(request)]
    after = compliance.job_compliance(
        request.bom_line.job.job_number,
        as_of,
        substitutions=deviations.with_request(request),
    )
    return [
        f"{result.rule_id}: {text}"
        for result in after.results
        if result.status == compliance.Result.FAIL
        for text in result.reasons
    ]


def confirmation_warnings(request):
    """How the ERP's new part compares with the original under R-09 (D-197), for an approval
    that is out of date. Empty for any other request."""
    line = request.bom_line
    if (
        request.status != SubstitutionRequest.Status.APPROVED
        or not deviations.out_of_date(request)
        or line.circuit_role != BomLine.CircuitRole.POWER
    ):
        return []
    return compliance.warnings_against(line.part, request.original_part, line.job.family)


def _retire(request, user, reason, confirmed_part=None):
    request.status = SubstitutionRequest.Status.RETIRED
    request.retired_by = user
    request.retired_at = timezone.now()
    request.retirement_reason = reason
    request.confirmed_part = confirmed_part
    request.save(update_fields=[
        "status", "retired_by", "retired_at", "retirement_reason", "confirmed_part"
    ])


@transaction.atomic
def confirm_erp_part(user, request_id, erp_part, reason):
    """An engineer confirms the part the ERP put on the line, which retires the approval for good
    (D-196, D-198). erp_part is the part they were shown (D-200)."""
    _require(user, Role.ENGINEER)
    request = get_request(request_id)
    if not reason.strip():
        raise Invalid({"reason": ["Say why the ERP's part is the right one."]})
    if request.status != SubstitutionRequest.Status.APPROVED:
        raise Conflict(
            f"Substitution {request_id} is {request.status}. Only an approval can be confirmed "
            "against the ERP's part."
        )
    if not deviations.out_of_date(request):
        raise Conflict(
            f"Substitution {request_id} is not out of date, so there is nothing to confirm."
        )
    line = request.bom_line
    now = line.part.part_number
    if erp_part != now:
        raise Conflict(
            f"The ERP now lists {now} on line {line.line_number}, not {erp_part}. "
            f"Check {now} before you confirm it."
        )
    warnings = confirmation_warnings(request)
    _retire(request, user, reason.strip(), line.part)
    audit.record(user, "erp_part_confirmed", f"substitution {request.pk}", {
        "job": line.job.job_number,
        "line": line.line_number,
        "original": request.original_part.part_number,
        "substitute": request.substitute.part_number,
        "confirmed_part": now,
        "reason": request.retirement_reason,
        "warnings": warnings,
    })
    return request


@transaction.atomic
def decide(user, request_id, approve, reason, as_of):
    """An engineer approves or rejects a requested substitution, with a reason (D-053, D-054).
    Approval is refused if the job's compliance with the substitute would fail, or if the
    engineer made the request; they may still reject it (D-094)."""
    _require(user, Role.ENGINEER)
    request = get_request(request_id)
    if not reason.strip():
        raise Invalid({"reason": ["Say why you made this decision."]})
    if request.status != SubstitutionRequest.Status.REQUESTED:
        raise Conflict(f"Substitution request {request_id} is already {request.status}.")
    if approve:
        if request.requested_by_id == user.pk:
            raise OwnRequest()
        if deviations.out_of_date(request):
            raise Conflict(_out_of_date(request))
        if reasons := refusal_reasons(request, as_of):
            raise Conflict(
                f"Approval refused: with {request.substitute.part_number} on line "
                f"{request.bom_line.line_number}, {request.bom_line.job.job_number} would fail "
                "compliance.",
                reasons,
            )
    request.status = (
        SubstitutionRequest.Status.APPROVED if approve else SubstitutionRequest.Status.REJECTED
    )
    request.decided_by = user
    request.decided_at = timezone.now()
    request.decision_reason = reason.strip()
    if approve:  # the line's earlier approval is for another part, and is settled by this (D-198)
        for earlier in SubstitutionRequest.objects.filter(
            bom_line=request.bom_line, status=SubstitutionRequest.Status.APPROVED
        ):
            _retire(earlier, user, f"Replaced by substitution {request.pk}.")
            audit.record(user, "substitution_retired", f"substitution {earlier.pk}",
                         {"reason": earlier.retirement_reason})
    request.save(update_fields=["status", "decided_by", "decided_at", "decision_reason"])
    action = "substitution_approved" if approve else "substitution_rejected"
    audit.record(user, action, f"substitution {request.pk}", {"reason": request.decision_reason})
    return request


# A step that needs longer than this needs a new routing, not a setting (D-167, D-209).
LONGEST_ADDED_DAYS = 60


@transaction.atomic
def set_added_days(user, job_number, sequence, days, reason, as_of):
    """The production supervisor says how many working days a step that has run over still needs,
    counted from the as-of date (D-166 to D-168). Returns the step as it now stands."""
    _require(user, Role.PRODUCTION_SUPERVISOR)
    errors, step = {}, None
    job = Job.objects.filter(job_number=job_number).first()
    if job is None:
        errors["job_number"] = [f"No job {job_number}."]
    else:
        step = RoutingStep.objects.filter(
            job=job, revision=job.revision, sequence=sequence
        ).first()
        if step is None:
            errors["sequence"] = [
                f"{job_number} has no step {sequence} at revision {job.revision}."
            ]
    if not 2 <= days <= LONGEST_ADDED_DAYS:
        errors["days"] = [
            f"Give 2 to {LONGEST_ADDED_DAYS} working days. Without a setting, the tool assumes 1."
        ]
    if not reason.strip():
        errors["reason"] = ["Say why the step needs more time."]
    if errors:
        raise Invalid(errors)
    if all(row.step != step for row in schedule.running_over(as_of)):
        raise Conflict(
            f"{job_number} step {sequence} has not run over its routing hours, so there is "
            "nothing to set."
        )
    added = AddedDays.objects.create(
        step=step, days=days, from_date=as_of, reason=reason.strip(), set_by=user
    )
    audit.record(user, "extra_days_set", f"{job_number} step {sequence}", {
        "work_center": step.work_center,
        "days": days,
        "from_date": as_of.isoformat(),
        "reason": added.reason,
    })
    return next(row for row in schedule.running_over(as_of) if row.step == step)


def approve_rule(user, rule_id):
    """A rule approver approves a rule's exact current statement (D-052)."""
    _require(user, Role.RULE_APPROVER)
    rule = next((r for r in compliance.load_rules() if r.id == rule_id), None)
    if rule is None:
        raise Missing(f"No rule {rule_id}.")
    if rule.reviewed:
        raise Conflict(f"Rule {rule_id} is already reviewed.")
    with transaction.atomic():
        RuleApproval.objects.create(rule_id=rule.id, statement=rule.statement, approved_by=user)
        audit.record(user, "rule_approved", rule.id, {"statement": rule.statement})
    return next(r for r in compliance.load_rules() if r.id == rule_id)
