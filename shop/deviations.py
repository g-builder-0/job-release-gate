"""Substitution overlays (D-053). An overlay maps a bill of materials line's id to the
substitution request whose substitute takes that line's place. The ERP records are never edited:
the engines swap the part on their own in-memory copy of the line."""

from shop.models import SubstitutionRequest


def approved():
    """The overlay of every approved substitution: the deviations in force."""
    return overlay(SubstitutionRequest.objects.filter(status=SubstitutionRequest.Status.APPROVED))


def overlay(requests):
    """The overlay for a queryset of substitution requests."""
    related = requests.select_related("substitute", "bom_line__part", "bom_line__job", "decided_by")
    return {request.bom_line_id: request for request in related}


def with_request(request):
    """The approved overlay, plus this request treated as approved: the "after" view."""
    return {**without_request(request), request.bom_line_id: request}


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
