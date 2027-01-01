"""Changes people make in the app (Slice 4): substitution requests, their decisions and rule
approvals. Each checks the user's role, and each success is recorded in the audit trail."""

from django.db import transaction
from django.utils import timezone

from accounts.roles import Role, has_role
from shop import audit, compliance, deviations
from shop.models import BomLine, Component, Job, RuleApproval, SubstitutionRequest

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
        active = SubstitutionRequest.objects.filter(bom_line=line, status__in=ACTIVE).first()
        if active is not None:
            errors["line_number"] = [
                f"Line {line_number} of {job_number} already has an active substitution "
                f"request ({active.pk})."
            ]
    if errors:
        raise Invalid(errors)
    with transaction.atomic():
        request = SubstitutionRequest.objects.create(
            bom_line=line, substitute=part, reason=reason.strip(), requested_by=user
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
        "bom_line__job", "bom_line__part", "substitute", "requested_by", "decided_by"
    )


def requests():
    """Every request on a line that is still in the ERP's files (D-193)."""
    return _requests().filter(bom_line__in_last_import=True).order_by("pk")


def get_request(request_id):
    request = _requests().filter(pk=request_id).first()
    if request is None:
        raise Missing(f"No substitution request {request_id}.")
    if not request.bom_line.in_last_import:
        raise Missing(
            f"Substitution request {request_id} is for {request.bom_line.job.job_number} line "
            f"{request.bom_line.line_number}, which is no longer in the ERP's files."
        )
    return request


def refusal_reasons(request, as_of):
    """Why approving this request would be refused: each failed rule's reasons with the
    substitute in place (D-054), or an empty list. A decided request has none."""
    if request.status != SubstitutionRequest.Status.REQUESTED:
        return []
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
    with transaction.atomic():
        request.save(update_fields=["status", "decided_by", "decided_at", "decision_reason"])
        action = "substitution_approved" if approve else "substitution_rejected"
        audit.record(user, action, f"substitution {request.pk}",
                     {"reason": request.decision_reason})
    return request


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
