"""Substitution overlays (D-053). An overlay maps a bill of materials line's id to the
substitution request whose substitute takes that line's place. The ERP records are never edited:
the engines swap the part on their own in-memory copy of the line.

A request covers one exact swap, so it applies only while the ERP still lists the part it was
made for (D-173)."""

from shop.models import Job, SubstitutionRequest

Status = SubstitutionRequest.Status


def applies(request):
    """Whether this request can take effect: the ERP still lists its original part."""
    return (
        request.status != Status.RETIRED
        and request.original_part_id == request.bom_line.part_id
    )


def carried_out(request):
    """Whether the ERP now lists the approved substitute itself (D-174)."""
    return (
        request.status == Status.APPROVED
        and request.substitute_id == request.bom_line.part_id
    )


def out_of_date(request):
    """Whether the ERP has put a different part on an open job's line since this waiting or
    approved request was made (D-173, D-174)."""
    line = request.bom_line
    return (
        request.status in (Status.REQUESTED, Status.APPROVED)
        and line.job.status == Job.Status.OPEN
        and line.revision == line.job.revision
        and not applies(request)
        and not carried_out(request)
    )


def _approved_requests():
    return SubstitutionRequest.objects.filter(
        status=Status.APPROVED, bom_line__in_last_import=True
    ).select_related(
        "substitute", "original_part", "bom_line__part", "bom_line__job", "decided_by"
    )


def approved():
    """The overlay of every approved substitution that applies: the deviations in force."""
    return {r.bom_line_id: r for r in _approved_requests() if applies(r)}


def to_confirm():
    """The approvals that are out of date, each holding its job in review (D-173)."""
    return [r for r in _approved_requests().order_by("bom_line__line_number") if out_of_date(r)]


def with_request(request):
    """The approved overlay, plus this request treated as approved: the "after" view. A request
    that cannot apply changes nothing."""
    before = without_request(request)
    return {**before, request.bom_line_id: request} if applies(request) else before


def without_request(request):
    """The approved overlay, minus this request: the "before" view."""
    return {line: r for line, r in approved().items() if r.pk != request.pk}


def apply(lines, substitutions):
    """Swap in each line's substitute; return {line id: original part} for the swapped lines."""
    originals = {}
    for line in lines:
        request = substitutions.get(line.pk)
        if request is not None:
            originals[line.pk] = line.part
            line.part = request.substitute
    return originals
